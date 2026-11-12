"""Read-only SQL batch inputs and approval checks for Adhigam Avenue.

No SQL runs at import time. fetch_batches performs one parameterized SELECT.
The encoded PaymentCode relationship remains subject to explicit human approval.
"""
from __future__ import annotations

from contextlib import suppress
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import hashlib
import json
import os
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

PUBLIC_FIELDS = (
    "event_id", "batch_id", "batch_name", "program_name", "start_eastern", "end_eastern",
    "timezone", "price_usd", "price_inr", "reference_price_usd",
    "reference_price_inr", "mode", "event_active", "lms_status",
    "course_active", "event_status", "mapping_match_count",
)
# Preserve existing reviewed approval fingerprints when adding the cohort name.
# A name change is separately checked against any existing draft in daily_pack.py.
APPROVAL_FINGERPRINT_FIELDS = tuple(key for key in PUBLIC_FIELDS if key != "batch_name")
PRICE_FIELDS = (
    "price_usd", "price_inr", "reference_price_usd", "reference_price_inr",
)
DATE_FIELDS = ("start_eastern", "end_eastern")
EASTERN_ZONE = "America/New_York"
DEFAULT_LMS_COURSE_ID = 2
DEFAULT_PUBLIC_COURSE_IDS = (1004, 1022)
# Applies only when config.json predates its "batch" section, so older installs
# keep the user-confirmed event 34 guard. New installs set it in config.json.
LEGACY_EXPECTED_STARTS = {"34": "2026-11-29T09:00:00"}

# Parameters: mapped LMS course ID, public website course IDs (one ? each).
# The binary comparison plus length test rejects casing/padding variations.
# LEFT JOIN retains unmapped events so the reviewer sees why they are blocked.
BATCH_SELECT = """
SELECT
    e.Id AS event_id,
    b.Id AS batch_id,
    b.BatchName AS batch_name,
    c.Name AS program_name,
    e.StartDate AS start_eastern,
    e.EndDate AS end_eastern,
    e.PriceUSD AS price_usd,
    e.PriceINR AS price_inr,
    e.UpdatedPriceUSD AS reference_price_usd,
    e.UpdatedPriceINR AS reference_price_inr,
    e.Location AS mode,
    e.IsActive AS event_active,
    b.Status AS lms_status,
    lc.IsActive AS course_active,
    e.EventStatus AS event_status,
    COUNT(b.Id) OVER (PARTITION BY e.Id) AS mapping_match_count
FROM dbo.CourseEvents AS e
JOIN dbo.Courses AS c ON c.Id = e.CourseId
LEFT JOIN dbo.LmsBatches AS b
    ON b.CourseId = ?
    AND e.PaymentCode COLLATE Latin1_General_100_BIN2 =
        CONCAT(N'STRIPE:', b.CourseId, N':', b.Id)
            COLLATE Latin1_General_100_BIN2
    AND DATALENGTH(e.PaymentCode) =
        DATALENGTH(CONCAT(N'STRIPE:', b.CourseId, N':', b.Id))
LEFT JOIN dbo.LmsCourses AS lc ON lc.Id = b.CourseId
WHERE e.CourseId IN ({public_course_placeholders})
ORDER BY e.StartDate, e.Id;
"""


class BatchDataError(RuntimeError):
    """A sanitized input/configuration/connection failure."""


def _positive_id(value):
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def batch_settings(config: dict) -> tuple[int, tuple[int, ...], dict[str, str]]:
    """Return the LMS course ID, public course IDs and expected Eastern starts.

    These are reviewed business facts kept in config.json, not code.
    """
    batch = config.get("batch") if isinstance(config, dict) else None
    if batch is None:
        return DEFAULT_LMS_COURSE_ID, DEFAULT_PUBLIC_COURSE_IDS, dict(LEGACY_EXPECTED_STARTS)
    if not isinstance(batch, dict):
        raise BatchDataError("config.json batch section must be an object.")
    lms_course_id = batch.get("lms_course_id", DEFAULT_LMS_COURSE_ID)
    public_ids = batch.get("public_course_ids", list(DEFAULT_PUBLIC_COURSE_IDS))
    if (not _positive_id(lms_course_id) or not isinstance(public_ids, list)
            or not 1 <= len(public_ids) <= 20 or not all(_positive_id(v) for v in public_ids)):
        raise BatchDataError("config.json batch course IDs must be positive whole numbers.")
    expected = batch.get("expected_start_eastern", {})
    if not isinstance(expected, dict) or not all(
            isinstance(k, str) and isinstance(v, str) for k, v in expected.items()):
        raise BatchDataError(
            "config.json batch expected_start_eastern must map event IDs to Eastern ISO datetimes.")
    return lms_course_id, tuple(public_ids), dict(expected)


