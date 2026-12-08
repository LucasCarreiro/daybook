import io
import json
import os
import subprocess
import sys
from datetime import date

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError

from daybook import __version__, cli
from daybook.journal.management.commands import serve as serve_command
from daybook.journal.models import Entry, Tag


def run(*args, stdin=None):
    out, err = io.StringIO(), io.StringIO()
    if stdin is not None:
        original = sys.stdin
        sys.stdin = io.StringIO(stdin)
    try:
        call_command(*args, stdout=out, stderr=err)
    finally:
        if stdin is not None:
            sys.stdin = original
    return out.getvalue(), err.getvalue()


def test_adduser_from_stdin(db):
    out, _ = run("adduser", "dana", "--password-stdin", stdin="velvet-orchard-33\n")
    user = get_user_model().objects.get(username="dana")
    assert user.check_password("velvet-orchard-33")
    assert not user.is_staff
    assert "Created the account 'dana'." in out


def test_adduser_admin(db):
    out, _ = run("adduser", "root", "--admin", "--password-stdin", stdin="velvet-orchard-33\n")
    assert get_user_model().objects.get(username="root").is_superuser
    assert "admin account" in out


def test_adduser_prompts_twice(db, monkeypatch):
    answers = iter(["velvet-orchard-33", "velvet-orchard-33"])
    monkeypatch.setattr("getpass.getpass", lambda prompt: next(answers))
    run("adduser", "erin")
    assert get_user_model().objects.filter(username="erin").exists()


def test_adduser_mismatched_prompts(db, monkeypatch):
    answers = iter(["velvet-orchard-33", "velvet-orchard-34"])
    monkeypatch.setattr("getpass.getpass", lambda prompt: next(answers))
    with pytest.raises(CommandError, match="do not match"):
        run("adduser", "erin")


@pytest.mark.parametrize(
    ("password", "message"),
    [
        ("", "cannot be empty"),
        ("abc", "too short"),
        ("password123", "too common"),
        ("12345678901", "entirely numeric"),
    ],
)
def test_adduser_refuses_weak_passwords(db, password, message):
    with pytest.raises(CommandError, match=message):
        run("adduser", "frank", "--password-stdin", stdin=password + "\n")
    assert not get_user_model().objects.filter(username="frank").exists()


def test_adduser_refuses_existing_and_bad_names(alice):
    with pytest.raises(CommandError, match="already exists"):
        run("adduser", "alice", "--password-stdin", stdin="velvet-orchard-33\n")
    with pytest.raises(CommandError, match="cannot be empty"):
        run("adduser", "  ", "--password-stdin", stdin="velvet-orchard-33\n")
    with pytest.raises(CommandError, match="valid username"):
        run("adduser", "bad name!", "--password-stdin", stdin="velvet-orchard-33\n")


def test_commands_pick_the_only_account(alice, make_entry):
    make_entry(alice, "solo")
    out, _ = run("export")
    assert json.loads(out)["user"] == "alice"


def test_commands_need_an_account(db):
    with pytest.raises(CommandError, match="no accounts yet"):
        run("export")


def test_commands_need_user_when_several(alice, bob):
    with pytest.raises(CommandError, match="choose one with --user"):
        run("stats")
    with pytest.raises(CommandError, match="no account called 'zoe'"):
        run("stats", "--user", "zoe")


def test_export_json_to_stdout(alice, bob, make_entry):
    make_entry(alice, "mine", title="A")
    make_entry(bob, "theirs", title="B")
    out, _ = run("export", "--user", "alice")
    assert [entry["title"] for entry in json.loads(out)["entries"]] == ["A"]


def test_export_markdown_to_file_with_query(alice, make_entry, tmp_path):
    make_entry(alice, "trip", title="Trip", tags=["travel"])
    make_entry(alice, "home", title="Home")
    target = tmp_path / "out" / "journal.md"
    _, err = run(
        "export", "--user", "alice", "--format", "markdown", "--query", "tag:travel", "-o", str(target)
    )
    text = target.read_text(encoding="utf-8")
    assert "Trip" in text
    assert "Home" not in text
    assert "Wrote 1 entry to" in err


