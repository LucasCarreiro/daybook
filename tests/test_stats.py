from datetime import date, timedelta

from daybook.journal.stats import Fact, Streak, current_streak, longest_streak, runs, summarize

TODAY = date(2026, 12, 8)


def days(*offsets):
    return [TODAY - timedelta(days=offset) for offset in offsets]


def test_streak_length():
    assert Streak(date(2026, 1, 1), date(2026, 1, 1)).days == 1
    assert Streak(date(2026, 1, 30), date(2026, 2, 2)).days == 4


def test_runs_merge_duplicates_and_split_on_gaps():
    found = runs(days(0, 0, 1, 2, 5, 6, 9))
    assert [(run.start, run.end) for run in found] == [
        (TODAY - timedelta(days=9), TODAY - timedelta(days=9)),
        (TODAY - timedelta(days=6), TODAY - timedelta(days=5)),
        (TODAY - timedelta(days=2), TODAY),
    ]


def test_runs_of_nothing():
    assert runs([]) == []
    assert longest_streak([]) is None
    assert current_streak([], TODAY) is None


def test_runs_cross_month_and_leap_day():
    found = runs([date(2028, 2, 28), date(2028, 2, 29), date(2028, 3, 1)])
    assert len(found) == 1
    assert found[0].days == 3


def test_longest_streak_prefers_the_most_recent_tie():
    best = longest_streak(days(0, 1, 5, 6, 20, 21, 22))
    assert best.days == 3
    assert best.end == TODAY - timedelta(days=20)
    tie = longest_streak(days(0, 1, 5, 6))
    assert tie.end == TODAY


def test_current_streak_alive_today_or_yesterday():
    assert current_streak(days(0, 1, 2), TODAY).days == 3
    assert current_streak(days(1, 2), TODAY).days == 2
    assert current_streak(days(2, 3), TODAY) is None


def test_current_streak_ignores_future_entries():
    assert current_streak(days(-1, 0), TODAY).days == 1


def test_summary_of_nothing():
    summary = summarize([], TODAY)
    assert summary.entries == 0
    assert summary.average_words == 0
    assert summary.average_mood is None
    assert summary.favourite_weekday is None
    assert summary.coverage == 0.0
    assert summary.span_days == 0


def test_summary_numbers():
    facts = [
        Fact(date(2026, 12, 7), 100, 5, ("food", "home")),
        Fact(date(2026, 12, 7), 50, None, ("food",)),
        Fact(date(2026, 12, 8), 30, 3, ()),
        Fact(date(2026, 11, 2), 20, 1, ("Work",)),
    ]
    summary = summarize(facts, TODAY)
    assert summary.entries == 4
    assert summary.words == 200
    assert summary.average_words == 50
    assert summary.days_written == 3
    assert summary.first_day == date(2026, 11, 2)
    assert summary.last_day == date(2026, 12, 8)
    assert summary.current.days == 2
    assert summary.longest.days == 2
    assert summary.weekdays == [3, 1, 0, 0, 0, 0, 0]
    assert summary.favourite_weekday == "Monday"
    assert summary.moods == {1: 1, 2: 0, 3: 1, 4: 0, 5: 1}
    assert summary.rated == 3
    assert summary.average_mood == 3.0
    assert summary.top_tags == [("food", 2), ("home", 1), ("Work", 1)]
    assert summary.busiest_month == (2026, 12, 3)
    assert summary.longest_entry_words == 100
    assert summary.span_days == 37
    assert summary.coverage == round(100 * 3 / 37, 1)


def test_top_tags_limit():
    facts = [Fact(TODAY, 1, None, (f"t{index}",)) for index in range(12)]
    assert len(summarize(facts, TODAY, tag_limit=5).top_tags) == 5


def test_busiest_month_tie_goes_to_the_later_month():
    facts = [Fact(date(2026, 1, 3), 1), Fact(date(2026, 3, 3), 1)]
    assert summarize(facts, TODAY).busiest_month == (2026, 3, 1)


def test_favourite_weekday_tie_goes_to_the_earlier_day():
    facts = [Fact(date(2026, 12, 7), 1), Fact(date(2026, 12, 6), 1)]
    assert summarize(facts, TODAY).favourite_weekday == "Monday"
