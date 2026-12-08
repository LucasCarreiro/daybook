import json
from datetime import date, datetime, timedelta
from datetime import timezone as dt_timezone

import pytest

from daybook.journal import exchange
from daybook.journal.exchange import BackupError, parse_backup, restore
from daybook.journal.models import Entry, Tag

NOW = datetime(2026, 12, 8, 9, 30, tzinfo=dt_timezone.utc)


def backup_of(*entries, **extra):
    document = {"format": "daybook", "version": 1, "entries": list(entries)}
    document.update(extra)
    return json.dumps(document)


def item(**fields):
    base = {"date": "2026-11-02", "body": "Text"}
    base.update(fields)
    return base


def test_export_json_structure(alice, make_entry):
    make_entry(alice, "Hello", title="Hi", mood=4, tags=["a", "b"], starred=True)
    document = json.loads(exchange.export_json(alice, Entry.objects.owned_by(alice), now=NOW))
    assert document["format"] == "daybook"
    assert document["version"] == 1
    assert document["user"] == "alice"
    assert document["exported_at"] == "2026-12-08T09:30:00Z"
    [entry] = document["entries"]
    assert entry["title"] == "Hi"
    assert entry["body"] == "Hello"
    assert entry["mood"] == 4
    assert sorted(entry["tags"]) == ["a", "b"]
    assert entry["starred"] is True
    assert entry["created_at"].endswith("Z")


def test_export_json_keeps_unicode_readable(alice, make_entry):
    make_entry(alice, "Café ☕")
    assert "Café ☕" in exchange.export_json(alice, Entry.objects.all(), now=NOW)


def test_export_markdown(alice, make_entry):
    make_entry(alice, "First line\n\n- item", title="Day one", mood=5, tags=["trip"], starred=True)
    make_entry(alice, "Untitled body", days_ago=1)
    text = exchange.export_markdown(alice, Entry.objects.order_by("entry_date"), now=NOW)
    assert text.startswith("# Journal of alice\n")
    assert "· Day one" in text
    assert "*Mood: 😄 Great · Tags: trip · Starred*" in text
    assert "First line\n\n- item" in text
    assert "Untitled body" in text
    assert text.count("\n## ") == 2


def test_parse_backup_reads_entries():
    [entry] = parse_backup(
        backup_of(
            item(title=" Hi ", mood=3, tags=["x", "X"], starred=True, created_at="2026-11-02T08:00:00Z")
        )
    )
    assert entry.day == date(2026, 11, 2)
    assert entry.title == "Hi"
    assert entry.mood == 3
    assert entry.tags == ("x",)
    assert entry.starred is True
    assert entry.created_at == datetime(2026, 11, 2, 8, tzinfo=dt_timezone.utc)


def test_parse_backup_accepts_a_bare_list_and_naive_times():
    [entry] = parse_backup(json.dumps([item(created_at="2026-11-02T08:00:00")]))
    assert entry.created_at.tzinfo is not None


def test_parse_backup_accepts_missing_optional_fields():
    [entry] = parse_backup(backup_of({"date": "2026-01-01", "body": "x", "title": None, "tags": None}))
    assert entry.title == ""
    assert entry.tags == ()
    assert entry.mood is None
    assert entry.created_at is None


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("not json", "Not valid JSON"),
        ('"text"', "must be a JSON object or a list"),
        ('{"format": "other", "entries": []}', "is not a daybook backup"),
        ('{"version": 2, "entries": []}', "version 2 is not supported"),
        ('{"version": "1", "entries": []}', "is not supported"),
        ('{"entries": {}}', 'needs an "entries" list'),
        (backup_of("x"), "entry 1: must be an object"),
        (backup_of(item(), item(date=None)), "entry 2: needs a date"),
        (backup_of(item(date="2026-02-30")), "is not a date"),
        (backup_of(item(body="  ")), "needs a non-empty body"),
        (backup_of(item(body=5)), "needs a non-empty body"),
        (backup_of(item(title=7)), "title must be text"),
        (backup_of(item(title="x" * 201)), "longer than 200"),
        (backup_of(item(mood=6)), "mood must be"),
        (backup_of(item(mood=True)), "mood must be"),
        (backup_of(item(mood=2.5)), "mood must be"),
        (backup_of(item(tags="a,b")), "tags must be a list"),
        (backup_of(item(tags=["<x>"])), "may only use"),
        (backup_of(item(starred="yes")), "starred must be true or false"),
        (backup_of(item(created_at="yesterday")), "created_at 'yesterday' is not an ISO"),
        (backup_of(item(created_at=5)), "created_at must be text"),
        (backup_of(item(updated_at="soon")), "updated_at 'soon' is not an ISO"),
    ],
)
def test_parse_backup_errors(text, message):
    with pytest.raises(BackupError, match=message):
        parse_backup(text)


