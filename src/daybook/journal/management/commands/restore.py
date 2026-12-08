import sys
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from daybook.journal import exchange
from daybook.journal.management.helpers import pick_user


class Command(BaseCommand):
    help = "Add the entries of a JSON backup to a journal, skipping ones it already has."

    def add_arguments(self, parser):
        parser.add_argument(
            "file", help="Backup file made by export or the Backup page; - reads standard input."
        )
        parser.add_argument("--user", help="Account to restore into (needed when there is more than one).")
        parser.add_argument("--dry-run", action="store_true", help="Only report what would happen.")
        parser.add_argument(
            "--allow-duplicates",
            action="store_true",
            help="Also add entries whose date, title and text are already in the journal.",
        )

    def handle(self, *args, file, user, dry_run, allow_duplicates, **options):
        owner = pick_user(user)
        if file == "-":
            text = sys.stdin.read()
        else:
            path = Path(file)
            if not path.is_file():
                raise CommandError(f"{file} is not a file.")
            try:
                text = path.read_text(encoding="utf-8-sig")
            except UnicodeDecodeError:
                raise CommandError(f"{file} is not UTF-8 text.") from None
        try:
            items = exchange.parse_backup(text)
        except exchange.BackupError as error:
            raise CommandError(str(error)) from None
        report = exchange.restore(owner, items, allow_duplicates=allow_duplicates, dry_run=dry_run)
        self.stdout.write(report.sentence())
        if report.tags_created:
            noun = "tag" if report.tags_created == 1 else "tags"
            self.stdout.write(f"{'Would add' if dry_run else 'Added'} {report.tags_created} new {noun}.")
