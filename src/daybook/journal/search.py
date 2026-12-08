from __future__ import annotations

import re
from calendar import monthrange
from dataclasses import dataclass, field
from datetime import date, timedelta

from django.db.models import Q

from daybook.journal.models import Mood
from daybook.journal.tagging import tag_slug

TOKEN_RE = re.compile(r'(?P<neg>-)?(?:(?P<key>[A-Za-z]+):)?(?:"(?P<quoted>[^"]*)"?|(?P<bare>\S+))')
MOOD_RANGE_RE = re.compile(r"^(?P<low>[1-5])(?:-|\.\.)(?P<high>[1-5])$")
MOOD_COMPARE_RE = re.compile(r"^(?P<op><=|>=|<|>|=)?(?P<value>\w+)$")
MONTH_RE = re.compile(r"^(?P<year>\d{4})-(?P<month>\d{1,2})$")
MOOD_NAMES = {choice.label.lower(): choice.value for choice in Mood}
KEYS = {"tag", "mood", "is", "from", "to", "on", "year", "month", "title"}


@dataclass
class SearchQuery:
    text: str = ""
    words: list[str] = field(default_factory=list)
    excluded: list[str] = field(default_factory=list)
    title_words: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    excluded_tags: list[str] = field(default_factory=list)
    mood_low: int | None = None
    mood_high: int | None = None
    starred: bool | None = None
    start: date | None = None
    end: date | None = None
    problems: list[str] = field(default_factory=list)

    @property
    def active(self) -> bool:
        return any(
            [
                self.words,
                self.excluded,
                self.title_words,
                self.tags,
                self.excluded_tags,
                self.mood_low is not None,
                self.mood_high is not None,
                self.starred is not None,
                self.start,
                self.end,
            ]
        )

    def describe(self) -> list[str]:
        parts = [f"containing “{word}”" for word in self.words]
        parts += [f"title containing “{word}”" for word in self.title_words]
        parts += [f"without “{word}”" for word in self.excluded]
        parts += [f"tagged {slug}" for slug in self.tags]
        parts += [f"not tagged {slug}" for slug in self.excluded_tags]
        low, high = self.mood_low, self.mood_high
        if low is not None and high is not None and low == high:
            parts.append(f"mood {Mood(low).label}")
        elif low is not None and high is not None:
            parts.append(f"mood {Mood(low).label} to {Mood(high).label}")
        elif low is not None:
            parts.append(f"mood {Mood(low).label} or better")
        elif high is not None:
            parts.append(f"mood {Mood(high).label} or worse")
        if self.starred is True:
            parts.append("starred")
        elif self.starred is False:
            parts.append("not starred")
        if self.start and self.end and self.start == self.end:
            parts.append(f"on {self.start.isoformat()}")
        else:
            if self.start:
                parts.append(f"from {self.start.isoformat()}")
            if self.end:
                parts.append(f"until {self.end.isoformat()}")
        return parts


def parse_day(value: str, today: date) -> date | None:
    lowered = value.lower()
    if lowered == "today":
        return today
    if lowered == "yesterday":
        return today - timedelta(days=1)
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def parse_mood(value: str) -> tuple[int | None, int | None] | None:
    lowered = value.lower()
    ranged = MOOD_RANGE_RE.match(lowered)
    if ranged:
        low, high = sorted((int(ranged.group("low")), int(ranged.group("high"))))
        return low, high
    compared = MOOD_COMPARE_RE.match(lowered)
    if not compared:
        return None
    raw = compared.group("value")
    if raw.isdigit():
        number = int(raw)
    elif raw in MOOD_NAMES:
        number = MOOD_NAMES[raw]
    else:
        return None
    op = compared.group("op") or "="
    if op == ">":
        number += 1
        op = ">="
    elif op == "<":
        number -= 1
        op = "<="
    if not 1 <= number <= 5:
        return None
    if op == ">=":
        return number, None
    if op == "<=":
        return None, number
    return number, number


def narrow(query: SearchQuery, start: date | None, end: date | None) -> None:
    if start and (query.start is None or start > query.start):
        query.start = start
    if end and (query.end is None or end < query.end):
        query.end = end


