from datetime import date, timedelta

import pytest

from daybook.journal.models import Entry
from daybook.journal.search import filter_entries, parse_mood, parse_query

TODAY = date(2026, 12, 8)


def parse(text):
    return parse_query(text, TODAY)


def test_empty_query_is_inactive():
    query = parse("   ")
    assert not query.active
    assert query.describe() == []
    assert query.problems == []


def test_words_and_phrases():
    query = parse('bread "sunday market" -rain')
    assert query.words == ["bread", "sunday market"]
    assert query.excluded == ["rain"]
    assert query.active


def test_unterminated_quote_takes_the_rest():
    assert parse('"long walk home').words == ["long walk home"]


def test_punctuation_only_words_are_ignored():
    assert parse("- -- !!! ok").words == ["ok"]


def test_unknown_keys_are_plain_words():
    assert parse("note:paris").words == ["note:paris"]


def test_times_are_words():
    assert parse("10:30").words == ["10:30"]


def test_tags():
    query = parse('tag:Travel tag:"road trip" -tag:work')
    assert query.tags == ["travel", "road-trip"]
    assert query.excluded_tags == ["work"]


def test_title_words():
    assert parse("title:bread").title_words == ["bread"]


@pytest.mark.parametrize(
    ("value", "bounds"),
    [
        ("4", (4, 4)),
        ("good", (4, 4)),
        ("GREAT", (5, 5)),
        (">=4", (4, None)),
        (">3", (4, None)),
        ("<=2", (None, 2)),
        ("<2", (None, 1)),
        ("=3", (3, 3)),
        ("2-4", (2, 4)),
        ("4..2", (2, 4)),
        ("0", None),
        ("6", None),
        (">5", None),
        ("<1", None),
        ("happy", None),
        ("1-9", None),
    ],
)
def test_parse_mood(value, bounds):
    assert parse_mood(value) == bounds


def test_mood_filters_combine():
    query = parse("mood:>=2 mood:<=4")
    assert (query.mood_low, query.mood_high) == (2, 4)
    tighter = parse("mood:>=2 mood:>=4")
    assert tighter.mood_low == 4


def test_starred_flags():
    assert parse("is:starred").starred is True
    assert parse("-is:starred").starred is False
    bad = parse("is:happy")
    assert bad.starred is None
    assert "is:starred" in bad.problems[0]


def test_dates():
    query = parse("from:2026-01-01 to:2026-03-31")
    assert (query.start, query.end) == (date(2026, 1, 1), date(2026, 3, 31))
    assert parse("on:2026-02-14").start == parse("on:2026-02-14").end == date(2026, 2, 14)


def test_relative_dates():
    assert parse("on:today").start == TODAY
    assert parse("on:Yesterday").end == date(2026, 12, 7)


def test_year_and_month():
    year = parse("year:2025")
    assert (year.start, year.end) == (date(2025, 1, 1), date(2025, 12, 31))
    month = parse("month:2024-02")
    assert (month.start, month.end) == (date(2024, 2, 1), date(2024, 2, 29))
    december = parse("month:2026-12")
    assert december.end == date(2026, 12, 31)


def test_date_filters_narrow_each_other():
    query = parse("year:2026 month:2026-03 from:2026-03-10")
    assert (query.start, query.end) == (date(2026, 3, 10), date(2026, 3, 31))


@pytest.mark.parametrize(
    ("text", "fragment"),
    [
        ("mood:9", "use 1-5"),
        ("from:2026-13-01", "dates look like"),
        ("on:soon", "dates look like"),
        ("year:20x6", "years look like"),
        ("year:0", "years look like"),
        ("month:2026-13", "months look like"),
        ("month:march", "months look like"),
        ("tag:!!!", "tags need"),
        ("-mood:5", "minus sign"),
        ("-title:x", "minus sign"),
    ],
)
def test_problems_are_reported(text, fragment):
    query = parse(text)
    assert len(query.problems) == 1
    assert fragment in query.problems[0]
    assert text in query.problems[0]


