from datetime import date

import pytest

from daybook.journal.monthgrid import DayCell, month_grid, shift_month, valid_month, weekday_headers


@pytest.mark.parametrize(
    ("start", "delta", "result"),
    [
        ((2026, 12), 1, (2027, 1)),
        ((2026, 1), -1, (2025, 12)),
        ((2026, 6), 0, (2026, 6)),
        ((2026, 6), 18, (2027, 12)),
        ((2026, 6), -30, (2023, 12)),
        ((9998, 12), 1, None),
        ((2, 1), -1, None),
    ],
)
def test_shift_month(start, delta, result):
    assert shift_month(*start, delta) == result


@pytest.mark.parametrize(
    ("year", "month", "ok"),
    [
        (2026, 1, True),
        (2026, 12, True),
        (2026, 0, False),
        (2026, 13, False),
        (1, 12, False),
        (9999, 1, False),
    ],
)
def test_valid_month(year, month, ok):
    assert valid_month(year, month) is ok


def test_weekday_headers():
    assert weekday_headers(0) == ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    assert weekday_headers(6) == ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]


def test_grid_covers_whole_weeks():
    weeks = month_grid(2026, 12, date(2026, 12, 8))
    assert all(len(week) == 7 for week in weeks)
    assert weeks[0][0].day == date(2026, 11, 30)
    assert weeks[-1][-1].day == date(2027, 1, 3)
    inside = [cell for week in weeks for cell in week if cell.in_month]
    assert len(inside) == 31


def test_grid_starting_on_sunday():
    weeks = month_grid(2026, 12, date(2026, 12, 8), first_weekday=6)
    assert weeks[0][0].day == date(2026, 11, 29)
    assert weeks[0][0].weekday == "sun"


def test_grid_flags_and_counts():
    info = {date(2026, 12, 2): (2, 4.5), date(2026, 12, 3): (1, None)}
    weeks = month_grid(2026, 12, date(2026, 12, 8), 0, info)
    cells = {cell.day: cell for week in weeks for cell in week}
    assert cells[date(2026, 12, 2)].count == 2
    assert cells[date(2026, 12, 2)].mood_level == 5
    assert cells[date(2026, 12, 3)].mood_level is None
    assert cells[date(2026, 12, 8)].is_today
    assert cells[date(2026, 12, 9)].is_future
    assert not cells[date(2026, 12, 7)].is_future
    assert not cells[date(2026, 11, 30)].in_month


@pytest.mark.parametrize(("mood", "level"), [(1.0, 1), (1.49, 1), (1.5, 2), (3.4, 3), (4.5, 5), (5.0, 5)])
def test_mood_level_rounds_half_up(mood, level):
    assert DayCell(date(2026, 1, 1), True, 1, mood).mood_level == level


@pytest.mark.parametrize(("count", "dots"), [(0, ""), (1, "•"), (3, "•••"), (9, "••••")])
def test_dots(count, dots):
    assert DayCell(date(2026, 1, 1), True, count).dots == dots


def test_february_in_leap_year():
    weeks = month_grid(2028, 2, date(2028, 2, 1))
    inside = [cell.day for week in weeks for cell in week if cell.in_month]
    assert inside[-1] == date(2028, 2, 29)
