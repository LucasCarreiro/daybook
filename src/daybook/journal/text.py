from __future__ import annotations

import math
import re

WORD_RE = re.compile(r"\w[\w'’-]*")
SPACE_RE = re.compile(r"\s+")
WORDS_PER_MINUTE = 220
WEEKDAY_SLUGS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


def count_words(text: str) -> int:
    return len(WORD_RE.findall(text or ""))


def reading_minutes(words: int) -> int:
    if words <= 0:
        return 0
    return max(1, math.ceil(words / WORDS_PER_MINUTE))


def squeeze(text: str) -> str:
    return SPACE_RE.sub(" ", text or "").strip()


def shorten(text: str, limit: int, ellipsis: str = "…") -> str:
    flat = squeeze(text)
    if len(flat) <= limit:
        return flat
    cut = flat[: max(1, limit - len(ellipsis))]
    space = cut.rfind(" ")
    if flat[len(cut)] != " " and space >= limit // 2:
        cut = cut[:space]
    return cut.rstrip(" ,;:.-–—") + ellipsis


def weekday_slug(day) -> str:
    return WEEKDAY_SLUGS[day.weekday()]


def unit(count: int, name: str) -> str:
    return f"{count} {name}" + ("" if count == 1 else "s")


def relative_day(day, today) -> str:
    delta = (today - day).days
    if delta == 0:
        return "Today"
    if delta == 1:
        return "Yesterday"
    if delta == -1:
        return "Tomorrow"
    size = abs(delta)
    if size < 14:
        span = unit(size, "day")
    elif size < 60:
        span = unit(size // 7, "week")
    elif size < 730:
        span = unit(size // 30, "month")
    else:
        span = unit(size // 365, "year")
    return f"{span} ago" if delta > 0 else f"In {span}"
