import json
from datetime import date, timedelta

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse

from daybook.journal.models import Entry
from daybook.journal.queries import memories
from tests.conftest import PASSWORD


def notices(response):
    return [str(message) for message in response.context["messages"]]


PROTECTED = [
    ("journal:entries", []),
    ("journal:entry_create", []),
    ("journal:calendar", []),
    ("journal:calendar_month", [2026, 12]),
    ("journal:on_this_day", []),
    ("journal:tags", []),
    ("journal:stats", []),
    ("journal:backup", []),
    ("journal:export", ["json"]),
    ("journal:day", [date(2026, 12, 8)]),
    ("password_change", []),
]


@pytest.mark.parametrize(("name", "args"), PROTECTED)
def test_pages_need_sign_in(client, db, name, args):
    url = reverse(name, args=args)
    response = client.get(url)
    assert response.status_code == 302
    assert response["Location"].startswith(reverse("login"))
    assert "next=" in response["Location"]


@pytest.mark.parametrize("suffix", ["", "edit/", "delete/"])
def test_entry_pages_need_sign_in(client, alice, make_entry, suffix):
    entry = make_entry(alice)
    response = client.get(f"/entries/{entry.pk}/{suffix}")
    assert response.status_code == 302


def test_sign_in_and_out(client, alice):
    page = client.get(reverse("login"))
    assert page.status_code == 200
    assert b"Sign in" in page.content
    response = client.post(reverse("login"), {"username": "alice", "password": PASSWORD})
    assert response.status_code == 302
    assert response["Location"] == reverse("journal:entries")
    assert client.get(reverse("journal:entries")).status_code == 200
    out = client.post(reverse("logout"), follow=True)
    assert "You are signed out." in notices(out)
    assert client.get(reverse("journal:entries")).status_code == 302


def test_wrong_password_is_refused(client, alice):
    response = client.post(reverse("login"), {"username": "alice", "password": "nope"})
    assert response.status_code == 200
    assert b"errors" in response.content


def test_sign_in_returns_to_next(client, alice):
    response = client.post(reverse("login"), {"username": "alice", "password": PASSWORD, "next": "/stats/"})
    assert response["Location"] == "/stats/"


def test_sign_in_ignores_foreign_next(client, alice):
    response = client.post(
        reverse("login"), {"username": "alice", "password": PASSWORD, "next": "https://evil.example/"}
    )
    assert response["Location"] == reverse("journal:entries")


def test_signed_in_users_skip_the_login_page(signed_in):
    assert signed_in.get(reverse("login")).status_code == 302


def test_logout_needs_post(signed_in):
    assert signed_in.get(reverse("logout")).status_code == 405


def test_empty_journal_invites_to_write(signed_in):
    response = signed_in.get(reverse("journal:entries"))
    assert b"Your journal is empty" in response.content
    assert b"Nothing written today" not in response.content


def test_list_shows_only_own_entries(signed_in, alice, bob, make_entry):
    make_entry(alice, "mine", title="Alice day")
    make_entry(bob, "theirs", title="Bob day")
    response = signed_in.get(reverse("journal:entries"))
    assert b"Alice day" in response.content
    assert b"Bob day" not in response.content


def test_list_groups_by_month_and_paginates(signed_in, alice, make_entry):
    for days_ago in range(7):
        make_entry(alice, f"entry {days_ago}", days_ago=days_ago * 20, title=f"T{days_ago}")
    first = signed_in.get(reverse("journal:entries"))
    assert first.context["page"].paginator.num_pages == 2
    assert len(first.context["page"].object_list) == 5
    assert b"Older" in first.content
    second = signed_in.get(reverse("journal:entries") + "?page=2")
    assert [entry.title for entry in second.context["page"].object_list] == ["T5", "T6"]
    assert b"month-heading" in second.content


def test_bad_page_numbers_fall_back(signed_in, alice, make_entry):
    make_entry(alice)
    assert signed_in.get("/?page=abc").context["page"].number == 1
    assert signed_in.get("/?page=999").context["page"].number == 1


