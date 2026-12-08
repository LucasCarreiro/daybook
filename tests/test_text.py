from datetime import date

import pytest

from daybook.journal.text import count_words, reading_minutes, relative_day, shorten, unit, weekday_slug


@pytest.mark.parametrize(
    ("text", "words"),
    [
        ("", 0),
        ("one", 1),
        ("Two words", 2),
        ("don't stop", 2),
        ("well-known fact", 2),
        ("café com leite", 3),
        ("  - list item  ", 2),
        ("12:30 at the station", 5),
        ("— … !", 0),
    ],
)
def test_count_words(text, words):
    assert count_words(text) == words


@pytest.mark.parametrize(("words", "minutes"), [(0, 0), (1, 1), (220, 1), (221, 2), (1000, 5)])
def test_reading_minutes(words, minutes):
    assert reading_minutes(words) == minutes


def test_shorten_keeps_short_text_and_squeezes_spaces():
    assert shorten("  a   b\n c ", 20) == "a b c"


def test_shorten_cuts_at_a_word_boundary():
    text = "The quick brown fox jumps over the lazy dog"
    result = shorten(text, 20)
    assert result.endswith("…")
    assert len(result) <= 20
    assert result == "The quick brown fox…"


def test_shorten_drops_trailing_punctuation_before_the_ellipsis():
    assert shorten("Hello, world, again and again", 14) == "Hello, world…"


def test_shorten_cuts_long_words_hard():
    result = shorten("x" * 50, 10)
    assert result == "x" * 9 + "…"


def test_weekday_slug():
    assert weekday_slug(date(2026, 12, 7)) == "mon"
    assert weekday_slug(date(2026, 12, 13)) == "sun"


@pytest.mark.parametrize(
    ("day", "label"),
    [
        (date(2026, 12, 8), "Today"),
        (date(2026, 12, 7), "Yesterday"),
        (date(2026, 12, 9), "Tomorrow"),
        (date(2026, 12, 5), "3 days ago"),
        (date(2026, 11, 24), "2 weeks ago"),
        (date(2026, 11, 1), "5 weeks ago"),
        (date(2026, 6, 8), "6 months ago"),
        (date(2024, 12, 8), "2 years ago"),
        (date(2026, 12, 12), "In 4 days"),
        (date(2027, 12, 8), "In 12 months"),
    ],
)
def test_relative_day(day, label):
    assert relative_day(day, date(2026, 12, 8)) == label


def test_relative_day_switches_units_at_the_edges():
    today = date(2026, 12, 15)
    assert relative_day(date(2026, 12, 2), today) == "13 days ago"
    assert relative_day(date(2026, 12, 1), today) == "2 weeks ago"
    assert relative_day(date(2026, 10, 17), today) == "8 weeks ago"
    assert relative_day(date(2026, 10, 16), today) == "2 months ago"
    assert relative_day(date(2024, 12, 16), today) == "24 months ago"
    assert relative_day(date(2024, 12, 15), today) == "2 years ago"


def test_unit_uses_singular_for_one():
    assert unit(1, "week") == "1 week"
    assert unit(0, "day") == "0 days"
    assert unit(3, "year") == "3 years"
