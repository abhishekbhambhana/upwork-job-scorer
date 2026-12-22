"""Score an Upwork job post before spending Connects on it.

The score is 0 to 100, built from four parts:

- client  (35): payment verified, total spend, hire rate, rating
- budget  (25): money on the table compared with your floor
- intent  (20): words that show a real, scoped need vs. tire-kicking
- fit     (20): overlap between the post and your skills

Each part returns its points and the reasons behind them, so the result
reads like a short note from a bidder, not a black box.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Iterable

POSITIVE_INTENT = {
    "deadline": 3, "milestone": 3, "long-term": 4, "long term": 4, "ongoing": 4,
    "budget": 2, "scope": 3, "deliverables": 3, "requirements": 2, "start immediately": 3,
    "existing codebase": 3, "figma": 2, "spec": 2, "nda": 1, "retainer": 4,
}
NEGATIVE_INTENT = {
    "quick task": -3, "simple task": -3, "easy job": -4, "test task": -4, "unpaid": -10,
    "for free": -10, "cheap": -5, "lowest price": -6, "equity only": -8, "exposure": -5,
    "should take 1 hour": -4, "clone": -2, "asap!!!": -2, "contact me on": -10,
    "telegram": -6, "whatsapp": -6,
}
WORD = re.compile(r"[a-z0-9+#.]+")


@dataclass
class Job:
    """What you can read off a job post and its client panel."""

    title: str
    description: str
    budget: float | None = None          # fixed price, or hourly max rate
    hourly: bool = False
    payment_verified: bool = False
    client_spend: float = 0.0            # lifetime spend in USD
    hire_rate: float | None = None       # 0..1
    client_rating: float | None = None   # 0..5
    proposals: int | None = None         # "Proposals: 20 to 50" -> 35
    skills: list[str] = field(default_factory=list)


@dataclass
class Profile:
    """The bidder: skills to match and the smallest job worth taking."""

    skills: list[str]
    min_fixed: float = 300.0
    min_hourly: float = 25.0


@dataclass
class Part:
    name: str
    points: float
    max_points: float
    reasons: list[str]


@dataclass
class Score:
    total: int
    grade: str
    verdict: str
    parts: list[Part]
    red_flags: list[str]

    def as_dict(self) -> dict:
        return {
            "total": self.total,
            "grade": self.grade,
            "verdict": self.verdict,
            "red_flags": self.red_flags,
            "parts": [
                {"name": p.name, "points": round(p.points, 1), "max": p.max_points, "reasons": p.reasons}
                for p in self.parts
            ],
        }


def _mentions(phrase: str, text: str) -> bool:
    """True when the phrase stands on its own; a plural 's' is allowed."""
    return re.search(rf"(?<![a-z0-9]){re.escape(phrase)}s?(?![a-z0-9])", text) is not None


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def score_client(job: Job) -> Part:
    pts, why = 0.0, []
    if job.payment_verified:
        pts += 10
        why.append("payment verified")
    else:
        why.append("payment NOT verified")
    if job.client_spend >= 50_000:
        pts += 12; why.append(f"${job.client_spend:,.0f} spent: serious buyer")
    elif job.client_spend >= 10_000:
        pts += 9; why.append(f"${job.client_spend:,.0f} spent")
    elif job.client_spend >= 1_000:
        pts += 5; why.append(f"${job.client_spend:,.0f} spent")
    elif job.client_spend > 0:
        pts += 2; why.append("small spend history")
    else:
        why.append("no spend history")
    if job.hire_rate is not None:
        if job.hire_rate >= 0.7:
            pts += 8; why.append(f"hires {job.hire_rate:.0%} of posts")
        elif job.hire_rate >= 0.4:
            pts += 4; why.append(f"hires {job.hire_rate:.0%} of posts")
        else:
            why.append(f"low hire rate ({job.hire_rate:.0%})")
    if job.client_rating is not None:
        if job.client_rating >= 4.7:
            pts += 5; why.append(f"rated {job.client_rating:.1f} by freelancers")
        elif job.client_rating >= 4.0:
            pts += 2; why.append(f"rated {job.client_rating:.1f}")
        else:
            why.append(f"weak rating ({job.client_rating:.1f})")
    return Part("client", _clamp(pts, 0, 35), 35, why)


def score_budget(job: Job, profile: Profile) -> Part:
    if job.budget is None:
        return Part("budget", 10, 25, ["no budget stated: ask in the proposal"])
    floor = profile.min_hourly if job.hourly else profile.min_fixed
    unit = "/hr" if job.hourly else " fixed"
    ratio = job.budget / floor if floor else 1
    if ratio >= 3:
        pts = 25
    elif ratio >= 1.5:
        pts = 20
    elif ratio >= 1:
        pts = 14
    elif ratio >= 0.6:
        pts = 6
    else:
        pts = 0
    why = [f"${job.budget:,.0f}{unit} vs your floor ${floor:,.0f}{unit} ({ratio:.1f}x)"]
    return Part("budget", pts, 25, why)


def score_intent(job: Job) -> tuple[Part, list[str]]:
    text = f"{job.title}\n{job.description}".lower()
    pts, why, flags = 10.0, [], []
    for phrase, w in POSITIVE_INTENT.items():
        if _mentions(phrase, text):
            pts += w
            why.append(f"+ mentions '{phrase}'")
    for phrase, w in NEGATIVE_INTENT.items():
        if _mentions(phrase, text):
            pts += w
            why.append(f"- mentions '{phrase}'")
            if w <= -6:
                flags.append(f"'{phrase}' in post")
    words = len(WORD.findall(text))
    if words < 40:
        pts -= 4; why.append(f"thin post ({words} words)")
    elif words > 150:
        pts += 3; why.append(f"detailed post ({words} words)")
    if job.proposals is not None and job.proposals >= 50:
        pts -= 3; why.append(f"{job.proposals}+ proposals already")
    return Part("intent", _clamp(pts, 0, 20), 20, why), flags


def score_fit(job: Job, profile: Profile) -> Part:
    mine = {s.lower().strip() for s in profile.skills if s.strip()}
    if not mine:
        return Part("fit", 10, 20, ["no profile skills given"])
    text = f"{job.title} {job.description}".lower()
    listed = {s.lower().strip() for s in job.skills}
    hits = sorted(s for s in mine if s in listed or re.search(rf"(?<![a-z0-9]){re.escape(s)}(?![a-z0-9])", text))
    wanted = listed or mine
    share = len(hits) / max(1, min(len(wanted), len(mine)))
    pts = _clamp(share * 20, 0, 20)
    why = [f"matches: {', '.join(hits)}"] if hits else ["no skill overlap"]
    return Part("fit", pts, 20, why)


def grade_for(total: int) -> tuple[str, str]:
    if total >= 80:
        return "A", "Bid now. Write it for this client, not a template."
    if total >= 65:
        return "B", "Worth a bid if the opener can name their problem."
    if total >= 50:
        return "C", "Only if you have exact proof for this work."
    return "D", "Skip. Save the Connects."


def score_job(job: Job, profile: Profile) -> Score:
    client = score_client(job)
    budget = score_budget(job, profile)
    intent, flags = score_intent(job)
    fit = score_fit(job, profile)
    if not job.payment_verified and job.client_spend == 0:
        flags.append("unverified client with no history")
    parts = [client, budget, intent, fit]
    total = int(round(sum(p.points for p in parts)))
    if flags:
        total = min(total, 45)
    grade, verdict = grade_for(total)
    return Score(total, grade, verdict, parts, flags)


def score_many(jobs: Iterable[Job], profile: Profile) -> list[tuple[Job, Score]]:
    ranked = [(j, score_job(j, profile)) for j in jobs]
    ranked.sort(key=lambda pair: pair[1].total, reverse=True)
    return ranked
