from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.utils import timezone

from daybook.journal.models import Entry, Tag


def test_display_title_prefers_the_title(alice, make_entry):
    entry = make_entry(alice, "Body text", title="  A title  ")
    assert entry.display_title == "A title"
    assert entry.has_title


def test_display_title_falls_back_to_the_text(alice, make_entry):
    entry = make_entry(
        alice, "**Went** to the coast and watched the boats come in for a very long time today"
    )
    assert not entry.has_title
    assert entry.display_title.startswith("Went to the coast")
    assert entry.display_title.endswith("…")
    assert len(entry.display_title) <= 60


def test_display_title_when_text_has_no_words(alice, make_entry):
    assert make_entry(alice, "---").display_title == "Untitled"


def test_word_count_and_reading_time(alice, make_entry):
    entry = make_entry(alice, "**one** two\n\n- three\n- four")
    assert entry.word_count == 4
    assert entry.reading_minutes == 1


def test_excerpt_is_plain_and_short(alice, make_entry):
    entry = make_entry(alice, "*word* " * 100)
    assert "*" not in entry.excerpt
    assert len(entry.excerpt) <= 220


def test_weekday_and_mood_face(alice, make_entry):
    entry = make_entry(alice, mood=5)
    assert entry.weekday in {"mon", "tue", "wed", "thu", "fri", "sat", "sun"}
    assert entry.mood_face == "😄"
    assert make_entry(alice).mood_face == ""


def test_string_and_url(alice, make_entry):
    entry = make_entry(alice, title="Hello")
    assert str(entry) == f"{entry.entry_date.isoformat()} Hello"
    assert entry.get_absolute_url() == f"/entries/{entry.pk}/"


def test_future_dates_are_invalid(alice, today):
    entry = Entry(owner=alice, body="x", entry_date=today + timedelta(days=1))
    with pytest.raises(ValidationError) as error:
        entry.full_clean()
    assert "entry_date" in error.value.message_dict


def test_today_and_past_dates_are_valid(alice, today):
    Entry(owner=alice, body="x", entry_date=today).full_clean()
    Entry(owner=alice, body="x", entry_date=today - timedelta(days=3000)).full_clean()


def test_default_date_is_today(alice, today):
    assert Entry.objects.create(owner=alice, body="x").entry_date == today


def test_ordering_newest_first(alice, make_entry):
    old = make_entry(alice, days_ago=5)
    first = make_entry(alice, days_ago=0)
    second = make_entry(alice, days_ago=0)
    assert list(Entry.objects.all()) == [second, first, old]


def test_neighbours_follow_the_ordering(alice, bob, make_entry):
    old = make_entry(alice, days_ago=5)
    first = make_entry(alice, days_ago=0)
    second = make_entry(alice, days_ago=0)
    make_entry(bob, days_ago=3)
    mine = Entry.objects.owned_by(alice)
    assert mine.newer_than(old).first() == first
    assert mine.newer_than(first).first() == second
    assert mine.newer_than(second).first() is None
    assert mine.older_than(second).first() == first
    assert mine.older_than(first).first() == old
    assert mine.older_than(old).first() is None


def test_neighbours_with_identical_timestamps(alice, make_entry):
    moment = timezone.now()
    a = make_entry(alice, created_at=moment)
    b = make_entry(alice, created_at=moment)
    mine = Entry.objects.owned_by(alice)
    assert mine.newer_than(a).first() == b
    assert mine.older_than(b).first() == a


def test_was_edited(alice, make_entry):
    entry = make_entry(alice)
    assert not entry.was_edited
    Entry.objects.filter(pk=entry.pk).update(updated_at=entry.created_at + timedelta(hours=2))
    entry.refresh_from_db()
    assert entry.was_edited


def test_tag_slug_unique_per_owner(alice, bob):
    Tag.objects.create(owner=alice, name="Travel", slug="travel")
    Tag.objects.create(owner=bob, name="Travel", slug="travel")
    with pytest.raises(IntegrityError):
        Tag.objects.create(owner=alice, name="travel", slug="travel")


def test_tag_url_searches_for_it(alice):
    tag = Tag.objects.create(owner=alice, name="São Paulo", slug="são-paulo")
    assert tag.get_absolute_url() == "/?q=tag%3As%C3%A3o-paulo"
    assert str(tag) == "São Paulo"


def test_deleting_a_user_removes_their_journal(alice, make_entry):
    make_entry(alice, tags=["x"])
    alice.delete()
    assert Entry.objects.count() == 0
    assert Tag.objects.count() == 0
