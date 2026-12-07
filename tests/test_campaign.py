"""Campaign strategy: countdown stages, lead capture, tracking and the evergreen bank."""
from datetime import date, datetime
from pathlib import Path
import sys
import unittest
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import campaign

HOSTS = ("adhigamavenue.com",)


class StageTests(unittest.TestCase):
    def test_stage_follows_days_to_start(self):
        day = date(2026, 11, 13)
        for days, name in ((60, "launch"), (35, "launch"), (34, "proof"), (15, "proof"),
                           (14, "consider"), (11, "consider"), (10, "countdown"), (4, "countdown"),
                           (3, "final"), (0, "final"), (-2, "final")):
            self.assertEqual(campaign.cohort_stage(days, day)["name"], name, days)

    def test_hooks_rotate_by_day_and_fill_without_stray_braces(self):
        hooks = {campaign.cohort_stage(9, date(2026, 11, d))["hook"] for d in range(1, 8)}
        self.assertGreater(len(hooks), 1)
        text = campaign.fill(campaign.STAGES[3]["hooks"][0], cohort="Nov 22 Cohort", days=9)
        self.assertEqual(text, "The Nov 22 Cohort starts in 9 days.")
        self.assertNotIn("{", campaign.fill("Starts {when} {unknown}.", when="today"))

    def test_when_text(self):
        self.assertEqual([campaign.when_text(n) for n in (0, 1, 3)], ["today", "tomorrow", "in 3 days"])


class LeadAndTrackingTests(unittest.TestCase):
    def test_lead_capture_requires_text_and_https(self):
        good = {"lead_capture": {"text": "WhatsApp LEVEL1", "url": "https://wa.me/919022725030?text=LEVEL1",
                                 "button": "WhatsApp LEVEL1"}}
        self.assertEqual(campaign.lead_capture(good)["button"], "WHATSAPP LEVEL1")
        for bad in ({}, {"lead_capture": {"text": "", "url": "https://wa.me/1"}},
                    {"lead_capture": {"text": "x", "url": "http://wa.me/1"}}):
            self.assertIsNone(campaign.lead_capture(bad))

    def test_own_links_get_utm_and_other_links_are_untouched(self):
        own = campaign.tracked_url("https://adhigamavenue.com/Home/ICFLevel1ACCProgram",
                                   "linkedin", "2026-11-13_batch-v01", "level1-acc", HOSTS)
        query = parse_qs(urlsplit(own).query)
        self.assertEqual(query["utm_source"], ["linkedin"])
        self.assertEqual(query["utm_content"], ["2026-11-13_batch-v01"])
        self.assertEqual(query["utm_campaign"], ["level1-acc"])
        news = "https://coachingfederation.org/blog/x/"
        self.assertEqual(campaign.tracked_url(news, "linkedin", "c", "k", HOSTS), news)
        kept = campaign.tracked_url("https://www.adhigamavenue.com/?utm_source=email", "facebook", "c", "k", HOSTS)
        self.assertEqual(parse_qs(urlsplit(kept).query)["utm_source"], ["email"])

    def test_whatsapp_link_carries_platform_and_date_code(self):
        url = campaign.tracked_url("https://wa.me/919022725030?text=LEVEL1", "instagram",
                                   "2026-11-13_batch-v01", "level1-acc", HOSTS)
        self.assertEqual(parse_qs(urlsplit(url).query)["text"], ["LEVEL1 (IG-1113)"])

    def test_caption_tracking_keeps_surrounding_text(self):
        text = "Details: https://adhigamavenue.com/x\nSource: https://emccglobal.org/y"
        tracked = campaign.track_caption(text, "facebook", "c1", "level1-acc", HOSTS)
        self.assertIn("utm_source=facebook", tracked)
        self.assertTrue(tracked.endswith("Source: https://emccglobal.org/y"))

    def test_tracked_hosts_from_brand_website(self):
        self.assertEqual(campaign.tracked_hosts({"brand": {"website": "https://www.example.org/"}}),
                         ("example.org",))
        self.assertEqual(campaign.tracked_hosts({}), ("adhigamavenue.com",))

    def test_results_log_names_tracking_code(self):
        log = campaign.results_log("2026-11-13_batch-v01")
        self.assertIn("2026-11-13_batch-v01", log)
        self.assertIn("LinkedIn |", log)


class BankAndProofTests(unittest.TestCase):
    def item(self, item_id, **extra):
        base = {"id": item_id, "type": "faq", "approved": True, "title": "T", "summary": "S",
                "why_it_matters": "W", "question": "Q"}
        return dict(base, **extra)

    def test_bank_uses_only_approved_complete_non_template_items(self):
        bank = [self.item("a", approved=False), self.item("b", summary=""),
                self.item("c", title="TEMPLATE: replace"), self.item("d")]
        self.assertEqual(campaign.pick_bank_item(bank, [])["id"], "d")
        self.assertIsNone(campaign.pick_bank_item(bank[:3], []))

    def test_bank_rotates_least_recently_used(self):
        bank = [self.item("a"), self.item("b"), self.item("c")]
        self.assertEqual(campaign.pick_bank_item(bank, [])["id"], "a")
        self.assertEqual(campaign.pick_bank_item(bank, ["a"])["id"], "b")
        self.assertEqual(campaign.pick_bank_item(bank, ["a", "b", "c", "a"])["id"], "b")

    def test_choose_template_suits_type_and_is_stable(self):
        from media import INSIGHT_TEMPLATES
        day = date(2026, 12, 7)
        for item_type, preferred in campaign.TEMPLATE_BY_TYPE.items():
            chosen = campaign.choose_template(self.item("x", type=item_type), (), day)
            self.assertIn(chosen, INSIGHT_TEMPLATES)
            self.assertIn(chosen, preferred)
        # Deterministic for the same item and day.
        again = campaign.choose_template(self.item("x", type="tool"), (), day)
        self.assertEqual(again, campaign.choose_template(self.item("x", type="tool"), (), day))

    def test_choose_template_avoids_recently_used(self):
        day = date(2026, 12, 7)
        item = self.item("y", type="insight")
        natural = campaign.choose_template(item, (), day)
        varied = campaign.choose_template(item, [natural], day)
        self.assertNotEqual(varied, natural)
        self.assertIn(varied, campaign.TEMPLATE_BY_TYPE["insight"])

    def test_social_proof_only_for_future_full_cohorts(self):
        rows = [{"id": 1, "full": True, "start": datetime(2026, 11, 15)},
                {"id": 2, "full": True, "start": datetime(2026, 10, 1)},
                {"id": 3, "full": False, "start": datetime(2026, 11, 22)}]
        result = campaign.social_proof_suggestions(rows, lambda r: r["full"], lambda r: r["start"],
                                                   date(2026, 11, 13))
        self.assertEqual(result, ["Our 15 Nov 2026 cohort is full."])


if __name__ == "__main__":
    unittest.main()
