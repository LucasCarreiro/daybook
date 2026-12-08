from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date, datetime
from datetime import timezone as dt_timezone

from django.db import transaction
from django.utils import timezone

from daybook import __version__
from daybook.journal.models import MOOD_FACES, Entry, Mood
from daybook.journal.tagging import TagError, parse_tag_names, resolve_tags, tag_slug

FORMAT_NAME = "daybook"
FORMAT_VERSION = 1
MAX_ENTRIES = 50_000


class BackupError(ValueError):
    pass


@dataclass(frozen=True)
class EntryData:
    day: date
    body: str
    title: str = ""
    mood: int | None = None
    tags: tuple[str, ...] = ()
    starred: bool = False
    created_at: datetime | None = None
    updated_at: datetime | None = None

    @property
    def fingerprint(self) -> tuple[str, str, str]:
        return (self.day.isoformat(), self.title.strip(), self.body.strip())


@dataclass
class RestoreReport:
    created: int = 0
    skipped: int = 0
    tags_created: int = 0
    dry_run: bool = False
    created_ids: list[int] = field(default_factory=list)

    def sentence(self) -> str:
        verb = "Would restore" if self.dry_run else "Restored"
        entries = "entry" if self.created == 1 else "entries"
        text = f"{verb} {self.created} {entries}"
        if self.skipped:
            text += f", skipped {self.skipped} already in the journal"
        return text + "."