def test_list_badges(signed_in, alice, make_entry, today):
    make_entry(alice, days_ago=1)
    make_entry(alice, days_ago=2)
    response = signed_in.get(reverse("journal:entries"))
    assert response.context["streak"].days == 2
    assert b"2-day streak" in response.content
    assert b"Nothing written today yet" in response.content


def test_memories_badge(signed_in, alice, make_entry, today):
    try:
        earlier = today.replace(year=today.year - 1)
    except ValueError:
        earlier = today.replace(year=today.year - 1, day=28)
    make_entry(alice, entry_date=earlier)
    response = signed_in.get(reverse("journal:entries"))
    assert response.context["memories"] == 1


def test_search_in_the_list(signed_in, alice, make_entry):
    make_entry(alice, "fresh bread", title="Bakery", tags=["food"])
    make_entry(alice, "long walk", title="Walk")
    response = signed_in.get(reverse("journal:entries"), {"q": "tag:food"})
    assert [entry.title for entry in response.context["page"].object_list] == ["Bakery"]
    assert "1 entry tagged food" in response.content.decode()
    assert b"clear search" in response.content


def test_search_problems_become_notices(signed_in, alice, make_entry):
    make_entry(alice)
    response = signed_in.get(reverse("journal:entries"), {"q": "mood:11"})
    assert any("mood:11" in text for text in notices(response))


def test_search_without_results(signed_in, alice, make_entry):
    make_entry(alice)
    response = signed_in.get(reverse("journal:entries"), {"q": "zebra"})
    assert b"No entries match this search" in response.content


def test_pagination_keeps_the_search(signed_in, alice, make_entry):
    for number in range(6):
        make_entry(alice, f"walk {number}", days_ago=number)
    response = signed_in.get(reverse("journal:entries"), {"q": "walk"})
    assert "?q=walk&amp;page=2" in response.content.decode()


def test_detail_page(signed_in, alice, make_entry):
    older = make_entry(alice, "before", title="Before", days_ago=2)
    entry = make_entry(alice, "**Big** day\n\n- one", title="Middle", mood=4, tags=["fun"], days_ago=1)
    newer = make_entry(alice, "after", title="After")
    response = signed_in.get(entry.get_absolute_url())
    html = response.content.decode()
    assert response.context["older"] == older
    assert response.context["newer"] == newer
    assert "<strong>Big</strong>" in html
    assert "<li>one</li>" in html
    assert "#fun" in html
    assert "🙂 Good" in html
    assert f"<title>{entry.entry_date.strftime('%a')}" in html


def test_detail_escapes_user_text(signed_in, alice, make_entry):
    entry = make_entry(alice, "<img src=x onerror=alert(1)>", title="<b>t</b>")
    html = signed_in.get(entry.get_absolute_url()).content.decode()
    assert "<img src=x" not in html
    assert "<b>t</b>" not in html


@pytest.mark.parametrize("suffix", ["", "edit/", "delete/"])
def test_other_peoples_entries_are_not_found(signed_in, bob, make_entry, suffix):
    entry = make_entry(bob)
    response = signed_in.get(f"/entries/{entry.pk}/{suffix}")
    assert response.status_code == 404
    assert b"Nothing here" in response.content


def test_other_peoples_entries_cannot_be_changed(signed_in, bob, make_entry, today):
    entry = make_entry(bob, "keep", title="Bob's")
    assert signed_in.post(f"/entries/{entry.pk}/delete/").status_code == 404
    assert signed_in.post(f"/entries/{entry.pk}/star/").status_code == 404
    edit = signed_in.post(f"/entries/{entry.pk}/edit/", {"entry_date": today.isoformat(), "body": "hacked"})
    assert edit.status_code == 404
    entry.refresh_from_db()
    assert entry.body == "keep"
    assert not entry.starred


