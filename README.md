# daybook

[![tests](https://github.com/LucasCarreiro/daybook/actions/workflows/tests.yml/badge.svg)](https://github.com/LucasCarreiro/daybook/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![Django](https://img.shields.io/badge/django-5.2%2B-0c4b33)
![License](https://img.shields.io/badge/license-MIT-green)

A private, self-hosted journal for the web, built with Django and SQLite. Write dated entries with a mood, tags and a star, find them again with a small search language, see your month at a glance on a calendar coloured by mood, look back at what you wrote on this day in earlier years, and keep an eye on your writing streak. Every account has its own journal, and everything can be downloaded as JSON or Markdown and brought back in.

![The entry list with weekday colours, streak and memories](docs/journal.png)

## Features

- **Entries** with a date (backfill any past day; the future is refused), an optional title, the text, a mood from 😣 to 😄, up to 12 tags and a star
- **Light formatting** without HTML: `**bold**`, `*italic*`, `~~struck~~`, `` `code` ``, bullet and numbered lists, `- [ ]` checklists, `>` quotes, `---` dividers and automatic links; everything else is escaped, so nothing you type can inject markup
- **Untitled entries are fine**: they are named after their first words wherever a title would appear
- **Search language** in one box: words, `"exact phrases"`, `-excluded`, `title:`, `tag:`, `-tag:`, `mood:>=4`, `mood:good`, `mood:2-4`, `is:starred`, `on:`, `from:`, `to:`, `year:`, `month:`, `today` and `yesterday`; mistakes are pointed out instead of silently ignored
- **Calendar** for every month, coloured by the average mood of each day, with dots for the number of entries; empty past days link straight to a new entry for that date
- **Day pages** that show everything written on one date, with links to the day before and after
- **On this day**: entries written on the same date in earlier years, grouped by how long ago (in years without a 29 February, entries from that day appear on the 28th)
- **Stats**: totals, words per entry, current and longest streak, share of days covered, average mood, entries per weekday, mood spread, most used tags, busiest month
- **Tags page** with a tag cloud sized by use; every tag links to its search
- **Weekday colours**: each day of the week has its own colour on cards, entry pages and the calendar, so weekends stand out
- **Backups**: download your journal as JSON (complete, restorable) or Markdown (for reading or printing) and import JSON files from the browser; entries that are already in the journal are skipped
- **Accounts**: each person sees only their own entries (other people's entries answer 404, so their existence is not revealed); optional open sign-up; password change page; Django admin for staff
- **Command line**: `serve` (production server with Waitress), `adduser`, `export`, `restore`, `stats` and `demo`
- **Safe defaults**: a random secret key is created on first start and kept in a private file, debug mode is off, cookies can be marked secure, pages cannot be framed, and sign-out only works with a POST request
- Light and dark themes that follow the system setting, and a layout that works on phones

## Installation

Requires Python 3.10 or newer.

```bash
git clone https://github.com/LucasCarreiro/daybook.git
cd daybook
python -m venv .venv
source .venv/bin/activate
pip install .
```

## Quick start

Start the server. It creates the database, prepares the static files and listens on http://127.0.0.1:8000/:

```text
$ daybook serve
daybook is running at http://127.0.0.1:8000/
Data folder: /home/ana/.local/share/daybook
No accounts yet. In another terminal run: daybook adduser <name>
Press Ctrl+C to stop.
```

Create your account (add `--admin` to also open the admin site):

```text
$ daybook adduser ana
Password:
Password (again):
Created the account 'ana'.
```

Open the address in a browser, sign in and write your first entry.

Want to look around first? `daybook demo` creates an account called `demo` filled with sample entries from the last six weeks and a couple of memories from earlier years:

```text
$ daybook demo --password walnut-harbor-47
Added 41 sample entries to 'demo'.
Sign in as 'demo' with the password: walnut-harbor-47
```

## Using the journal

| Page | Address | What it shows |
| --- | --- | --- |
| Entries | `/` | Newest first, grouped by month, with the search box, your streak and a reminder when nothing was written today |
| Entry | `/entries/<id>/` | The formatted text, mood, tags, word count and reading time, with links to the older and newer entry |
| Day | `/day/2026-12-08/` | Everything from that date |
| Calendar | `/calendar/2026/12/` | The month, coloured by mood |
| On this day | `/on-this-day/` | The same date in earlier years |
| Tags | `/tags/` | Every tag you use, sized by how often |
| Stats | `/stats/` | Numbers about your writing |
| Backup | `/backup/` | JSON and Markdown downloads, JSON import |

![December on the calendar, coloured by mood](docs/calendar.png)

### Search

Everything you type in the search box is combined, so every part must match.

| You type | You get |
| --- | --- |
| `bread oven` | Entries containing both words, in the title or the text |
| `"sunday market"` | The exact phrase |
| `rain -umbrella` | Entries with *rain* but without *umbrella* |
| `title:recipe` | Words that must be in the title |
| `tag:travel tag:"road trip"` | Entries with both tags |
| `-tag:work` | Entries without that tag |
| `mood:5`, `mood:great` | A single mood (1 awful, 2 low, 3 okay, 4 good, 5 great) |
| `mood:>=4`, `mood:<3`, `mood:2-4` | A range of moods |
| `is:starred`, `-is:starred` | Starred or unstarred entries |
| `on:2026-12-08`, `on:yesterday` | One day |
| `from:2026-01-01 to:2026-03-31` | A range of days, both ends included |
| `year:2025`, `month:2026-02` | A whole year or month |

The result line spells out what was searched, for example `6 entries tagged cooking, mood Good or better`. Filters that cannot be understood, such as `mood:9`, are shown as a notice and left out.

### Formatting

| You write | You get |
| --- | --- |
| `**bold**`, `*italic*` or `_italic_`, `~~struck~~` | **bold**, *italic*, ~~struck~~ |
| `` `code` `` | `code`, with everything inside left as typed |
| `- item` or `* item` | A bullet list |
| `1. step` | A numbered list (it may start at any number) |
| `- [ ] to do`, `- [x] done` | A checklist |
| `> words` | A quote |
| `---` | A divider |
| `https://example.com/page` | A link (trailing punctuation stays outside) |

A blank line starts a new paragraph and a single line break is kept as it is.

![An entry in the dark theme](docs/entry-dark.png)

## Command line

`daybook` runs every Django management command (`migrate`, `createsuperuser`, `runserver`, `collectstatic`, ...) plus its own:

| Command | What it does |
| --- | --- |
| `daybook serve [--host H] [--port P] [--threads N] [--skip-setup]` | Migrate, collect static files and serve with Waitress |
| `daybook adduser NAME [--admin] [--password-stdin]` | Create an account; passwords go through Django's password checks |
| `daybook export [--user U] [--format json\|markdown] [--query Q] [-o FILE]` | Write a journal, or the part that matches a search, to a file or the terminal |
| `daybook restore FILE [--user U] [--dry-run] [--allow-duplicates]` | Add the entries of a JSON backup (`-` reads standard input) |
| `daybook stats [--user U] [--json]` | Print the writing statistics |
| `daybook demo [--user U] [--password P] [--days N] [--seed S]` | Create an account with sample entries |
| `daybook --version` | Show the daybook and Django versions |

`--user` can be left out when there is only one account.

```text
$ daybook stats --user demo
Journal of demo
  entries        41
  words          886 (about 22 per entry)
  days written   38 of 731 since 2024-12-08 (5.2%)
  streak now     5 days (2026-12-04 to 2026-12-08)
  longest streak 10 days (2026-11-14 to 2026-11-23)
  average mood   3.78 from 41 rated entries
  top tags       cooking (6), friends (6), outdoors (6), work (4), art (3)

By weekday
  Mon ██████████████████   8
  Tue ███████████          5
  Wed ████████████████     7
  Thu █████████            4
  Fri █████████            4
  Sat █████████            4
  Sun ████████████████████ 9

By mood
  😣 Awful                      0
  😕 Low   ████                 4
  😐 Okay  ███████████          10
  🙂 Good  ████████████████████ 18
  😄 Great ██████████           9
```

The same numbers, with bars for weekdays and moods, are on the Stats page:

![The stats page](docs/stats.png)

Export only the happiest cooking entries as Markdown:

```text
$ daybook export --user demo --format markdown --query "tag:cooking mood:great"
# Journal of demo

Exported 2026-12-08 03:22 from daybook 0.1.0.

## Sunday, 25 October 2026 · Bread, finally

*Mood: 😄 Great · Tags: cooking*

The sourdough rose this time. I fed the starter twice yesterday and kept the bowl next to the oven.

- 500 g flour
- 350 g water
- a lot of patience

Next time: **less salt**.
...
```

Copy one journal into another account, checking first:

```text
$ daybook export --user demo -o backup.json
Wrote 41 entries to backup.json
$ daybook restore backup.json --user lucas --dry-run
Would restore 41 entries.
Would add 14 new tags.
$ daybook restore backup.json --user lucas
Restored 41 entries.
Added 14 new tags.
$ daybook restore backup.json --user lucas
Restored 0 entries, skipped 41 already in the journal.
```

### Backup format

A JSON backup is plain, readable JSON that other tools can produce too. Only `date` and `body` are required; `created_at` and `updated_at` are kept when present. A bare list of entries is also accepted.

```json
{
  "format": "daybook",
  "version": 1,
  "app_version": "0.1.0",
  "exported_at": "2026-12-08T03:22:49Z",
  "user": "demo",
  "entries": [
    {
      "date": "2024-12-08",
      "title": "Snow day",
      "body": "School closed, roads empty. Built a lopsided snowman with the neighbours' kids.",
      "mood": 5,
      "tags": ["friends", "weather"],
      "starred": true,
      "created_at": "2024-12-08T18:46:00Z",
      "updated_at": "2024-12-08T18:46:00Z"
    }
  ]
}
```

## Configuration

Everything is optional and set through environment variables:

| Variable | Default | Meaning |
| --- | --- | --- |
| `DAYBOOK_DATA_DIR` | `~/.local/share/daybook` (`%LOCALAPPDATA%\daybook` on Windows, `$XDG_DATA_HOME/daybook` when set) | Folder for the database, the secret key and collected static files |
| `DAYBOOK_SECRET_KEY` | random, stored in `secret.key` in the data folder | Django secret key, at least 32 characters |
| `DAYBOOK_TIME_ZONE` | `UTC` | Your time zone, e.g. `Europe/Lisbon`; it decides what "today" is |
| `DAYBOOK_WEEK_STARTS` | `monday` | `monday` or `sunday`, for the calendar |
| `DAYBOOK_ALLOWED_HOSTS` | `localhost,127.0.0.1,[::1]` | Host names the server answers to |
| `DAYBOOK_CSRF_TRUSTED_ORIGINS` | empty | Full origins such as `https://journal.example.com` when behind a proxy |
| `DAYBOOK_SECURE_COOKIES` | `false` | Send session and CSRF cookies over HTTPS only |
| `DAYBOOK_ALLOW_SIGNUP` | `false` | Let visitors create their own accounts |
| `DAYBOOK_PAGE_SIZE` | `15` | Entries per page, 1 to 200 |
| `DAYBOOK_DEBUG` | `false` | Django debug mode, for development only |

Invalid values stop the program with a clear message instead of starting with a surprise:

```text
$ DAYBOOK_TIME_ZONE=Mars/Olympus daybook serve
daybook: configuration error: DAYBOOK_TIME_ZONE 'Mars/Olympus' is not a known time zone
```

### Running on a server

`daybook serve --host 0.0.0.0` is enough on a home network. On the internet, put it behind a reverse proxy that handles HTTPS and set, for example:

```bash
export DAYBOOK_ALLOWED_HOSTS=journal.example.com
export DAYBOOK_CSRF_TRUSTED_ORIGINS=https://journal.example.com
export DAYBOOK_SECURE_COOKIES=true
export DAYBOOK_TIME_ZONE=America/Sao_Paulo
daybook serve --host 127.0.0.1 --port 8000
```

The WSGI application is `daybook.wsgi:application` if you prefer another server.

## Project structure

```text
daybook/
├── pyproject.toml
├── src/daybook/
│   ├── cli.py                  the daybook command
│   ├── config.py               environment variables, data folder, secret key
│   ├── settings.py, urls.py, wsgi.py
│   └── journal/
│       ├── models.py           Entry, Tag and moods
│       ├── forms.py            entry, sign-up and import forms
│       ├── views.py            pages; accounts.py has sign-in, sign-out, sign-up
│       ├── markup.py           the safe formatting renderer
│       ├── search.py           search language parser and filters
│       ├── stats.py            streaks and summaries
│       ├── monthgrid.py        calendar grid
│       ├── exchange.py         JSON and Markdown export, backup import
│       ├── tagging.py          tag rules
│       ├── queries.py          on-this-day and statistics queries
│       ├── management/commands/  serve, adduser, export, restore, stats, demo
│       ├── templates/          pages
│       └── static/journal/     stylesheet and icon
└── tests/                      pytest suite with its own settings
```

## Running the tests

```bash
pip install -e ".[dev]"
pytest
```

The suite has 422 tests covering the formatting renderer, the search language, streaks, the calendar grid, backups, every page (including that one account can never see or change another's entries) and every command. It runs on an in-memory database and never touches your journal.

## License

MIT. See [LICENSE](LICENSE).