def stamp(moment: datetime) -> str:
    return moment.astimezone(dt_timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def entry_payload(entry: Entry) -> dict:
    return {
        "date": entry.entry_date.isoformat(),
        "title": entry.title,
        "body": entry.body,
        "mood": entry.mood,
        "tags": [tag.name for tag in entry.tags.all()],
        "starred": entry.starred,
        "created_at": stamp(entry.created_at),
        "updated_at": stamp(entry.updated_at),
    }


def export_json(user, entries, now: datetime | None = None) -> str:
    document = {
        "format": FORMAT_NAME,
        "version": FORMAT_VERSION,
        "app_version": __version__,
        "exported_at": stamp(now or timezone.now()),
        "user": user.get_username(),
        "entries": [entry_payload(entry) for entry in entries],
    }
    return json.dumps(document, ensure_ascii=False, indent=2) + "\n"


def markdown_heading(entry: Entry) -> str:
    when = entry.entry_date.strftime("%A, %d %B %Y")
    return f"{when} · {entry.title.strip()}" if entry.title.strip() else when


def export_markdown(user, entries, now: datetime | None = None) -> str:
    moment = timezone.localtime(now or timezone.now())
    lines = [
        f"# Journal of {user.get_username()}",
        "",
        f"Exported {moment.strftime('%Y-%m-%d %H:%M')} from daybook {__version__}.",
    ]
    for entry in entries:
        lines += ["", f"## {markdown_heading(entry)}", ""]
        details = []
        if entry.mood:
            details.append(f"Mood: {MOOD_FACES[entry.mood]} {Mood(entry.mood).label}")
        names = [tag.name for tag in entry.tags.all()]
        if names:
            details.append("Tags: " + ", ".join(names))
        if entry.starred:
            details.append("Starred")
        if details:
            lines += ["*" + " · ".join(details) + "*", ""]
        lines.append(entry.body.strip())
    return "\n".join(lines) + "\n"


def need(condition: bool, where: str, problem: str) -> None:
    if not condition:
        raise BackupError(f"{where}: {problem}")


def parse_moment(value, where: str, name: str) -> datetime | None:
    if value in (None, ""):
        return None
    need(isinstance(value, str), where, f"{name} must be text")
    text = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        moment = datetime.fromisoformat(text)
    except ValueError:
        raise BackupError(f"{where}: {name} {value!r} is not an ISO date and time") from None
    if timezone.is_naive(moment):
        moment = moment.replace(tzinfo=dt_timezone.utc)
    return moment


def parse_entry(raw, number: int) -> EntryData:
    where = f"entry {number}"
    need(isinstance(raw, dict), where, "must be an object")
    day_text = raw.get("date")
    need(isinstance(day_text, str), where, "needs a date like 2026-12-08")
    try:
        day = date.fromisoformat(day_text)
    except ValueError:
        raise BackupError(f"{where}: {day_text!r} is not a date like 2026-12-08") from None
    body = raw.get("body")
    need(isinstance(body, str) and body.strip() != "", where, "needs a non-empty body")
    title = raw.get("title") or ""
    need(isinstance(title, str), where, "title must be text")
    need(len(title) <= 200, where, "title is longer than 200 characters")
    mood = raw.get("mood")
    need(
        mood is None or (type(mood) is int and 1 <= mood <= 5),
        where,
        "mood must be a whole number from 1 to 5 or null",
    )
    tags = raw.get("tags") or []
    need(isinstance(tags, list), where, "tags must be a list")
    try:
        names = parse_tag_names(tags)
    except TagError as error:
        raise BackupError(f"{where}: {error}") from None
    starred = raw.get("starred", False)
    need(isinstance(starred, bool), where, "starred must be true or false")
    return EntryData(
        day=day,
        body=body,
        title=title.strip(),
        mood=mood,
        tags=tuple(names),
        starred=starred,
        created_at=parse_moment(raw.get("created_at"), where, "created_at"),
        updated_at=parse_moment(raw.get("updated_at"), where, "updated_at"),
    )


def parse_backup(text: str) -> list[EntryData]:
    try:
        document = json.loads(text)
    except json.JSONDecodeError as error:
        raise BackupError(f"Not valid JSON (line {error.lineno}, column {error.colno}).") from None
    if isinstance(document, list):
        raw_entries = document
    else:
        need(isinstance(document, dict), "backup", "must be a JSON object or a list of entries")
        found = document.get("format")
        need(found in (None, FORMAT_NAME), "backup", f"format {found!r} is not a daybook backup")
        version = document.get("version", FORMAT_VERSION)
        need(
            type(version) is int and 1 <= version <= FORMAT_VERSION,
            "backup",
            f"version {version!r} is not supported (this daybook reads version {FORMAT_VERSION})",
        )
        raw_entries = document.get("entries")
        need(isinstance(raw_entries, list), "backup", 'needs an "entries" list')
    need(len(raw_entries) <= MAX_ENTRIES, "backup", f"holds more than {MAX_ENTRIES} entries")
    return [parse_entry(raw, number) for number, raw in enumerate(raw_entries, start=1)]


def restore(
    user, items: list[EntryData], allow_duplicates: bool = False, dry_run: bool = False
) -> RestoreReport:
    report = RestoreReport(dry_run=dry_run)
    seen: set[tuple[str, str, str]] = set()
    if not allow_duplicates:
        for day, title, body in Entry.objects.filter(owner=user).values_list("entry_date", "title", "body"):
            seen.add((day.isoformat(), title.strip(), body.strip()))
    known_tags = set(user.journal_tags.values_list("slug", flat=True))
    with transaction.atomic():
        for item in items:
            if not allow_duplicates and item.fingerprint in seen:
                report.skipped += 1
                continue
            seen.add(item.fingerprint)
            report.created += 1
            new_tags = {name for name in item.tags if tag_slug(name) not in known_tags}
            report.tags_created += len(new_tags)
            known_tags.update(tag_slug(name) for name in new_tags)
            if dry_run:
                continue
            entry = Entry(
                owner=user,
                entry_date=item.day,
                title=item.title,
                body=item.body,
                mood=item.mood,
                starred=item.starred,
            )
            if item.created_at:
                entry.created_at = item.created_at
            entry.save()
            entry.tags.set(resolve_tags(user, item.tags))
            edited = max(item.updated_at or entry.created_at, entry.created_at)
            Entry.objects.filter(pk=entry.pk).update(updated_at=edited)
            report.created_ids.append(entry.pk)
    return report
