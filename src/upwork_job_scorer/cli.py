"""Command line: score one job (JSON file) or a list of jobs.

    upwork-job-scorer job.json --skills "react,node.js,aws" --min-fixed 500
    upwork-job-scorer jobs.json --skills react,node.js --json
"""
from __future__ import annotations

import argparse
import json
import sys

from .scorer import Job, Profile, score_many

FIELDS = set(Job.__dataclass_fields__)


def _load(path: str) -> list[Job]:
    with (sys.stdin if path == "-" else open(path, encoding="utf-8")) as fh:
        data = json.load(fh)
    return _to_jobs(data if isinstance(data, list) else [data])


def _to_jobs(items: list) -> list[Job]:
    jobs = []
    for n, item in enumerate(items, 1):
        if not isinstance(item, dict):
            raise ValueError(f"job {n} is not an object with fields")
        missing = [f for f in ("title", "description") if not item.get(f)]
        if missing:
            raise ValueError(f"job {n} is missing: {', '.join(missing)}")
        jobs.append(Job(**{k: v for k, v in item.items() if k in FIELDS}))
    return jobs


def _bar(points: float, max_points: float, width: int = 20) -> str:
    filled = int(round(width * points / max_points)) if max_points else 0
    return "#" * filled + "." * (width - filled)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="upwork-job-scorer", description="Score Upwork job posts 0 to 100.")
    ap.add_argument("file", help="JSON file with one job or a list of jobs ('-' for stdin)")
    ap.add_argument("--skills", default="", help="comma-separated skills to match")
    ap.add_argument("--min-fixed", type=float, default=300.0, help="smallest fixed budget worth a bid")
    ap.add_argument("--min-hourly", type=float, default=25.0, help="smallest hourly rate worth a bid")
    ap.add_argument("--json", action="store_true", help="print JSON instead of a report")
    args = ap.parse_args(argv)

    profile = Profile(
        skills=[s for s in args.skills.split(",") if s.strip()],
        min_fixed=args.min_fixed,
        min_hourly=args.min_hourly,
    )
    try:
        jobs = _load(args.file)
    except OSError as e:
        ap.error(f"can't read {args.file}: {e.strerror}")
    except json.JSONDecodeError as e:
        ap.error(f"{args.file} is not valid JSON (line {e.lineno}: {e.msg})")
    except ValueError as e:
        ap.error(str(e))
    ranked = score_many(jobs, profile)

    if args.json:
        print(json.dumps([{"title": j.title, **s.as_dict()} for j, s in ranked], indent=2))
        return 0

    for job, s in ranked:
        print(f"\n{s.total:>3}/100  [{s.grade}]  {job.title}")
        print(f"         {s.verdict}")
        for p in s.parts:
            print(f"  {p.name:<7} {_bar(p.points, p.max_points)} {p.points:>4.0f}/{p.max_points:<3.0f} {'; '.join(p.reasons)}")
        for flag in s.red_flags:
            print(f"  RED FLAG  {flag}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