def _iso_local(value):
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)


def _money_number(value):
    """Keep whole currency amounts unchanged; never divide by 100."""
    if value is None:
        return None
    if isinstance(value, bool):
        return value  # validator rejects booleans rather than silently pricing 1
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return str(value)
    if not amount.is_finite():
        return str(value)
    return int(amount) if amount == amount.to_integral_value() else float(amount)


def fetch_batches(config: dict) -> list[dict]:
    """Fetch public event facts using SQL authentication and SELECT only.

    config["sql"] requires server, database, username.
    ADHIGAM_SQL_PASSWORD is read from the process environment only.
    Connection/driver exceptions are never echoed because they may contain secrets.
    """
    sql = config.get("sql", {})
    required = ("server", "database", "username")
    if not isinstance(sql, dict) or any(
        not isinstance(sql.get(key), str) or not sql[key].strip()
        for key in required
    ):
        raise BatchDataError("SQL configuration requires server, database and username.")
    lms_course_id, public_ids, _ = batch_settings(config)
    password = os.environ.get("ADHIGAM_SQL_PASSWORD")
    if not password:
        raise BatchDataError("Set ADHIGAM_SQL_PASSWORD for the scheduled task account.")
    try:
        import mssql_python  # lazy: offline/demo operation needs no database driver
    except ImportError:
        raise BatchDataError("Install the mssql-python dependency before using SQL mode.") from None

    connection = None
    cursor = None
    try:
        connection = mssql_python.connect(
            server=sql["server"],
            database=sql["database"],
            uid=sql["username"],
            pwd=password,
            encrypt="yes",
            trustservercertificate="no",
            timeout=30,
        )
        cursor = connection.cursor()
        query = BATCH_SELECT.replace(
            "{public_course_placeholders}", ", ".join("?" for _ in public_ids))
        cursor.execute(query, (lms_course_id, *public_ids))
        columns = [str(column[0]).lower() for column in cursor.description]
        result = []
        for values in cursor.fetchall():
            record = dict(zip(columns, values))
            record["timezone"] = EASTERN_ZONE
            for key in DATE_FIELDS:
                record[key] = _iso_local(record.get(key))
            for key in PRICE_FIELDS:
                record[key] = _money_number(record.get(key))
            for key in ("event_active", "course_active"):
                value = record.get(key)
                if isinstance(value, (bool, int)) and value in (0, 1):
                    record[key] = bool(value)
            result.append({key: record.get(key) for key in PUBLIC_FIELDS})
        return result
    except Exception:
        raise BatchDataError(
            "Unable to retrieve SQL batch inputs. Check connectivity, credentials, "
            "schema and SELECT permissions; no batch data was returned."
        ) from None
    finally:
        if cursor is not None:
            with suppress(Exception):
                cursor.close()
        if connection is not None:
            with suppress(Exception):
                connection.close()


def _canonical_fact(key, value):
    if key in DATE_FIELDS and value is not None:
        try:
            return datetime.fromisoformat(str(value)).isoformat()
        except (TypeError, ValueError):
            return str(value)
    if key in PRICE_FIELDS and value is not None and not isinstance(value, bool):
        try:
            number = Decimal(str(value))
            if number.is_finite():
                text = format(number, "f")
                return text.rstrip("0").rstrip(".") if "." in text else text
        except (InvalidOperation, ValueError):
            pass
    return value


