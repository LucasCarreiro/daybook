from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date

from daybook.journal.text import WEEKDAY_SLUGS

DAY_ABBREVIATIONS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
MIN_MONTH = (2, 1)
MAX_MONTH = (9998, 12)


@dataclass(frozen=True)
class DayCell:
    day: date
    in_month: bool
    count: int = 0
    mood: float | None = None
    is_today: bool = False
    is_future: bool = False

    @property
    def mood_level(self) -> int | None:
        if self.mood is None:
            return None
        return min(5, max(1, int(self.mood + 0.5)))

    @property
    def dots(self) -> str:
        return "•" * min(self.count, 4)

    @property
    def weekday(self) -> str:
        return WEEKDAY_SLUGS[self.day.weekday()]


def valid_month(year: int, month: int) -> bool:
    return 1 <= month <= 12 and MIN_MONTH <= (year, month) <= MAX_MONTH


def shift_month(year: int, month: int, delta: int) -> tuple[int, int] | None:
    index = year * 12 + (month - 1) + delta
    shifted = (index // 12, index % 12 + 1)
    return shifted if valid_month(*shifted) else None


def weekday_headers(first_weekday: int) -> list[str]:
    return [DAY_ABBREVIATIONS[(first_weekday + offset) % 7] for offset in range(7)]


def month_grid(
    year: int,
    month: int,
    today: date,
    first_weekday: int = 0,
    days: dict[date, tuple[int, float | None]] | None = None,
) -> list[list[DayCell]]:
    days = days or {}
    weeks = []
    for week in calendar.Calendar(first_weekday).monthdatescalendar(year, month):
        row = []
        for day in week:
            count, mood = days.get(day, (0, None))
            row.append(
                DayCell(
                    day=day,
                    in_month=day.month == month,
                    count=count,
                    mood=mood,
                    is_today=day == today,
                    is_future=day > today,
                )
            )
        weeks.append(row)
    return weeks
