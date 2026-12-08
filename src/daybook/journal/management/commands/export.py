from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from daybook.journal import exchange
from daybook.journal.management.helpers import pick_user
from daybook.journal.models import Entry, local_today
from daybook.journal.search import filter_entries, parse_query


class Command(BaseCommand):
    help = "Write a journal to a JSON backup or a Markdown document."

    def add_arguments(self, parser):
        parser.add_argument("--user", help="Account to export (needed when there is more than one).")
        parser.add_argument(
            "--format",
            choices=["json", "markdown"],
            default="json",
            help="json keeps everything and can be restored; markdown is for reading (default json).",
        )
        parser.add_argument(
            "--query", default="", help='Only export entries matching this search, e.g. "tag:travel".'
        )
        parser.add_argument("-o", "--output", help="File to write; standard output when left out.")

    def handle(self, *args, user, format, query, output, **options):
        owner = pick_user(user)
        search = parse_query(query, local_today())
        if search.problems:
            raise CommandError(" ".join(search.problems))
        entries = filter_entries(Entry.objects.owned_by(owner), search)
        entries = entries.prefetch_related("tags").order_by("entry_date", "created_at", "pk")
        if format == "json":
            text = exchange.export_json(owner, entries)
        else:
            text = exchange.export_markdown(owner, entries)
        if not output or output == "-":
            self.stdout.write(text, ending="")
            return
        path = Path(output)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        count = entries.count()
        noun = "entry" if count == 1 else "entries"
        self.stderr.write(f"Wrote {count} {noun} to {path}")
