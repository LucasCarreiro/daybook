from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Prepare the database and static files, then serve daybook with Waitress."

    def add_arguments(self, parser):
        parser.add_argument("--host", default="127.0.0.1", help="Address to listen on (default 127.0.0.1).")
        parser.add_argument("--port", type=int, default=8000, help="Port to listen on (default 8000).")
        parser.add_argument("--threads", type=int, default=4, help="Worker threads (default 4).")
        parser.add_argument(
            "--skip-setup",
            action="store_true",
            help="Do not run migrations and collect static files before starting.",
        )

    def handle(self, *args, host, port, threads, skip_setup, **options):
        if not 1 <= port <= 65535:
            raise CommandError("--port must be between 1 and 65535.")
        if threads < 1:
            raise CommandError("--threads must be at least 1.")
        if not skip_setup:
            settings.DATA_DIR.mkdir(parents=True, exist_ok=True)
            call_command("migrate", interactive=False, verbosity=0)
            call_command("collectstatic", interactive=False, verbosity=0)
        from waitress import serve

        from daybook.wsgi import application

        shown = f"[{host}]" if ":" in host else host
        self.stdout.write(f"daybook is running at http://{shown}:{port}/")
        self.stdout.write(f"Data folder: {settings.DATA_DIR}")
        if not get_user_model().objects.exists():
            self.stdout.write("No accounts yet. In another terminal run: daybook adduser <name>")
        self.stdout.write("Press Ctrl+C to stop.")
        self.stdout.flush()
        serve(application, host=host, port=port, threads=threads, ident="daybook", _quiet=True)