def test_create_entry(signed_in, alice, today):
    form = signed_in.get(reverse("journal:entry_create"))
    assert form.status_code == 200
    response = signed_in.post(
        reverse("journal:entry_create"),
        {
            "entry_date": today.isoformat(),
            "title": "First",
            "body": "Hello",
            "mood": "5",
            "tags_text": "a, b",
        },
        follow=True,
    )
    entry = Entry.objects.get()
    assert entry.owner == alice
    assert response.redirect_chain[-1][0] == entry.get_absolute_url()
    assert notices(response) == ["Saved “First”."]


def test_create_entry_prefills_a_date(signed_in, today):
    day = today - timedelta(days=3)
    response = signed_in.get(reverse("journal:entry_create"), {"date": day.isoformat()})
    assert response.context["form"].initial["entry_date"] == day


@pytest.mark.parametrize("raw", ["2026-13-01", "soon", "9999-01-01"])
def test_create_entry_ignores_bad_prefill_dates(signed_in, raw):
    response = signed_in.get(reverse("journal:entry_create"), {"date": raw})
    assert "entry_date" not in response.context["form"].initial


def test_create_entry_shows_errors(signed_in, today):
    response = signed_in.post(reverse("journal:entry_create"), {"entry_date": today.isoformat(), "body": " "})
    assert response.status_code == 200
    assert b"Write something before saving." in response.content
    assert Entry.objects.count() == 0


def test_untitled_entries_are_named_by_their_text(signed_in, today):
    response = signed_in.post(
        reverse("journal:entry_create"),
        {"entry_date": today.isoformat(), "body": "Just a thought"},
        follow=True,
    )
    assert notices(response) == ["Saved “Just a thought”."]


def test_edit_entry(signed_in, alice, make_entry, today):
    entry = make_entry(alice, "old", title="Old", tags=["x"])
    form = signed_in.get(f"/entries/{entry.pk}/edit/")
    assert b'value="x"' in form.content
    response = signed_in.post(
        f"/entries/{entry.pk}/edit/",
        {"entry_date": today.isoformat(), "title": "New", "body": "new", "tags_text": "y"},
        follow=True,
    )
    entry.refresh_from_db()
    assert (entry.title, entry.body) == ("New", "new")
    assert [tag.name for tag in entry.tags.all()] == ["y"]
    assert notices(response) == ["Updated “New”."]


def test_delete_entry(signed_in, alice, make_entry):
    entry = make_entry(alice, title="Gone soon")
    confirm = signed_in.get(f"/entries/{entry.pk}/delete/")
    assert b"Delete \xe2\x80\x9cGone soon\xe2\x80\x9d?" in confirm.content
    assert Entry.objects.count() == 1
    response = signed_in.post(f"/entries/{entry.pk}/delete/", follow=True)
    assert Entry.objects.count() == 0
    assert notices(response) == ["Deleted “Gone soon”."]
    assert response.redirect_chain[-1][0] == reverse("journal:entries")


def test_star_toggles(signed_in, alice, make_entry):
    entry = make_entry(alice, title="Shiny")
    first = signed_in.post(f"/entries/{entry.pk}/star/", follow=True)
    entry.refresh_from_db()
    assert entry.starred
    assert notices(first) == ["Starred “Shiny”."]
    second = signed_in.post(f"/entries/{entry.pk}/star/", follow=True)
    entry.refresh_from_db()
    assert not entry.starred
    assert notices(second) == ["Removed the star from “Shiny”."]


def test_star_needs_post(signed_in, alice, make_entry):
    entry = make_entry(alice)
    assert signed_in.get(f"/entries/{entry.pk}/star/").status_code == 405


def test_star_returns_to_safe_next(signed_in, alice, make_entry):
    entry = make_entry(alice)
    local = signed_in.post(f"/entries/{entry.pk}/star/", {"next": "/?q=is:starred"})
    assert local["Location"] == "/?q=is:starred"
    foreign = signed_in.post(f"/entries/{entry.pk}/star/", {"next": "https://evil.example/"})
    assert foreign["Location"] == entry.get_absolute_url()