def batch_fingerprint(row: dict) -> str:
    """SHA256 of public source facts, excluding approvals and arbitrary extra data."""
    facts = {key: _canonical_fact(key, row.get(key)) for key in APPROVAL_FINGERPRINT_FIELDS}
    payload = json.dumps(
        facts, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _eastern_datetime(value, field, errors):
    try:
        parsed = datetime.fromisoformat(str(value))
    except (TypeError, ValueError):
        errors.append(f"{field} must be a valid Eastern local ISO datetime.")
        return None
    if parsed.tzinfo is not None:
        errors.append(f"{field} must be local Eastern time without an embedded offset.")
        return None
    try:
        zone = ZoneInfo(EASTERN_ZONE)
    except ZoneInfoNotFoundError:
        errors.append("Eastern timezone data unavailable; install tzdata.")
        return None
    candidates = [parsed.replace(tzinfo=zone, fold=fold) for fold in (0, 1)]
    valid = [
        candidate for candidate in candidates
        if candidate.astimezone(timezone.utc).astimezone(zone).replace(tzinfo=None)
        == parsed
    ]
    if not valid:
        errors.append(f"{field} is a nonexistent time at a daylight-saving transition.")
        return None
    if len({candidate.utcoffset() for candidate in valid}) > 1:
        errors.append(f"{field} is ambiguous at a daylight-saving transition.")
        return None
    return valid[0]


def _price(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None
    return result if result.is_finite() and result >= 0 else None


def validate_batch(row: dict, marketing: dict, now: datetime,
                   expected_start: str | None = None) -> list[str]:
    """Return all blocking reasons for one row and its event-specific approval.

    marketing is the approval entry for this event, not the entire approval map.
    Approval fields must be explicitly completed by a reviewer. The adapter never
    grants approvals, updates SQL records or overrides a stale source timestamp.
    expected_start is a reviewed Eastern ISO start from config.json; a source
    that differs from it is blocked as stale.
    """
    if not isinstance(now, datetime) or now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("now must be an aware datetime.")
    marketing = marketing if isinstance(marketing, dict) else {}
    errors = []
    if row.get("timezone") != EASTERN_ZONE:
        errors.append("timezone must be America/New_York.")
    if row.get("mapping_match_count") != 1 or not row.get("batch_id"):
        errors.append("Exactly one valid event-to-LMS batch mapping is required.")
    if row.get("event_active") is not True:
        errors.append("Event is not active.")
    if row.get("course_active") is not True:
        errors.append("Mapped LMS course is not active.")
    if str(row.get("lms_status") or "").strip().casefold() != "active":
        errors.append("Mapped LMS batch status is not Active.")
    status = " ".join(str(row.get("event_status") or "").casefold().split())
    closed_phrases = (
        "enrollment full", "enrolment full", "sold out",
        "registration closed", "registrations closed",
        "enrollment closed", "enrolment closed", "cancelled", "canceled",
    )
    if status in {"full", "closed"} or any(phrase in status for phrase in closed_phrases):
        errors.append("Event status indicates full, closed or cancelled registration.")
    if not str(row.get("program_name") or "").strip():
        errors.append("Public program name is missing.")
    if not str(row.get("mode") or "").strip():
        errors.append("Delivery mode/location is missing.")

    start = _eastern_datetime(row.get("start_eastern"), "start_eastern", errors)
    end = _eastern_datetime(row.get("end_eastern"), "end_eastern", errors)
    if start is not None and start.astimezone(timezone.utc) <= now.astimezone(timezone.utc):
        errors.append("Event start must be in the future.")
    if start is not None and end is not None and end.astimezone(timezone.utc) <= start.astimezone(timezone.utc):
        errors.append("Event end must be after the event start.")
    if expected_start is not None:
        try:
            expected = datetime.fromisoformat(expected_start)
        except (TypeError, ValueError):
            expected = None
            errors.append("Configured expected_start_eastern is not a valid ISO datetime.")
        if expected is not None and (start is None or start.replace(tzinfo=None) != expected):
            errors.append(
                f"Event {row.get('event_id')} source is stale: the approved start is "
                f"{expected.strftime('%Y-%m-%d %H:%M')} America/New_York. Refresh/correct the source."
            )

    for current_key, reference_key in (
        ("price_usd", "reference_price_usd"),
        ("price_inr", "reference_price_inr"),
    ):
        current = _price(row.get(current_key))
        if current is None:
            errors.append(f"{current_key} must be a nonnegative currency amount.")
        reference_value = row.get(reference_key)
        if reference_value is not None:
            reference = _price(reference_value)
            if reference is None or (current is not None and reference < current):
                errors.append(f"{reference_key} must be nonnegative and not below the current price.")

    if marketing.get("mapping_verified") is not True:
        errors.append("Event-to-batch mapping has not been explicitly verified.")
    if marketing.get("registration_open") is not True:
        errors.append("Registration is not explicitly approved as open.")
    link = marketing.get("registration_url")
    try:
        parsed_link = urlsplit(link) if isinstance(link, str) else None
        valid_link = (
            parsed_link is not None and parsed_link.scheme == "https"
            and bool(parsed_link.hostname) and not parsed_link.username
            and not parsed_link.password and not any(char.isspace() for char in link)
        )
    except ValueError:
        valid_link = False
    if not valid_link:
        errors.append("An approved HTTPS registration_url is required.")
    for key in ("schedule_text", "approved_credential_text"):
        if not isinstance(marketing.get(key), str) or not marketing[key].strip():
            errors.append(f"Approved {key} is required.")
    if marketing.get("source_fingerprint") != batch_fingerprint(row):
        errors.append("source_fingerprint is missing or changed; review and reapprove current facts.")
    return errors

