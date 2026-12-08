from datetime import timedelta

from daybook.journal.forms import EntryForm, SignupForm


def data(**fields):
    base = {"entry_date": "", "title": "", "body": "Hello there", "mood": "", "tags_text": ""}
    base.update(fields)
    return base


def test_valid_entry_is_saved_with_owner_and_tags(alice, today):
    form = EntryForm(
        data(entry_date=today.isoformat(), title="Hi", tags_text="Work, #home, work", mood="4"), owner=alice
    )
    assert form.is_valid(), form.errors
    entry = form.save()
    assert entry.owner == alice
    assert entry.mood == 4
    assert sorted(tag.name for tag in entry.tags.all()) == ["Work", "home"]


def test_date_is_required(alice):
    form = EntryForm(data(), owner=alice)
    assert not form.is_valid()
    assert "entry_date" in form.errors


def test_future_date_is_refused(alice, today):
    form = EntryForm(data(entry_date=(today + timedelta(days=1)).isoformat()), owner=alice)
    assert not form.is_valid()
    assert "future" in form.errors["entry_date"][0]


def test_blank_body_is_refused(alice, today):
    form = EntryForm(data(entry_date=today.isoformat(), body="  \r\n  "), owner=alice)
    assert not form.is_valid()
    assert form.errors["body"] == ["Write something before saving."]


def test_body_keeps_inner_layout_but_drops_outer_blank_lines(alice, today):
    form = EntryForm(
        data(entry_date=today.isoformat(), body="\r\n\r\n  indented\r\n\r\nnext   \r\n\r\n"), owner=alice
    )
    assert form.is_valid()
    assert form.cleaned_data["body"] == "  indented\n\nnext"


def test_bad_tags_are_reported(alice, today):
    form = EntryForm(data(entry_date=today.isoformat(), tags_text="ok, <bad>"), owner=alice)
    assert not form.is_valid()
    assert "may only use" in form.errors["tags_text"][0]


def test_invalid_mood_is_refused(alice, today):
    form = EntryForm(data(entry_date=today.isoformat(), mood="9"), owner=alice)
    assert not form.is_valid()
    assert "mood" in form.errors


def test_mood_choices_have_faces_and_none(alice):
    choices = EntryForm(owner=alice).fields["mood"].choices
    assert choices[0] == ("", "None")
    assert choices[-1] == (5, "😄 Great")


def test_date_input_cannot_pick_future_days(alice, today):
    assert EntryForm(owner=alice).fields["entry_date"].widget.attrs["max"] == today.isoformat()


def test_editing_shows_current_tags_and_replaces_them(alice, make_entry, today):
    entry = make_entry(alice, tags=["one", "two"])
    form = EntryForm(instance=entry, owner=alice)
    assert form.initial["tags_text"] == "one, two"
    form = EntryForm(data(entry_date=today.isoformat(), tags_text="three"), instance=entry, owner=alice)
    assert form.is_valid()
    form.save()
    assert [tag.name for tag in entry.tags.all()] == ["three"]


def test_save_without_commit_does_not_touch_the_database(alice, today):
    form = EntryForm(data(entry_date=today.isoformat()), owner=alice)
    assert form.is_valid()
    entry = form.save(commit=False)
    assert entry.pk is None
    assert entry.owner == alice


def test_labels_have_no_colon(alice):
    assert EntryForm(owner=alice).label_suffix == ""


def test_signup_form_checks_passwords(db):
    form = SignupForm({"username": "carol", "password1": "x", "password2": "y"})
    assert not form.is_valid()
    good = SignupForm(
        {"username": "carol", "password1": "lantern-meadow-91", "password2": "lantern-meadow-91"}
    )
    assert good.is_valid(), good.errors
