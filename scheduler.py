"""
Module 2: SM-2 Spaced Repetition & Mastery Scheduler (scheduler.py)

Implements the classic SM-2 spaced repetition algorithm (used by Anki) to
update topic mastery and schedule the next optimal revision timestamp based
on grading quality (0 = complete blackout, 5 = perfect recall).
"""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone


@dataclass
class ScheduleState:
    repetitions: int
    interval_days: int
    ease_factor: float
    mastery: float  # 0.0 to 1.0
    next_review_at: str  # ISO-8601 UTC timestamp


def update_schedule(
    quality: int,
    repetitions: int,
    interval_days: int,
    ease_factor: float,
    now: datetime | None = None,
) -> ScheduleState:
    """Compute updated SM-2 interval, ease factor, mastery, and next review date."""
    if not 0 <= quality <= 5:
        raise ValueError("Quality score must be between 0 and 5.")

    current_time = now or datetime.now(timezone.utc)

    if quality < 3:
        # Failed recall: reset streak and review again tomorrow
        new_reps = 0
        new_interval = 1
    else:
        new_reps = repetitions + 1
        if new_reps == 1:
            new_interval = 1
        elif new_reps == 2:
            new_interval = 6
        else:
            new_interval = max(1, round(interval_days * ease_factor))

    # Standard SM-2 ease-factor update, clamped to >= 1.3
    new_ef = ease_factor + (0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02))
    new_ef = round(max(1.3, new_ef), 2)

    # Mastery score scales smoothly with successful repetitions and quality
    mastery = min(1.0, round((new_reps * 0.22) + (quality / 5.0) * 0.34, 2))
    if quality < 3:
        mastery = round(max(0.05, (quality / 5.0) * 0.3), 2)

    next_due = (current_time + timedelta(days=new_interval)).isoformat()

    return ScheduleState(
        repetitions=new_reps,
        interval_days=new_interval,
        ease_factor=new_ef,
        mastery=mastery,
        next_review_at=next_due,
    )
