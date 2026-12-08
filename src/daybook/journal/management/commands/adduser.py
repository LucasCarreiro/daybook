import getpass
import sys

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Create an account with its own private journal."

    def add_arguments(self, parser):
        parser.add_argument("username", help="Name used to sign in.")
        parser.add_argument(
            "--admin", action="store_true", help="Also allow the account into the admin site."
        )
        parser.add_argument(
            "--password-stdin",
            action="store_true",
            help="Read the password from the first line of standard input instead of prompting.",
        )

    def read_password(self, password_stdin: bool) -> str:
        if password_stdin:
            return sys.stdin.readline().rstrip("\r\n")
        first = getpass.getpass("Password: ")
        second = getpass.getpass("Password (again): ")
        if first != second:
            raise CommandError("The passwords do not match.")
        return first

    def handle(self, *args, username, admin, password_stdin, **options):
        model = get_user_model()
        username = username.strip()
        if not username:
            raise CommandError("The username cannot be empty.")
        field = model._meta.get_field(model.USERNAME_FIELD)
        try:
            field.clean(username, None)
        except ValidationError as error:
            raise CommandError(" ".join(error.messages)) from None
        if model.objects.filter(**{model.USERNAME_FIELD: username}).exists():
            raise CommandError(f"An account called {username!r} already exists.")
        password = self.read_password(password_stdin)
        if not password:
            raise CommandError("The password cannot be empty.")
        candidate = model(**{model.USERNAME_FIELD: username})
        try:
            validate_password(password, candidate)
        except ValidationError as error:
            raise CommandError(" ".join(error.messages)) from None
        if admin:
            model.objects.create_superuser(username=username, password=password)
        else:
            model.objects.create_user(username=username, password=password)
        kind = "admin account" if admin else "account"
        self.stdout.write(self.style.SUCCESS(f"Created the {kind} {username!r}."))