def test_day_view(signed_in, alice, make_entry, today):
    make_entry(alice, "morning", title="Morning", days_ago=1)
    make_entry(alice, "evening", title="Evening", days_ago=1)
    day = today - timedelta(days=1)
    response = signed_in.get(reverse("journal:day", args=[day]))
    assert [entry.title for entry in response.context["entries"]] == ["Morning", "Evening"]
    assert response.context["next_day"] == today
    assert response.context["previous_day"] == day - timedelta(days=1)
    assert b"Yesterday" in response.content
    assert f"?date={day.isoformat()}".encode() in response.content


def test_day_view_today_and_future(signed_in, today):
    now = signed_in.get(reverse("journal:day", args=[today]))
    assert now.context["next_day"] is None
    assert b"Nothing written on this day." in now.content
    later = signed_in.get(reverse("journal:day", args=[today + timedelta(days=3)]))
    assert later.status_code == 200
    assert "hasn't happened yet" in later.content.decode()
    assert b"Write for this day" not in later.content


@pytest.mark.parametrize("path", ["/day/2026-02-30/", "/day/0000-01-01/", "/day/2026-1-1/", "/day/today/"])
def test_day_view_bad_dates(signed_in, path):
    assert signed_in.get(path).status_code == 404


def test_calendar_redirects_to_this_month(signed_in, today):
    response = signed_in.get(reverse("journal:calendar"))
    assert response["Location"] == reverse("journal:calendar_month", args=[today.year, today.month])


def test_calendar_month(signed_in, alice, make_entry):
    make_entry(alice, entry_date=date(2025, 3, 4), mood=5)
    make_entry(alice, entry_date=date(2025, 3, 4), mood=4)
    make_entry(alice, entry_date=date(2025, 3, 20))
    make_entry(alice, entry_date=date(2025, 4, 1), mood=1)
    make_entry(alice, entry_date=date(2025, 5, 1))
    response = signed_in.get(reverse("journal:calendar_month", args=[2025, 3]))
    html = response.content.decode()
    assert response.context["entry_count"] == 3
    assert response.context["days_written"] == 2
    assert response.context["previous"] == (2025, 2)
    assert response.context["next"] == (2025, 4)
    assert "written mood-5" in html
    assert "/day/2025-03-04/" in html
    assert "outside written mood-1" in html
    assert "/day/2025-05-01/" not in html
    assert "March 2025" in html


def test_calendar_cells_for_empty_days_link_to_writing(signed_in):
    html = signed_in.get(reverse("journal:calendar_month", args=[2025, 3])).content.decode()
    assert "?date=2025-03-15" in html


@override_settings(DAYBOOK_FIRST_WEEKDAY=6)
def test_calendar_can_start_on_sunday(signed_in):
    response = signed_in.get(reverse("journal:calendar_month", args=[2025, 3]))
    assert response.context["headers"][0] == "Sun"


@pytest.mark.parametrize(("year", "month"), [(2026, 0), (2026, 13), (1, 5), (9999, 1)])
def test_calendar_bad_months(signed_in, year, month):
    assert signed_in.get(f"/calendar/{year}/{month}/").status_code == 404


def test_memories_query(alice, make_entry):
    make_entry(alice, title="last year", entry_date=date(2025, 12, 8))
    make_entry(alice, title="two years", entry_date=date(2024, 12, 8))
    make_entry(alice, title="today", entry_date=date(2026, 12, 8))
    make_entry(alice, title="other day", entry_date=date(2025, 12, 9))
    found = memories(Entry.objects.all(), date(2026, 12, 8))
    assert sorted(entry.title for entry in found) == ["last year", "two years"]


def test_memories_include_leap_day_on_the_28th(alice, make_entry):
    make_entry(alice, title="leap", entry_date=date(2024, 2, 29))
    make_entry(alice, title="28th", entry_date=date(2024, 2, 28))
    assert sorted(e.title for e in memories(Entry.objects.all(), date(2025, 2, 28))) == ["28th", "leap"]
    assert [e.title for e in memories(Entry.objects.all(), date(2028, 2, 28))] == ["28th"]


