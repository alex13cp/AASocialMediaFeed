"""Offline tests: no database/network access and no production approvals."""
from copy import deepcopy
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
import os
import sys
import types
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from batch_data import (
    BatchDataError, PUBLIC_FIELDS, batch_fingerprint, batch_settings, fetch_batches,
    validate_batch,
)

NOW = datetime(2026, 10, 29, 12, 0, tzinfo=timezone.utc)


def sample_row():
    return {
        "event_id": 9, "batch_id": 15,
        "program_name": "ICF Level 1 - ACC Program",
        "start_eastern": "2026-11-22T04:00:00",
        "end_eastern": "2027-02-28T06:30:00",
        "timezone": "America/New_York",
        "price_usd": 1350, "price_inr": 135499,
        "reference_price_usd": 1999, "reference_price_inr": 199999,
        "mode": "Online", "event_active": True, "lms_status": "Active",
        "course_active": True, "event_status": "", "mapping_match_count": 1,
    }


def sample_approval(row):
    # Test fixture only, never written into a production approval file.
    return {
        "mapping_verified": True, "registration_open": True,
        "registration_url": "https://example.com/test-registration",
        "schedule_text": "Test-approved Sunday schedule.",
        "approved_credential_text": "Test-approved program description.",
        "source_fingerprint": batch_fingerprint(row),
    }


class BatchValidationTests(unittest.TestCase):
    def test_valid_future_record_with_specific_approval(self):
        row = sample_row()
        self.assertEqual(validate_batch(row, sample_approval(row), NOW), [])

    def test_stale_event_34_fails_even_with_matching_fingerprint(self):
        row = sample_row()
        row.update(event_id=34, batch_id=18, start_eastern="2026-11-29T08:00:00",
                   end_eastern="2027-03-07T10:30:00")
        expected = "2026-11-29T09:00:00"
        errors = validate_batch(row, sample_approval(row), NOW, expected)
        self.assertTrue(any("source is stale" in error for error in errors))
        row["start_eastern"] = expected
        self.assertEqual(validate_batch(row, sample_approval(row), NOW, expected), [])

    def test_expected_starts_come_from_config_with_legacy_fallback(self):
        self.assertEqual(batch_settings({}), (2, (1004, 1022), {"34": "2026-11-29T09:00:00"}))
        configured = {"batch": {"lms_course_id": 7, "public_course_ids": [11],
                                "expected_start_eastern": {"40": "2027-01-10T09:00:00"}}}
        self.assertEqual(batch_settings(configured), (7, (11,), {"40": "2027-01-10T09:00:00"}))
        # An explicit batch section without corrections means none apply.
        self.assertEqual(batch_settings({"batch": {}})[2], {})
        for bad in ({"lms_course_id": True}, {"public_course_ids": []},
                    {"public_course_ids": ["1004"]}, {"expected_start_eastern": ["34"]}):
            with self.assertRaises(BatchDataError):
                batch_settings({"batch": bad})

    def test_invalid_expected_start_blocks_instead_of_passing(self):
        row = sample_row()
        errors = validate_batch(row, sample_approval(row), NOW, "not a date")
        self.assertTrue(any("expected_start_eastern" in error for error in errors))

    def test_changed_price_or_schedule_invalidates_previous_approval(self):
        row = sample_row()
        approval = sample_approval(row)
        for key, new_value in (
            ("price_usd", 1400),
            ("start_eastern", "2026-11-22T05:00:00"),
            ("event_status", "New enrollment note"),
        ):
            changed = deepcopy(row)
            changed[key] = new_value
            errors = validate_batch(changed, approval, NOW)
            self.assertTrue(any("source_fingerprint" in error for error in errors), key)

    def test_currency_units_are_whole_and_fingerprint_is_numeric_stable(self):
        row = sample_row()
        equivalent = deepcopy(row)
        equivalent["price_usd"] = Decimal("1350.00")
        equivalent["price_inr"] = Decimal("135499")
        self.assertEqual(batch_fingerprint(row), batch_fingerprint(equivalent))
        self.assertEqual(row["price_usd"], 1350)
        self.assertEqual(row["price_inr"], 135499)
        self.assertEqual(validate_batch(row, sample_approval(row), NOW), [])

    def test_active_event_with_full_registration_is_blocked(self):
        row = sample_row()
        row["event_status"] = "Enrollment Full"
        self.assertTrue(any(
            "full, closed" in error for error in validate_batch(row, sample_approval(row), NOW)
        ))

    def test_missing_or_nonunique_mapping_is_blocked(self):
        for count, batch_id in ((0, None), (2, 15)):
            row = sample_row()
            row.update(mapping_match_count=count, batch_id=batch_id)
            self.assertTrue(any(
                "Exactly one" in error for error in validate_batch(row, sample_approval(row), NOW)
            ))

    def test_dates_and_prices_are_checked_separately_from_approval(self):
        row = sample_row()
        row.update(start_eastern="2026-10-01T04:00:00",
                   end_eastern="2026-09-01T06:30:00",
                   price_usd=-1, reference_price_inr=100)
        errors = validate_batch(row, sample_approval(row), NOW)
        for expected in ("future", "after the event start", "price_usd", "reference_price_inr"):
            self.assertTrue(any(expected in error for error in errors), expected)

    def test_active_flags_do_not_grant_marketing_approval(self):
        row = sample_row()
        errors = validate_batch(row, {}, NOW)
        for expected in ("explicitly verified", "explicitly approved as open",
                         "registration_url", "schedule_text", "approved_credential_text",
                         "source_fingerprint"):
            self.assertTrue(any(expected in error for error in errors), expected)

    def test_dst_ambiguous_and_nonexistent_times_are_blocked(self):
        for start, end, expected in (
            ("2026-11-01T01:30:00", "2026-11-01T03:30:00", "ambiguous"),
            ("2027-03-14T02:30:00", "2027-03-14T04:30:00", "nonexistent"),
        ):
            row = sample_row()
            row.update(start_eastern=start, end_eastern=end)
            self.assertTrue(any(
                expected in error for error in validate_batch(row, sample_approval(row), NOW)
            ))

    def test_naive_now_is_a_programming_error(self):
        row = sample_row()
        with self.assertRaisesRegex(ValueError, "aware"):
            validate_batch(row, sample_approval(row), datetime(2026, 10, 29))

    def test_invalid_or_unapproved_registration_links_fail(self):
        row = sample_row()
        for url in ("", "http://example.com/", "https://user:password@example.com/"):
            approval = sample_approval(row)
            approval["registration_url"] = url
            self.assertTrue(any(
                "registration_url" in error for error in validate_batch(row, approval, NOW)
            ))