def apply_filter(query: SearchQuery, key: str, value: str, negated: bool, today: date) -> bool:
    if key == "tag":
        slug = tag_slug(value)
        if not slug:
            return False
        (query.excluded_tags if negated else query.tags).append(slug)
        return True
    if key == "is":
        if value.lower() != "starred":
            return False
        query.starred = not negated
        return True
    if negated:
        return False
    if key == "title":
        query.title_words.append(value)
        return True
    if key == "mood":
        bounds = parse_mood(value)
        if bounds is None:
            return False
        low, high = bounds
        if low is not None:
            query.mood_low = max(low, query.mood_low or low)
        if high is not None:
            query.mood_high = min(high, query.mood_high or high)
        return True
    if key in {"from", "to", "on"}:
        day = parse_day(value, today)
        if day is None:
            return False
        narrow(query, None if key == "to" else day, None if key == "from" else day)
        return True
    if key == "year":
        if not (value.isdigit() and 1 <= int(value) <= 9999):
            return False
        year = int(value)
        narrow(query, date(year, 1, 1), date(year, 12, 31))
        return True
    if key == "month":
        match = MONTH_RE.match(value)
        if not match or not 1 <= int(match.group("month")) <= 12 or int(match.group("year")) < 1:
            return False
        year, month = int(match.group("year")), int(match.group("month"))
        narrow(query, date(year, month, 1), date(year, month, monthrange(year, month)[1]))
        return True
    return False


def parse_query(text: str, today: date) -> SearchQuery:
    query = SearchQuery(text=(text or "").strip())
    for match in TOKEN_RE.finditer(query.text):
        negated = bool(match.group("neg"))
        key = (match.group("key") or "").lower()
        quoted = match.group("quoted")
        value = quoted if quoted is not None else match.group("bare") or ""
        value = value.strip()
        if key and key not in KEYS:
            value = f"{match.group('key')}:{value}"
            key = ""
        if not key and value.endswith(":") and value[:-1].lower() in KEYS:
            query.problems.append(f"“{match.group(0)}” needs a value after the colon.")
            continue
        if not key:
            if not value or not any(char.isalnum() for char in value):
                continue
            (query.excluded if negated else query.words).append(value)
            continue
        if not value:
            query.problems.append(f"“{match.group(0)}” needs a value after the colon.")
            continue
        if not apply_filter(query, key, value, negated, today):
            query.problems.append(f"Ignored “{match.group(0)}”: {hint(key, negated)}")
    if query.start and query.end and query.start > query.end:
        query.problems.append("The date range is empty: the start comes after the end.")
    if query.mood_low is not None and query.mood_high is not None and query.mood_low > query.mood_high:
        query.problems.append("The mood range is empty.")
    return query


def hint(key: str, negated: bool) -> str:
    if negated and key not in {"tag", "is"}:
        return "only words, tags and is:starred can be excluded with a minus sign."
    return {
        "tag": "tags need letters or numbers.",
        "is": "the only flag is is:starred.",
        "mood": "use 1-5, a name like good, a comparison like >=4 or a range like 2-4.",
        "from": "dates look like 2026-12-08, today or yesterday.",
        "to": "dates look like 2026-12-08, today or yesterday.",
        "on": "dates look like 2026-12-08, today or yesterday.",
        "year": "years look like 2026.",
        "month": "months look like 2026-12.",
    }.get(key, "unknown filter.")


def filter_entries(queryset, query: SearchQuery):
    for word in query.words:
        queryset = queryset.filter(Q(title__icontains=word) | Q(body__icontains=word))
    for word in query.title_words:
        queryset = queryset.filter(title__icontains=word)
    for word in query.excluded:
        queryset = queryset.exclude(Q(title__icontains=word) | Q(body__icontains=word))
    for slug in query.tags:
        queryset = queryset.filter(tags__slug=slug)
    for slug in query.excluded_tags:
        queryset = queryset.exclude(tags__slug=slug)
    if query.mood_low is not None:
        queryset = queryset.filter(mood__gte=query.mood_low)
    if query.mood_high is not None:
        queryset = queryset.filter(mood__lte=query.mood_high)
    if query.starred is not None:
        queryset = queryset.filter(starred=query.starred)
    if query.start:
        queryset = queryset.filter(entry_date__gte=query.start)
    if query.end:
        queryset = queryset.filter(entry_date__lte=query.end)
    return queryset.distinct() if query.tags else queryset