def test_export_rejects_bad_queries(alice):
    with pytest.raises(CommandError, match="mood:9"):
        run("export", "--query", "mood:9")


def test_restore_from_file(alice, tmp_path):
    path = tmp_path / "backup.json"
    path.write_text(json.dumps([{"date": "2026-01-01", "body": "a", "tags": ["x", "y"]}]), encoding="utf-8")
    out, _ = run("restore", str(path))
    assert "Restored 1 entry." in out
    assert "Added 2 new tags." in out
    assert Entry.objects.count() == 1


def test_restore_dry_run(alice, tmp_path):
    path = tmp_path / "backup.json"
    path.write_text(json.dumps([{"date": "2026-01-01", "body": "a", "tags": ["x"]}]), encoding="utf-8")
    out, _ = run("restore", str(path), "--dry-run")
    assert "Would restore 1 entry." in out
    assert "Would add 1 new tag." in out
    assert Entry.objects.count() == 0


def test_restore_from_stdin_with_duplicates(alice, make_entry):
    make_entry(alice, "a", entry_date=date(2026, 1, 1))
    document = json.dumps([{"date": "2026-01-01", "body": "a"}])
    out, _ = run("restore", "-", stdin=document)
    assert "skipped 1" in out
    out, _ = run("restore", "-", "--allow-duplicates", stdin=document)
    assert "Restored 1 entry." in out


def test_restore_errors(alice, tmp_path):
    with pytest.raises(CommandError, match="is not a file"):
        run("restore", str(tmp_path / "missing.json"))
    broken = tmp_path / "broken.json"
    broken.write_text("{", encoding="utf-8")
    with pytest.raises(CommandError, match="Not valid JSON"):
        run("restore", str(broken))
    binary = tmp_path / "binary.json"
    binary.write_bytes(b"\xff\xfe\xfa")
    with pytest.raises(CommandError, match="not UTF-8"):
        run("restore", str(binary))


def test_stats_text(alice, make_entry):
    make_entry(alice, "one two three", mood=4, tags=["x"])
    make_entry(alice, "four", days_ago=1, mood=2)
    out, _ = run("stats")
    assert "Journal of alice" in out
    assert "entries        2" in out
    assert "words          4" in out
    assert "streak now     2 days" in out
    assert "average mood   3.0 from 2 rated entries" in out
    assert "top tags       x (1)" in out
    assert "By weekday" in out
    assert "By mood" in out


def test_stats_json(alice, make_entry):
    make_entry(alice, "one two", mood=5)
    data = json.loads(run("stats", "--json")[0])
    assert data["entries"] == 1
    assert data["words"] == 2
    assert data["moods"]["great"] == 1
    assert data["current_streak"]["days"] == 1


def test_stats_empty(alice):
    assert "has not written anything yet" in run("stats")[0]
    assert json.loads(run("stats", "--json")[0])["current_streak"] is None


def test_demo_creates_a_full_journal(db):
    out, _ = run("demo", "--days", "30", "--password", "velvet-orchard-33")
    user = get_user_model().objects.get(username="demo")
    assert user.check_password("velvet-orchard-33")
    count = Entry.objects.owned_by(user).count()
    assert f"Added {count} sample entries" in out
    assert count >= 20
    assert Tag.objects.filter(owner=user).exists()
    assert Entry.objects.owned_by(user).filter(entry_date__lt=date.today().replace(day=1, month=1)).exists()
    assert not any(entry.was_edited for entry in Entry.objects.owned_by(user))


def test_demo_is_reproducible(db):
    run("demo", "--user", "one", "--seed", "3")
    run("demo", "--user", "two", "--seed", "3")
    first = list(
        Entry.objects.filter(owner__username="one").values_list("entry_date", "title", "mood", "starred")
    )
    second = list(
        Entry.objects.filter(owner__username="two").values_list("entry_date", "title", "mood", "starred")
    )
    assert first == second


