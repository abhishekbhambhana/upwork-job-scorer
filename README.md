# upwork-job-scorer

[![tests](https://github.com/abhishekbhambhana/upwork-job-scorer/actions/workflows/tests.yml/badge.svg)](https://github.com/abhishekbhambhana/upwork-job-scorer/actions/workflows/tests.yml) ![Python 3.10 to 3.13](https://img.shields.io/badge/python-3.10%20to%203.13-2F6A3A) [![MIT license](https://img.shields.io/badge/license-MIT-2F6A3A)](LICENSE) [![release](https://img.shields.io/github/v/release/abhishekbhambhana/upwork-job-scorer?color=2F6A3A)](https://github.com/abhishekbhambhana/upwork-job-scorer/releases)

Score an Upwork job post from 0 to 100 before you spend Connects on it.

Most bidders lose their Connects on jobs that were never going to hire. This library reads the post and the client panel and gives you a grade and a short reason for every point, so you can skip the bad ones in seconds.

```
 95/100  [A]  Senior React + Node.js developer for long-term SaaS work
         Bid now. Write it for this client, not a template.
  client  ####################   35/35  payment verified; $85,000 spent: serious buyer; hires 80% of posts; rated 4.9 by freelancers
  budget  ################....   20/25  $60/hr vs your floor $30/hr (2.0x)
  intent  ####################   20/20  + mentions 'deadline'; + mentions 'milestone'; + mentions 'long-term'; ...
  fit     ####################   20/20  matches: aws, node.js, react

  0/100  [D]  Quick task, cheap
         Skip. Save the Connects.
  RED FLAG  'telegram' in post
  RED FLAG  unverified client with no history
```

## What it scores

| Part | Points | What it looks at |
|---|---|---|
| Client | 35 | Payment verified, lifetime spend, hire rate, rating from freelancers |
| Budget | 25 | Budget compared with your own floor (fixed or hourly) |
| Intent | 20 | Words that show a scoped need (milestones, deliverables, existing codebase) against tire-kicking (cheap, quick task, off-platform contact) |
| Fit | 20 | Overlap between your skills and the post, matched on whole words |

Red flags (off-platform contact, unpaid work, an unverified client with no history) cap the score at 45, whatever else the post says.

| Grade | Score | Verdict |
|---|---|---|
| A | 80+ | Bid now. Write it for this client. |
| B | 65 to 79 | Bid if your opener can name their problem. |
| C | 50 to 64 | Only with exact proof for this work. |
| D | under 50 | Skip. |

## Install

```bash
pip install git+https://github.com/abhishekbhambhana/upwork-job-scorer
```

Python 3.10+, no dependencies.

## Use it from the command line

```bash
upwork-job-scorer examples/jobs.json --skills "react,node.js,aws" --min-fixed 500 --min-hourly 30
```

Add `--min-score 65` to see only the jobs worth a bid. Add `--json` for machine-readable output. Pass `-` to read JSON from stdin.

Keep your jobs in a spreadsheet? Export it as CSV and pass that instead ([examples/jobs.csv](examples/jobs.csv)). Column names match the job fields below, skills are separated by `;`, and values like `$42,000`, `75%` and `yes` all work.

```bash
upwork-job-scorer examples/jobs.csv --skills "react,node.js"
```

## Use it from Python

```python
from upwork_job_scorer import Job, Profile, score_job

job = Job(
    title="Senior React developer, long-term",
    description="Existing codebase, clear milestones, ongoing work...",
    budget=60, hourly=True, payment_verified=True,
    client_spend=85_000, hire_rate=0.8, client_rating=4.9,
)
me = Profile(skills=["react", "node.js"], min_hourly=30)

result = score_job(job, me)
print(result.total, result.grade, result.verdict)
```

## Job fields

`title`, `description`, `budget`, `hourly`, `payment_verified`, `client_spend`, `hire_rate` (0 to 1), `client_rating` (0 to 5), `proposals`, `skills`. Only `title` and `description` are required.

## Tests

```bash
python -m unittest discover -s tests -v
```

## Why this exists

I have worked on Upwork since 2019 with 50+ freelancers and agencies and helped win 1,000+ contracts. The first filter on every job is the same few checks, and they belong in code. More about how I work at [Upwork Growth Desk](https://upgrowthdesk.com).

MIT licensed. Built by [Abhishek Bhambhana](https://github.com/abhishekbhambhana).