def test_on_this_day_page(signed_in, alice, make_entry, today):
    try:
        last_year = today.replace(year=today.year - 1)
        long_ago = today.replace(year=today.year - 3)
    except ValueError:
        pytest.skip("leap day")
    make_entry(alice, title="Memory one", entry_date=last_year)
    make_entry(alice, title="Memory three", entry_date=long_ago)
    response = signed_in.get(reverse("journal:on_this_day"))
    html = response.content.decode()
    assert response.context["count"] == 2
    assert [years for years, _ in response.context["groups"]] == [1, 3]
    assert "A year ago" in html
    assert "3 years ago" in html


def test_on_this_day_when_empty(signed_in):
    assert b"No memories from" in signed_in.get(reverse("journal:on_this_day")).content


def test_tags_page(signed_in, alice, bob, make_entry):
    for _ in range(3):
        make_entry(alice, tags=["often"])
    make_entry(alice, tags=["rare"])
    make_entry(bob, tags=["secret"])
    entry = make_entry(alice, tags=["unused"])
    entry.tags.clear()
    response = signed_in.get(reverse("journal:tags"))
    tags = {tag.name: (tag.uses, tag.size) for tag in response.context["tags"]}
    assert tags == {"often": (3, 5), "rare": (1, 1)}
    assert b"secret" not in response.content


def test_tags_page_when_empty(signed_in):
    assert b"No tags yet." in signed_in.get(reverse("journal:tags")).content


def test_stats_page(signed_in, alice, make_entry):
    make_entry(alice, "one two three", mood=5, tags=["x"])
    make_entry(alice, "four five", mood=3, days_ago=1)
    response = signed_in.get(reverse("journal:stats"))
    summary = response.context["summary"]
    assert summary.entries == 2
    assert summary.words == 5
    assert summary.current.days == 2
    assert response.context["busiest"][1] >= 1
    assert b"words written" in response.content


def test_stats_page_when_empty(signed_in):
    assert b"Numbers appear once" in signed_in.get(reverse("journal:stats")).content


def test_backup_page(signed_in, alice, make_entry):
    make_entry(alice)
    response = signed_in.get(reverse("journal:backup"))
    assert response.context["entry_count"] == 1
    assert b"Download JSON" in response.content


def test_export_json_download(signed_in, alice, bob, make_entry, today):
    make_entry(alice, "mine", title="Mine")
    make_entry(bob, "theirs", title="Theirs")
    response = signed_in.get(reverse("journal:export", args=["json"]))
    assert response["Content-Type"].startswith("application/json")
    assert response["Content-Disposition"] == f'attachment; filename="daybook-alice-{today.isoformat()}.json"'
    document = json.loads(response.content)
    assert [entry["title"] for entry in document["entries"]] == ["Mine"]


def test_export_markdown_download(signed_in, alice, make_entry):
    make_entry(alice, "mine", title="Mine")
    response = signed_in.get(reverse("journal:export", args=["md"]))
    assert response["Content-Type"].startswith("text/markdown")
    assert b"# Journal of alice" in response.content


def test_export_filename_is_safe(client, db, today):
    user = get_user_model().objects.create_user(username="ana.m+x@home", password=PASSWORD)
    client.force_login(user)
    response = client.get(reverse("journal:export", args=["json"]))
    assert f'filename="daybook-ana-m-x-home-{today.isoformat()}.json"' in response["Content-Disposition"]


def test_export_unknown_format(signed_in):
    assert signed_in.get("/backup/export.pdf").status_code == 404


def upload(document, name="backup.json"):
    raw = document if isinstance(document, bytes) else json.dumps(document).encode()
    return SimpleUploadedFile(name, raw, content_type="application/json")