def test_demo_prints_a_generated_password(db):
    out, _ = run("demo")
    assert "with the password:" in out


def test_demo_refuses_to_mix_with_real_entries(alice, make_entry):
    make_entry(alice)
    with pytest.raises(CommandError, match="already has entries"):
        run("demo", "--user", "alice")


def test_demo_fills_an_existing_empty_account(alice):
    out, _ = run("demo", "--user", "alice", "--days", "5")
    assert "password" not in out
    assert Entry.objects.owned_by(alice).exists()


def test_demo_checks_days(db):
    with pytest.raises(CommandError, match="--days"):
        run("demo", "--days", "0")


@pytest.fixture
def fake_waitress(monkeypatch):
    calls = []
    monkeypatch.setattr("waitress.serve", lambda app, **kwargs: calls.append((app, kwargs)))
    return calls


def test_serve_prepares_and_starts(db, fake_waitress, monkeypatch):
    setup = []
    monkeypatch.setattr(serve_command, "call_command", lambda name, **kwargs: setup.append(name))
    out, _ = run("serve", "--host", "0.0.0.0", "--port", "9000", "--threads", "2")
    assert setup == ["migrate", "collectstatic"]
    [(app, options)] = fake_waitress
    assert callable(app)
    assert options["host"] == "0.0.0.0"
    assert options["port"] == 9000
    assert options["threads"] == 2
    assert "daybook is running at http://0.0.0.0:9000/" in out
    assert "No accounts yet" in out


def test_serve_skip_setup_and_ipv6(alice, fake_waitress, monkeypatch):
    setup = []
    monkeypatch.setattr(serve_command, "call_command", lambda name, **kwargs: setup.append(name))
    out, _ = run("serve", "--skip-setup", "--host", "::1")
    assert setup == []
    assert "http://[::1]:8000/" in out
    assert "No accounts yet" not in out


@pytest.mark.parametrize(("flag", "value"), [("--port", "0"), ("--port", "70000"), ("--threads", "0")])
def test_serve_checks_options(db, fake_waitress, flag, value):
    with pytest.raises(CommandError):
        run("serve", flag, value)
    assert fake_waitress == []


def test_cli_version(capsys):
    assert cli.main(["--version"]) == 0
    assert capsys.readouterr().out.startswith(f"daybook {__version__} (Django ")


def test_cli_runs_management_commands(alice, make_entry, capsys):
    make_entry(alice, "from the cli", title="CLI")
    assert cli.main(["export", "--user", "alice"]) == 0
    assert "from the cli" in capsys.readouterr().out


def run_process(*args, **env):
    environment = {key: value for key, value in os.environ.items() if not key.startswith("DAYBOOK_")}
    environment.pop("DJANGO_SETTINGS_MODULE", None)
    environment.update(env)
    return subprocess.run(
        [sys.executable, "-m", "daybook", *args], capture_output=True, text=True, env=environment, timeout=120
    )


def test_cli_reports_configuration_errors(tmp_path):
    result = run_process("check", DAYBOOK_DATA_DIR=str(tmp_path), DAYBOOK_TIME_ZONE="Mars/Olympus")
    assert result.returncode == 2
    assert "configuration error: DAYBOOK_TIME_ZONE 'Mars/Olympus'" in result.stderr


def test_cli_first_run_creates_data_folder_and_database(tmp_path):
    folder = tmp_path / "journal"
    result = run_process("migrate", "-v", "0", DAYBOOK_DATA_DIR=str(folder))
    assert result.returncode == 0, result.stderr
    assert (folder / "daybook.sqlite3").is_file()
    assert (folder / "secret.key").is_file()
    check = run_process("check", DAYBOOK_DATA_DIR=str(folder))
    assert "no issues" in check.stdout


def test_migrations_match_the_models(db):
    out, _ = run("makemigrations", "journal", "--check", "--dry-run")
    assert "No changes detected" in out
