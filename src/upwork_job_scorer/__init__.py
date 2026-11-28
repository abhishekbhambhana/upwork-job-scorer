"""upwork-job-scorer: decide which Upwork jobs deserve your Connects."""
from .scorer import Job, Part, Profile, Score, score_job, score_many

__all__ = ["Job", "Part", "Profile", "Score", "score_job", "score_many"]
__version__ = "1.0.0"