def test_import_backup(signed_in, alice):
    document = {
        "format": "daybook",
        "version": 1,
        "entries": [{"date": "2026-01-02", "body": "Restored text"}],
    }
    response = signed_in.post(reverse("journal:backup"), {"backup": upload(document)}, follow=True)
    assert notices(response) == ["Restored 1 entry."]
    assert Entry.objects.owned_by(alice).get().body == "Restored text"
    again = signed_in.post(reverse("journal:backup"), {"backup": upload(document)}, follow=True)
    assert notices(again) == ["Restored 0 entries, skipped 1 already in the journal."]
    forced = signed_in.post(
        reverse("journal:backup"), {"backup": upload(document), "allow_duplicates": "on"}, follow=True
    )
    assert notices(forced) == ["Restored 1 entry."]


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        (b"{nope", "Not valid JSON"),
        (b"\xff\xfe\x00", "not UTF-8"),
        (b'{"entries": [{"date": "x", "body": "y"}]}', "entry 1"),
    ],
)
def test_import_errors_are_shown(signed_in, raw, message):
    response = signed_in.post(reverse("journal:backup"), {"backup": upload(raw)})
    assert response.status_code == 200
    assert message in response.content.decode()
    assert Entry.objects.count() == 0


def test_import_needs_a_file(signed_in):
    response = signed_in.post(reverse("journal:backup"), {})
    assert b"This field is required." in response.content


def test_empty_post_shows_form_errors(signed_in):
    response = signed_in.post(reverse("journal:entry_create"), {})
    assert response.status_code == 200
    assert response.context["form"].errors


@override_settings(DAYBOOK_IMPORT_LIMIT=10)
def test_import_size_limit(signed_in):
    response = signed_in.post(reverse("journal:backup"), {"backup": upload({"entries": []})})
    assert b"larger than" in response.content


def test_signup_is_off_by_default(client, db):
    assert client.get(reverse("signup")).status_code == 404
    assert b"Create an account" not in client.get(reverse("login")).content


@override_settings(DAYBOOK_ALLOW_SIGNUP=True)
def test_signup_when_enabled(client, db):
    assert b"Create an account" in client.get(reverse("login")).content
    response = client.post(
        reverse("signup"),
        {"username": "carol", "password1": "lantern-meadow-91", "password2": "lantern-meadow-91"},
        follow=True,
    )
    assert notices(response) == ["Welcome, carol! This is your journal."]
    assert response.context["user"].username == "carol"


@override_settings(DAYBOOK_ALLOW_SIGNUP=True)
def test_signup_errors_and_signed_in_redirect(client, alice):
    response = client.post(reverse("signup"), {"username": "alice", "password1": "a", "password2": "b"})
    assert response.status_code == 200
    assert b"errorlist" in response.content
    client.force_login(alice)
    assert client.get(reverse("signup")).status_code == 302


def test_password_change(signed_in, alice):
    page = signed_in.get(reverse("password_change"))
    assert page.status_code == 200
    response = signed_in.post(
        reverse("password_change"),
        {"old_password": PASSWORD, "new_password1": "copper-violet-58", "new_password2": "copper-violet-58"},
        follow=True,
    )
    assert notices(response) == ["Your password was changed."]
    alice.refresh_from_db()
    assert alice.check_password("copper-violet-58")


def test_admin_link_only_for_staff(signed_in, alice):
    assert b"/admin/" not in signed_in.get(reverse("journal:entries")).content
    alice.is_staff = True
    alice.save()
    assert b"/admin/" in signed_in.get(reverse("journal:entries")).content


def test_admin_lists_entries(client, db, make_entry):
    admin = get_user_model().objects.create_superuser(username="root", password=PASSWORD)
    make_entry(admin, "admin view", title="Visible", tags=["t"])
    client.force_login(admin)
    assert b"Visible" in client.get("/admin/journal/entry/").content
    assert client.get("/admin/journal/tag/").status_code == 200


def test_unknown_page_uses_the_journal_layout(signed_in):
    response = signed_in.get("/no/such/page/")
    assert response.status_code == 404
    assert b"Nothing here" in response.content


def test_static_files_are_found(client):
    from django.contrib.staticfiles import finders

    assert finders.find("journal/daybook.css")
    assert finders.find("journal/icon.svg")


def test_security_headers(signed_in):
    response = signed_in.get(reverse("journal:entries"))
    assert response["X-Frame-Options"] == "DENY"
    assert response["X-Content-Type-Options"] == "nosniff"
