import copy
from datetime import date, datetime, timezone
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from argparse import Namespace
import daily_pack as app
from batch_data import batch_fingerprint
from media import MediaFactError
from news import allowed_url, select_story

KIT=Path(__file__).resolve().parents[1]

class FrozenTime(datetime):
    @classmethod
    def now(cls, tz=None):
        value=cls(2026,10,29,6,0,tzinfo=timezone.utc)
        return value.astimezone(tz) if tz else value.replace(tzinfo=None)

class PackTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(dir=KIT / "tests")
        self.root=Path(self.temp.name)
        (self.root/"sample").mkdir()
        for name in ("batches.json","news.json"):
            (self.root/"sample"/name).write_bytes((KIT/"sample"/name).read_bytes())
        cfg=json.loads((KIT/"config.example.json").read_text())
        cfg["media"]["enabled"]=False
        (self.root/"config.example.json").write_text(json.dumps(cfg))
        (self.root/"config.json").write_text(json.dumps(cfg))
        (self.root/"batch-approvals.json").write_text("{}")
        self.args=Namespace(mode="demo",config=None,date="2026-10-29",kind="auto",
                            check_only=False,no_ai=True,no_media=True,video=False,refresh=False)
    def tearDown(self):
        assert self.root.resolve().is_relative_to((KIT / "tests").resolve())
        self.temp.cleanup()

    def test_demo_is_offline_idempotent_and_separate(self):
        with patch.object(app,"ROOT",self.root), patch.object(app,"fetch_batches",side_effect=AssertionError("network")), patch.object(app,"research",side_effect=AssertionError("api")):
            self.assertEqual(app.run(self.args),0)
            first=list((self.root/"packs").rglob("manifest.json"))
            self.assertEqual(app.run(self.args),0)
            self.assertEqual(len(first),1)
            self.assertEqual(len(list((self.root/"packs").rglob("manifest.json"))),1)
            self.assertIn("DEMO",(first[0].parent/"linkedin.txt").read_text())
            self.assertFalse((self.root/"state"/"history.json").exists())
            self.assertFalse((self.root/"state"/"latest-batch-review.json").exists())

    def test_changed_batch_invalidates_old_pack_and_reapproval_versions(self):
        row=json.loads((self.root/"sample"/"batches.json").read_text())[0]
        approved={"mapping_verified":True,"registration_open":True,
                  "registration_url":"https://adhigamavenue.com/",
                  "schedule_text":"Approved schedule","approved_credential_text":"Level 1 is education; ACC requires separate credentialing.",
                  "source_fingerprint":batch_fingerprint(row)}
        (self.root/"batch-approvals.json").write_text(json.dumps({"9":approved}))
        self.args.mode="live"; self.args.date=None; self.args.kind="batch"
        with patch.object(app,"ROOT",self.root), patch.object(app,"datetime",FrozenTime), patch.object(app,"fetch_batches",return_value=[row]):
            self.assertEqual(app.run(self.args),0)
            first=next((self.root/"packs").rglob("manifest.json"))
            (first.parent/"linkedin.txt").write_text("Reviewer edit retained.")
            row["price_usd"]=1400
            self.assertEqual(app.run(self.args),2)
            self.assertEqual(json.loads(first.read_text())["status"],"stale_do_not_post")
            approved["source_fingerprint"]=batch_fingerprint(row)
            (self.root/"batch-approvals.json").write_text(json.dumps({"9":approved}))
            self.assertEqual(app.run(self.args),0)
            self.assertEqual(len(list((self.root/"packs").rglob("manifest.json"))),2)
            self.assertEqual((first.parent/"linkedin.txt").read_text(),"Reviewer edit retained.")

    def test_weekly_news_days(self):
        self.assertEqual(set(app.TOPICS),{0,2,4,6})

    def test_accreditation_wording_comes_from_approval(self):
        row=json.loads((self.root/"sample"/"batches.json").read_text())[0]
        pack,_=app.batch_copy(row,{},date(2026,11,3),False)
        self.assertNotIn("ICF",pack["eyebrow"]+pack["subtitle"])
        approval={"eyebrow_text":"ICF Level 1 • Upcoming cohort","subtitle_text":"Approved subtitle",
                  "approved_credential_text":"Approved credential wording."}
        pack,captions=app.batch_copy(row,approval,date(2026,11,3),False)
        self.assertEqual((pack["eyebrow"],pack["subtitle"]),("ICF Level 1 • Upcoming cohort","Approved subtitle"))
        self.assertIn("Approved credential wording.",pack["video_scenes"][-1]["text"])
        self.assertIn("Approved credential wording.",captions["linkedin"])

    def test_carousel_cards_keep_their_own_labels(self):
        row=json.loads((self.root/"sample"/"batches.json").read_text())[0]
        approval={"approved_credential_text":"Approved credential wording."}
        pack,_=app.batch_copy(row,approval,date(2026,10,31),False)  # Saturday
        slides={slide["title"]:slide["fact_cards"] for slide in pack["carousel_slides"]}
        self.assertEqual([c["label"] for c in slides["Review the fee"]],["CURRENT FEE","INCLUDES"])
        self.assertEqual(slides["Review the fee"][0]["value"],"USD 1,350 / INR 135,499")
        self.assertEqual([c["label"] for c in slides["Check the schedule"]],["EASTERN TIME","INDIA TIME"])
        self.assertEqual(slides["Understand the pathway"][0]["value"],"Approved credential wording.")
        self.assertNotIn("carousel_slides",app.batch_copy(row,approval,date(2026,11,3),False)[0])

    def test_news_carousel_slides_override_main_question(self):
        story=json.loads((self.root/"sample"/"news.json").read_text())[0]
        pack,_=app.news_copy(story,date(2026,10,28),False)  # Wednesday
        self.assertEqual(pack["summary"],story["summary"])
        self.assertTrue(all(slide["question"]=="" for slide in pack["carousel_slides"]))
        self.assertIn(story["publisher"],pack["carousel_slides"][-1]["summary"])

    def test_truncated_fact_blocks_pack_without_recording_history(self):
        with patch.object(app,"ROOT",self.root), patch.object(app,"save_pack",side_effect=MediaFactError("Required fact did not fit.")):
            self.assertEqual(app.run(self.args),1)
        manifest=json.loads(next((self.root/"packs").rglob("manifest.json")).read_text())
        self.assertEqual(manifest["status"],"blocked_do_not_post")
        self.assertFalse(manifest["publish_approved"])
        self.assertFalse((self.root/"state"/"demo-history.json").exists())

    def test_news_refresh_reuses_verified_story_without_api_or_overwrite(self):
        story=json.loads((self.root/"sample"/"news.json").read_text())[0]
        (self.root/"news-inbox.json").write_text(json.dumps([story]))
        self.args.mode="live"; self.args.date=None; self.args.kind="news"
        with patch.object(app,"ROOT",self.root), patch.object(app,"datetime",FrozenTime), patch.object(
                app,"research",side_effect=AssertionError("refresh must not call API")):
            self.assertEqual(app.run(self.args),0)
            first=next((self.root/"packs").rglob("manifest.json"))
            (first.parent/"linkedin.txt").write_text("Reviewer edit retained.")
            self.args.refresh=True
            self.assertEqual(app.run(self.args),0)
            manifests=list((self.root/"packs").rglob("manifest.json"))
            self.assertEqual(len(manifests),2)
            self.assertEqual((first.parent/"linkedin.txt").read_text(),"Reviewer edit retained.")
            latest=max(manifests,key=lambda p:p.parent.name)
            inputs=json.loads((latest.parent/"verified-inputs.json").read_text())
            self.assertEqual(inputs["story"]["url"],story["url"])
            self.assertEqual(inputs["research"]["method"],"refreshed previously verified input")

class NewsTests(unittest.TestCase):
    def setUp(self):
        self.config=json.loads((KIT/"config.example.json").read_text())
        self.story=json.loads((KIT/"sample"/"news.json").read_text())[0]
    def test_strict_domain_and_date_rules(self):
        self.assertTrue(allowed_url(self.story["url"],self.config["news"]["allowed_domains"]))
        self.assertFalse(allowed_url("https://emccglobal.org.evil.example/news",self.config["news"]["allowed_domains"]))
        self.assertFalse(allowed_url("https://user:pass@emccglobal.org/news",self.config["news"]["allowed_domains"]))
        self.assertIsNotNone(select_story([self.story],self.config,date(2026,10,29)))
        for field,value in (("published_at","2027-01-01"),("published_at","2020-01-01"),("publication_date_verified",False)):
            bad=dict(self.story); bad[field]=value
            self.assertIsNone(select_story([bad],self.config,date(2026,10,29)))
    def test_url_tracking_does_not_defeat_dedup(self):
        used=[self.story["url"]+"?utm_source=linkedin"]
        self.assertIsNone(select_story([self.story],self.config,date(2026,10,29),used))

if __name__=="__main__":
    unittest.main()
