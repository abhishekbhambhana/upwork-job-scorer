import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from upwork_job_scorer import Job, Profile, score_job, score_many  # noqa: E402

PROFILE = Profile(skills=["react", "node.js", "aws"], min_fixed=500, min_hourly=30)

GOOD = Job(
    title="Senior React + Node.js developer for long-term SaaS work",
    description=(
        "We have an existing codebase (React, Node.js on AWS) and a clear scope for the next "
        "three milestones. Deliverables and Figma files are ready. Ongoing work, about 20 hours "
        "a week, with a deadline for the first release in six weeks. " * 2
    ),
    budget=60, hourly=True, payment_verified=True, client_spend=85_000,
    hire_rate=0.8, client_rating=4.9, proposals=12, skills=["React", "Node.js", "AWS"],
)

BAD = Job(
    title="Quick task, cheap",
    description="Simple task, should take 1 hour. Contact me on telegram.",
    budget=20, payment_verified=False, client_spend=0,
)


class ScorerTests(unittest.TestCase):
    def test_good_job_grades_a(self):
        s = score_job(GOOD, PROFILE)
        self.assertGreaterEqual(s.total, 80, s.as_dict())
        self.assertEqual(s.grade, "A")
        self.assertEqual(s.red_flags, [])

    def test_bad_job_is_capped_and_flagged(self):
        s = score_job(BAD, PROFILE)
        self.assertLessEqual(s.total, 45)
        self.assertEqual(s.grade, "D")
        self.assertTrue(any("telegram" in f for f in s.red_flags))

    def test_parts_never_exceed_max(self):
        for job in (GOOD, BAD):
            for part in score_job(job, PROFILE).parts:
                self.assertGreaterEqual(part.points, 0)
                self.assertLessEqual(part.points, part.max_points)

    def test_missing_budget_is_neutral(self):
        job = Job(title="React app", description="Need help with a React app.", budget=None)
        part = next(p for p in score_job(job, PROFILE).parts if p.name == "budget")
        self.assertEqual(part.points, 10)

    def test_skill_match_respects_word_edges(self):
        job = Job(title="Reactivate old accounts", description="CRM cleanup work only.")
        part = next(p for p in score_job(job, PROFILE).parts if p.name == "fit")
        self.assertEqual(part.points, 0)

    def test_intent_ignores_phrases_inside_other_words(self):
        job = Job(title="Standard cyclone report", description="A special agenda.")
        part = next(p for p in score_job(job, PROFILE).parts if p.name == "intent")
        self.assertFalse(any("mentions" in r for r in part.reasons), part.reasons)

    def test_intent_counts_plurals(self):
        job = Job(title="React app", description="Three milestones, specs ready.")
        part = next(p for p in score_job(job, PROFILE).parts if p.name == "intent")
        self.assertIn("+ mentions 'milestone'", part.reasons)
        self.assertIn("+ mentions 'spec'", part.reasons)

    def test_score_many_sorts_best_first(self):
        ranked = score_many([BAD, GOOD], PROFILE)
        self.assertIs(ranked[0][0], GOOD)

    def test_cli_json(self):
        out = subprocess.run(
            [sys.executable, "-m", "upwork_job_scorer.cli", str(ROOT / "examples" / "jobs.json"),
             "--skills", "react,node.js,aws", "--json"],
            capture_output=True, text=True, check=True, env={"PYTHONPATH": str(ROOT / "src")},
        )
        data = json.loads(out.stdout)
        self.assertEqual(len(data), 3)
        self.assertGreaterEqual(data[0]["total"], data[-1]["total"])

    def run_cli(self, *args, stdin=""):
        return subprocess.run(
            [sys.executable, "-m", "upwork_job_scorer.cli", *args], input=stdin,
            capture_output=True, text=True, env={"PYTHONPATH": str(ROOT / "src")},
        )

    def test_cli_explains_bad_input(self):
        cases = {
            "{not json": "not valid JSON",
            '[{"title": "React app"}]': "job 1 is missing: description",
            "[3]": "job 1 is not an object",
        }
        for text, message in cases.items():
            out = self.run_cli("-", stdin=text)
            self.assertEqual(out.returncode, 2)
            self.assertIn(message, out.stderr)
            self.assertNotIn("Traceback", out.stderr)

    def test_cli_reads_csv(self):
        out = self.run_cli(str(ROOT / "examples" / "jobs.csv"), "--skills", "react,node.js", "--json")
        self.assertEqual(out.returncode, 0, out.stderr)
        data = json.loads(out.stdout)
        self.assertEqual(data[0]["title"], "React dashboard for logistics SaaS")
        client = next(p for p in data[0]["parts"] if p["name"] == "client")
        self.assertIn("$42,000 spent", client["reasons"])
        self.assertIn("hires 75% of posts", client["reasons"])

    def test_cli_min_score_hides_weak_jobs(self):
        jobs = str(ROOT / "examples" / "jobs.json")
        out = self.run_cli(jobs, "--skills", "react,node.js,aws", "--min-score", "65", "--json")
        data = json.loads(out.stdout)
        self.assertTrue(data)
        self.assertTrue(all(j["total"] >= 65 for j in data))
        self.assertIn("No jobs scored 101", self.run_cli(jobs, "--min-score", "101").stdout)

    def test_cli_explains_missing_file(self):
        out = self.run_cli("nope.json")
        self.assertEqual(out.returncode, 2)
        self.assertIn("can't read nope.json", out.stderr)


if __name__ == "__main__":
    unittest.main()
