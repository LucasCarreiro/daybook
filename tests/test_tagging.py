import pytest

from daybook.journal.models import Tag
from daybook.journal.tagging import (
    MAX_TAGS,
    TagError,
    clean_tag_name,
    parse_tag_names,
    resolve_tags,
    tag_slug,
)


def test_parse_splits_trims_and_skips_blanks():
    assert parse_tag_names(" travel ,  family,, ") == ["travel", "family"]


def test_parse_strips_hash_and_squeezes_spaces():
    assert parse_tag_names("#road   trip, ##books") == ["road trip", "books"]


def test_parse_removes_duplicates_by_slug_keeping_first_spelling():
    assert parse_tag_names("Travel, travel, TRAVEL, Road Trip, road-trip") == ["Travel", "Road Trip"]


def test_parse_accepts_lists():
    assert parse_tag_names(["a", " b ", ""]) == ["a", "b"]


def test_parse_rejects_non_text_items():
    with pytest.raises(TagError, match="must be text"):
        parse_tag_names(["a", 3])


def test_unicode_tags():
    assert parse_tag_names("café, São Paulo") == ["café", "São Paulo"]
    assert tag_slug("São Paulo") == "são-paulo"


def test_allowed_punctuation():
    assert parse_tag_names("rock & roll, c++, mr. smith, o'clock") == [
        "rock & roll",
        "c++",
        "mr. smith",
        "o'clock",
    ]


@pytest.mark.parametrize("bad", ["<b>", "a/b", "-leading", "what?", "+++"])
def test_rejects_odd_characters(bad):
    with pytest.raises(TagError, match="may only use"):
        clean_tag_name(bad)


def test_rejects_long_tags():
    with pytest.raises(TagError, match="longer than 40"):
        clean_tag_name("x" * 41)
    assert clean_tag_name("x" * 40) == "x" * 40


def test_rejects_too_many_tags():
    names = ", ".join(f"t{number}" for number in range(MAX_TAGS + 1))
    with pytest.raises(TagError, match=f"at most {MAX_TAGS}"):
        parse_tag_names(names)
    assert len(parse_tag_names(", ".join(f"t{number}" for number in range(MAX_TAGS)))) == MAX_TAGS


def test_resolve_creates_and_reuses_tags(alice, bob):
    first = resolve_tags(alice, ["Travel", "work"])
    again = resolve_tags(alice, ["travel"])
    theirs = resolve_tags(bob, ["travel"])
    assert again[0].pk == first[0].pk
    assert again[0].name == "Travel"
    assert theirs[0].pk != first[0].pk
    assert Tag.objects.filter(owner=alice).count() == 2
