from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, timedelta

WEEKDAY_NAMES = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


@dataclass(frozen=True)
class Streak:
    start: date
    end: date

    @property
    def days(self) -> int:
        return (self.end - self.start).days + 1


@dataclass(frozen=True)
class Fact:
    day: date
    words: int
    mood: int | None = None
    tags: tuple[str, ...] = ()


@dataclass
class Summary:
    entries: int = 0
    words: int = 0
    days_written: int = 0
    first_day: date | None = None
    last_day: date | None = None
    current: Streak | None = None
    longest: Streak | None = None
    weekdays: list[int] = field(default_factory=lambda: [0] * 7)
    moods: dict[int, int] = field(default_factory=lambda: {value: 0 for value in range(1, 6)})
    top_tags: list[tuple[str, int]] = field(default_factory=list)
    busiest_month: tuple[int, int, int] | None = None
    longest_entry_words: int = 0

    @property
    def average_words(self) -> int:
        return round(self.words / self.entries) if self.entries else 0

    @property
    def rated(self) -> int:
        return sum(self.moods.values())

    @property
    def average_mood(self) -> float | None:
        if not self.rated:
            return None
        total = sum(value * count for value, count in self.moods.items())
        return round(total / self.rated, 2)

    @property
    def favourite_weekday(self) -> str | None:
        if not self.entries:
            return None
        best = max(range(7), key=lambda index: (self.weekdays[index], -index))
        return WEEKDAY_NAMES[best]

    @property
    def span_days(self) -> int:
        if not self.first_day or not self.last_day:
            return 0
        return (self.last_day - self.first_day).days + 1

    @property
    def coverage(self) -> float:
        return round(100 * self.days_written / self.span_days, 1) if self.span_days else 0.0


def runs(days: Iterable[date]) -> list[Streak]:
    ordered = sorted(set(days))
    if not ordered:
        return []
    found = []
    start = previous = ordered[0]
    for day in ordered[1:]:
        if day - previous != timedelta(days=1):
            found.append(Streak(start, previous))
            start = day
        previous = day
    found.append(Streak(start, previous))
    return found


def longest_streak(days: Iterable[date]) -> Streak | None:
    best = None
    for streak in runs(days):
        if best is None or streak.days >= best.days:
            best = streak
    return best


def current_streak(days: Iterable[date], today: date) -> Streak | None:
    found = runs(day for day in days if day <= today)
    if not found:
        return None
    last = found[-1]
    if last.end >= today - timedelta(days=1):
        return last
    return None


def summarize(facts: Iterable[Fact], today: date, tag_limit: int = 8) -> Summary:
    facts = list(facts)
    summary = Summary()
    if not facts:
        return summary
    days = [fact.day for fact in facts]
    months = Counter((fact.day.year, fact.day.month) for fact in facts)
    tags = Counter(tag for fact in facts for tag in fact.tags)
    summary.entries = len(facts)
    summary.words = sum(fact.words for fact in facts)
    summary.days_written = len(set(days))
    summary.first_day = min(days)
    summary.last_day = max(days)
    summary.current = current_streak(days, today)
    summary.longest = longest_streak(days)
    summary.longest_entry_words = max(fact.words for fact in facts)
    for fact in facts:
        summary.weekdays[fact.day.weekday()] += 1
        if fact.mood in summary.moods:
            summary.moods[fact.mood] += 1
    summary.top_tags = sorted(tags.items(), key=lambda item: (-item[1], item[0].lower()))[:tag_limit]
    (year, month), count = max(months.items(), key=lambda item: (item[1], item[0]))
    summary.busiest_month = (year, month, count)
    return summary