def test_parse_backup_limits_size(monkeypatch):
    monkeypatch.setattr(exchange, "MAX_ENTRIES", 2)
    with pytest.raises(BackupError, match="more than 2 entries"):
        parse_backup(backup_of(item(), item(), item()))


def test_restore_creates_entries_tags_and_keeps_times(alice):
    items = parse_backup(
        backup_of(
            item(
                title="A",
                tags=["trip", "food"],
                created_at="2026-11-02T08:00:00Z",
                updated_at="2026-11-03T08:00:00Z",
            ),
            item(title="B", tags=["trip"]),
        )
    )
    report = restore(alice, items)
    assert (report.created, report.skipped, report.tags_created) == (2, 0, 2)
    entry = Entry.objects.get(title="A")
    assert entry.created_at == datetime(2026, 11, 2, 8, tzinfo=dt_timezone.utc)
    assert entry.updated_at == datetime(2026, 11, 3, 8, tzinfo=dt_timezone.utc)
    assert entry.was_edited
    assert not Entry.objects.get(title="B").was_edited
    assert Tag.objects.filter(owner=alice).count() == 2
    assert report.sentence() == "Restored 2 entries."


def test_restore_skips_entries_already_present(alice, make_entry):
    make_entry(alice, "Text", entry_date=date(2026, 11, 2), title="A")
    items = parse_backup(backup_of(item(title="A"), item(title="A"), item(title="B")))
    report = restore(alice, items)
    assert (report.created, report.skipped) == (1, 2)
    assert report.sentence() == "Restored 1 entry, skipped 2 already in the journal."


def test_restore_can_allow_duplicates(alice, make_entry):
    make_entry(alice, "Text", entry_date=date(2026, 11, 2))
    report = restore(alice, parse_backup(backup_of(item(), item())), allow_duplicates=True)
    assert report.created == 2
    assert Entry.objects.count() == 3


def test_restore_dry_run_changes_nothing(alice):
    report = restore(alice, parse_backup(backup_of(item(tags=["x"]), item(title="2"))), dry_run=True)
    assert (report.created, report.tags_created) == (2, 1)
    assert report.sentence() == "Would restore 2 entries."
    assert Entry.objects.count() == 0
    assert Tag.objects.count() == 0


def test_restore_only_counts_new_tags(alice):
    Tag.objects.create(owner=alice, name="Trip", slug="trip")
    report = restore(
        alice, parse_backup(backup_of(item(tags=["trip", "new"]), item(title="b", tags=["NEW"])))
    )
    assert report.tags_created == 1


def test_restore_never_touches_other_users(alice, bob, make_entry):
    make_entry(bob, "Text", entry_date=date(2026, 11, 2))
    report = restore(alice, parse_backup(backup_of(item())))
    assert report.created == 1
    assert Entry.objects.owned_by(bob).count() == 1


def test_round_trip(alice, bob, make_entry):
    make_entry(alice, "One **bold**", title="1", mood=2, tags=["x"], starred=True, days_ago=3)
    make_entry(alice, "Two", days_ago=1)
    text = exchange.export_json(alice, Entry.objects.owned_by(alice).order_by("entry_date"))
    report = restore(bob, parse_backup(text))
    assert report.created == 2
    copied = Entry.objects.owned_by(bob).get(title="1")
    original = Entry.objects.owned_by(alice).get(title="1")
    assert copied.body == original.body
    assert copied.mood == 2
    assert copied.starred
    assert copied.entry_date == original.entry_date
    assert abs(copied.created_at - original.created_at) < timedelta(seconds=1)
    assert [tag.name for tag in copied.tags.all()] == ["x"]
    assert restore(alice, parse_backup(text)).skipped == 2