class FakeCursor:
    def __init__(self, row):
        self.row = row
        self.description = [(key,) for key in row]
        self.executions = []
        self.closed = False

    def execute(self, query, parameters):
        self.executions.append((query, parameters))

    def fetchall(self):
        return [tuple(self.row.values())]

    def close(self):
        self.closed = True


class FakeConnection:
    def __init__(self, cursor):
        self.test_cursor = cursor
        self.closed = False

    def cursor(self):
        return self.test_cursor

    def close(self):
        self.closed = True


class BatchFetchTests(unittest.TestCase):
    def config(self):
        return {"sql": {"server": "sql1003.site4now.net",
                        "database": "test_database", "username": "test_reader"}}

    def test_parameterized_select_preserves_units_and_public_fields_only(self):
        row = sample_row()
        del row["timezone"]
        row["start_eastern"] = datetime(2026, 11, 22, 4)
        row["end_eastern"] = datetime(2027, 2, 28, 6, 30)
        row["price_usd"] = Decimal("1350")
        row["paymentcode"] = "PRIVATE_TEST_VALUE"
        cursor = FakeCursor(row)
        connection = FakeConnection(cursor)
        calls = []

        def connect(**kwargs):
            calls.append(kwargs)
            return connection

        driver = types.SimpleNamespace(connect=connect)
        with patch.dict(os.environ, {"ADHIGAM_SQL_PASSWORD": "TEST_SECRET"}), \
             patch.dict(sys.modules, {"mssql_python": driver}):
            result = fetch_batches(self.config())

        self.assertEqual(len(cursor.executions), 1)
        query, parameters = cursor.executions[0]
        self.assertEqual(parameters, (2, 1004, 1022))
        self.assertEqual(query.count("?"), len(parameters))
        self.assertRegex(query.lstrip(), r"^SELECT\b")
        self.assertNotRegex(query, r"(?i)\b(INSERT|UPDATE|DELETE|MERGE|EXEC)\b")
        self.assertEqual(calls[0]["encrypt"], "yes")
        self.assertEqual(calls[0]["trustservercertificate"], "no")
        self.assertEqual(calls[0]["timeout"], 30)
        self.assertEqual(calls[0]["pwd"], "TEST_SECRET")
        self.assertEqual(set(result[0]), set(PUBLIC_FIELDS))
        self.assertNotIn("PRIVATE_TEST_VALUE", str(result))
        self.assertEqual(result[0]["price_usd"], 1350)
        self.assertEqual(result[0]["price_inr"], 135499)
        self.assertEqual(result[0]["start_eastern"], "2026-11-22T04:00:00")
        self.assertTrue(cursor.closed and connection.closed)

    def test_configured_course_ids_set_parameters_and_placeholders(self):
        cursor = FakeCursor(sample_row())
        config = dict(self.config(), batch={"lms_course_id": 5, "public_course_ids": [10, 11, 12]})
        driver = types.SimpleNamespace(connect=lambda **kwargs: FakeConnection(cursor))
        with patch.dict(os.environ, {"ADHIGAM_SQL_PASSWORD": "TEST_SECRET"}), \
             patch.dict(sys.modules, {"mssql_python": driver}):
            fetch_batches(config)
        query, parameters = cursor.executions[0]
        self.assertEqual(parameters, (5, 10, 11, 12))
        self.assertEqual(query.count("?"), 4)
        self.assertNotIn("{", query)

    def test_connection_error_never_echoes_driver_message_or_password(self):
        def broken_connect(**kwargs):
            raise RuntimeError("Connection failed with pwd=TEST_SECRET")

        with patch.dict(os.environ, {"ADHIGAM_SQL_PASSWORD": "TEST_SECRET"}), \
             patch.dict(sys.modules, {"mssql_python": types.SimpleNamespace(connect=broken_connect)}):
            with self.assertRaises(BatchDataError) as captured:
                fetch_batches(self.config())
        self.assertNotIn("TEST_SECRET", str(captured.exception))
        self.assertNotIn("pwd=", str(captured.exception))

    def test_missing_password_stops_before_driver_import(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(BatchDataError, "ADHIGAM_SQL_PASSWORD"):
                fetch_batches(self.config())


if __name__ == "__main__":
    unittest.main()