@pytest.mark.parametrize("text", ["tag:", 'tag:""', "MOOD:", "-is:"])
def test_missing_value_is_reported(text):
    query = parse(text)
    assert len(query.problems) == 1
    assert "needs a value" in query.problems[0]
    assert not query.active


def test_empty_ranges_are_reported():
    assert "date range is empty" in parse("from:2026-05-01 to:2026-04-01").problems[0]
    assert "mood range is empty" in parse("mood:>=4 mood:<=2").problems[0]


def test_describe_lists_every_part():
    query = parse("bread -rain title:soup tag:food -tag:work mood:>=4 is:starred from:2026-01-01")
    assert query.describe() == [
        "containing “bread”",
        "title containing “soup”",
        "without “rain”",
        "tagged food",
        "not tagged work",
        "mood Good or better",
        "starred",
        "from 2026-01-01",
    ]


@pytest.mark.parametrize(
    ("text", "phrase"),
    [
        ("mood:3", "mood Okay"),
        ("mood:2-4", "mood Low to Good"),
        ("mood:<=2", "mood Low or worse"),
        ("-is:starred", "not starred"),
        ("on:2026-02-14", "on 2026-02-14"),
        ("to:2026-02-14", "until 2026-02-14"),
    ],
)
def test_describe_variants(text, phrase):
    assert phrase in parse(text).describe()


@pytest.fixture
def journal(alice, bob, make_entry):
    make_entry(
        alice, "Baked bread with rye flour", days_ago=1, title="Bread", mood=5, tags=["food"], starred=True
    )
    make_entry(
        alice, "Rain all day, soup for dinner", days_ago=2, title="Soup", mood=3, tags=["food", "home"]
    )
    make_entry(alice, "Long walk in the rain", days_ago=40, title="Walk", mood=4, tags=["outdoors"])
    make_entry(alice, "Quiet day at work", days_ago=400, mood=2, tags=["work"])
    make_entry(bob, "Bob baked bread too", days_ago=1, title="Bread", mood=5, tags=["food"])
    return alice


def titles(user, text, today):
    found = filter_entries(Entry.objects.owned_by(user), parse_query(text, today))
    return sorted(entry.title or entry.body for entry in found)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("", ["Bread", "Quiet day at work", "Soup", "Walk"]),
        ("bread", ["Bread"]),
        ("BREAD", ["Bread"]),
        ("rain", ["Soup", "Walk"]),
        ("rain -soup", ["Walk"]),
        ('"soup for dinner"', ["Soup"]),
        ("title:wal", ["Walk"]),
        ("tag:food", ["Bread", "Soup"]),
        ("tag:food tag:home", ["Soup"]),
        ("-tag:food", ["Quiet day at work", "Walk"]),
        ("mood:>=4", ["Bread", "Walk"]),
        ("mood:okay", ["Soup"]),
        ("is:starred", ["Bread"]),
        ("-is:starred", ["Quiet day at work", "Soup", "Walk"]),
        ("tag:nothing", []),
    ],
)
def test_filter_entries(journal, today, text, expected):
    assert titles(journal, text, today) == expected


def test_filter_by_dates(journal, today):
    assert titles(journal, "on:yesterday", today) == ["Bread"]
    assert titles(journal, f"from:{(today - timedelta(days=3)).isoformat()}", today) == ["Bread", "Soup"]
    assert titles(journal, f"to:{(today - timedelta(days=100)).isoformat()}", today) == ["Quiet day at work"]
    assert titles(
        journal,
        f"year:{(today - timedelta(days=400)).year} on:{(today - timedelta(days=400)).isoformat()}",
        today,
    ) == ["Quiet day at work"]


def test_filter_never_leaks_other_users(journal, bob, today):
    assert titles(bob, "bread", today) == ["Bread"]
    assert titles(bob, "rain", today) == []
