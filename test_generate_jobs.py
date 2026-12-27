import unittest
import os
import runpy
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from generate_jobs import is_probably_job, rank_results, normalize_url, build_html

def listing(title, url, snippet=""):
    return {"title": title, "url": url, "snippet": snippet}

class Filters(unittest.TestCase):
    def test_aggregate_and_social_rejected(self):
        examples = [
            listing("Unrelated search results", "https://www.linkedin.com/jobs/%E6%B5%8B%E8%AF%95-jobs", "Recommended Navajo cargo pilot Arizona"),
            listing("St Paul Flight School", "https://www.linkedin.com/posts/school", "Phoenix PC-12 SIC for cargo"),
            listing("Caravan Pilot Profile", "https://linkedin.com/in/person", "PC-12 aviation"),
            listing("PC-12 Pilot Jobs", "https://indeed.com/q-pc12-pilot-jobs.html"),
            listing("Caravan Pilot Jobs", "https://pilotcareercenter.com/CARAVAN-PILOT-JOBS/TYPE-TRAINING"),
            listing("Pilot PC-12 SIC", "javascript:alert(1)"),
        ]
        for r in examples:
            self.assertFalse(is_probably_job(r), r["url"])
    def test_actual_cutter_pic_not_sic(self):
        r = listing("Pilot PC12 PIC - Phoenix, AZ - Indeed", "https://www.indeed.com/viewjob?jk=abc", "Flight crew for Cutter; similar jobs: PC-12 SIC")
        ranked = rank_results([r])[0]
        self.assertIn("PIC", ranked["tags"])
        self.assertIn("Arizona", ranked["tags"])
        self.assertNotIn("SIC", ranked["tags"])
        self.assertNotIn("SIC/right-seat path", ranked["reasons"])
        self.assertNotIn("Good entry turbine angle", ranked["reasons"])
    def test_actual_sic_accepted(self):
        r = listing("PC-12 First Officer - Phoenix, AZ", "https://linkedin.com/jobs/view/pc-12-first-officer-phoenix-1234", "Will train; mentions captain experience")
        ranked = rank_results([r])[0]
        self.assertIn("SIC", ranked["tags"])
        self.assertIn("Arizona", ranked["tags"])
        self.assertNotIn("PIC", ranked["tags"])
    def test_navigation_not_location_or_role(self):
        r = listing("C208 Caravan Pilot - Europe-UK", "https://pilotcareercenter.com/Pilot-Job-Posting-Pilot-Opening-Pilot-Job/24234/Europe-UK/Caravan-Pilot", "Phoenix Pittsburgh Portland Seattle Home based SIC jobs PIC jobs")
        ranked = rank_results([r])[0]
        self.assertNotIn("Arizona", ranked["tags"])
        self.assertNotIn("SIC", ranked["tags"])
        self.assertNotIn("PIC", ranked["tags"])
        self.assertNotIn("Commutable", ranked["tags"])
    def test_unrelated_aircraft_recommendation(self):
        r = listing("Learjet 60 Captain", "https://linkedin.com/jobs/view/learjet-captain-111", "King Air Captain. United States 6 days ago.")
        self.assertFalse(is_probably_job(r))
        r = listing("ATR First Officer", "https://pilotcareercenter.com/Pilot-Job-Posting-Pilot-Opening-Pilot-Job/23878/ATR-FO", "Operator also flies Caravan.")
        self.assertFalse(is_probably_job(r))
    def test_indeed_identity_preserved(self):
        self.assertNotEqual(normalize_url("https://indeed.com/viewjob?jk=a"), normalize_url("https://indeed.com/viewjob?jk=b"))
        self.assertEqual(normalize_url("https://indeed.com/viewjob?jk=a&utm_source=x"), normalize_url("https://indeed.com/viewjob?jk=a"))
    def test_real_entry_point_offline(self):
        script = Path(__file__).with_name("generate_jobs.py").resolve()
        fake_items = [
            {"title": "PC-12 SIC - Phoenix, AZ", "link": "https://linkedin.com/jobs/view/pc-12-sic-1", "snippet": "Pilot opening"},
            {"title": "Unrelated results", "link": "https://linkedin.com/jobs/random-jobs", "snippet": "PC-12 SIC Phoenix"},
        ]
        mock_requests = SimpleNamespace(get=lambda *a, **kw:
            SimpleNamespace(raise_for_status=lambda: None, json=lambda: {"items": fake_items}))
        original = Path.cwd()
        with tempfile.TemporaryDirectory() as directory:
            try:
                os.chdir(directory)
                with patch.dict(sys.modules, {"requests": mock_requests}), patch.dict(os.environ, {"GOOGLE_API_KEY": "offline-test", "GOOGLE_CX_ID": "offline-test"}):
                    runpy.run_path(str(script), run_name="__main__")
                page = Path("index.html").read_text(encoding="utf8")
                self.assertEqual(page.count('<article class="job-card'), 1)
                self.assertIn("PC-12 SIC - Phoenix, AZ", page)
                self.assertNotIn("Unrelated results", page)
            finally:
                os.chdir(original)

    def test_employer_ats_posting(self):
        self.assertTrue(is_probably_job(listing("King Air Captain", "https://jobs.lever.co/carrier/12345678-1234-1234-1234-123456789abc")))
        self.assertFalse(is_probably_job(listing("King Air Pilot Recruiter", "https://jobs.lever.co/carrier/12345678-1234-1234-1234-123456789abc")))

    def test_cached_snapshot_disclosure(self):
        page = build_html([], updated_on="2026-12-27 12:43 UTC", cached=True)
        self.assertIn("cached results, filters corrected; no new search", page)

if __name__ == "__main__":
    unittest.main()
