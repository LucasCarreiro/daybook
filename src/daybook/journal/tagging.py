from __future__ import annotations

import re
from collections.abc import Iterable

from django.utils.text import slugify

from daybook.journal.text import squeeze

MAX_TAGS = 12
MAX_TAG_LENGTH = 40
TAG_RE = re.compile(r"^\w[\w '’&.+-]*$")


class TagError(ValueError):
    pass


def tag_slug(name: str) -> str:
    return slugify(name, allow_unicode=True)


def clean_tag_name(raw: str) -> str:
    name = squeeze(raw).lstrip("#").strip()
    if not name:
        return ""
    if len(name) > MAX_TAG_LENGTH:
        raise TagError(f"Tag “{name[:20]}…” is longer than {MAX_TAG_LENGTH} characters.")
    if not TAG_RE.match(name) or not tag_slug(name):
        raise TagError(f"Tag “{name}” may only use letters, numbers, spaces and - ' & . +")
    return name


def parse_tag_names(raw: str | Iterable[str]) -> list[str]:
    pieces = raw.split(",") if isinstance(raw, str) else list(raw)
    names: list[str] = []
    seen: set[str] = set()
    for piece in pieces:
        if not isinstance(piece, str):
            raise TagError("Tags must be text.")
        name = clean_tag_name(piece)
        if not name:
            continue
        slug = tag_slug(name)
        if slug in seen:
            continue
        seen.add(slug)
        names.append(name)
    if len(names) > MAX_TAGS:
        raise TagError(f"Use at most {MAX_TAGS} tags per entry (you gave {len(names)}).")
    return names


def resolve_tags(owner, names: Iterable[str]):
    from daybook.journal.models import Tag

    tags = []
    for name in names:
        slug = tag_slug(name)
        tag, _ = Tag.objects.get_or_create(owner=owner, slug=slug, defaults={"name": name})
        tags.append(tag)
    return tags
