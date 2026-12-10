import sys, unittest
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
from notice_agent import analyze, parse_dates, to_ics, to_markdown

TODAY = date(2026, 12, 10)

HACK = """AI OpenBuild Student Hackathon
Build anything with AI. Solo builders and student teams of up to five are welcome.
Students above the age of majority may enter. Submission deadline: December 10, 2026 at 11:45 PM EST.
Registration is free. Submit a working prototype, screenshots and a short video walkthrough on Devpost.
Include your GitHub repository link and a presentation deck."""

SCHOLARSHIP = """Merit Scholarship 2027
Applications close on 15/01/2027. B.Tech students enrolled in a recognised university can apply.
Application fee Rs. 500. Upload your marksheet, bonafide certificate and a recent photograph.
Shortlisted candidates will attend an interview in February 2027."""

class TestAgent(unittest.TestCase):
    def test_hackathon_deadline(self):
        p = analyze(HACK, today=TODAY, profile="diploma student")
        self.assertIn("2026-12-10", p.primary_deadline)
        self.assertEqual(p.days_left, 0)
        self.assertIn("Free", p.fee)
        self.assertTrue(any("Urgent" in r for r in p.risks))
    def test_hackathon_docs(self):
        p = analyze(HACK, today=TODAY)
        for d in ["github", "video", "presentation"]:
            self.assertIn(d, p.documents)
    def test_scholarship_fee_and_date(self):
        p = analyze(SCHOLARSHIP, today=TODAY, profile="diploma student")
        self.assertIn("2027-01-15", p.primary_deadline)
        self.assertIn("500", p.fee)
        self.assertTrue(any("Eligibility risk" in r for r in p.risks))
        self.assertTrue(any("fee" in r.lower() for r in p.risks))
    def test_no_date_risk(self):
        p = analyze("A great workshop for students. Register soon and bring your ID card.", today=TODAY)
        self.assertIsNone(p.primary_deadline)
        self.assertTrue(any("No explicit date" in r for r in p.risks))
    def test_date_formats(self):
        ds = parse_dates("Due 2026-12-25, also 25 Dec 2026 and Dec 25, 2026", TODAY)
        self.assertTrue(all(d["date"] == "2026-12-25" for d in ds))
        self.assertGreaterEqual(len(ds), 1)
    def test_ics_and_markdown(self):
        p = analyze(HACK, today=TODAY)
        ics = to_ics(p)
        self.assertIn("BEGIN:VEVENT", ics); self.assertIn("20261210", ics)
        md = to_markdown(p)
        self.assertIn("Action plan", md); self.assertIn("2026-12-10", md)
    def test_summary_nonempty(self):
        p = analyze(SCHOLARSHIP, today=TODAY)
        self.assertGreaterEqual(len(p.summary), 1)
        self.assertIn(p.confidence, ("high", "medium", "low"))

if __name__ == "__main__":
    unittest.main(verbosity=2)
