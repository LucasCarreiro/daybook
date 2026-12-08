from django.contrib.auth import get_user_model
from django.core.management.base import CommandError


def pick_user(username: str | None):
    users = get_user_model().objects
    if username:
        try:
            return users.get_by_natural_key(username)
        except users.model.DoesNotExist:
            raise CommandError(f"There is no account called {username!r}.") from None
    found = list(users.order_by("pk")[:2])
    if not found:
        raise CommandError("There are no accounts yet. Create one with: daybook adduser <name>")
    if len(found) > 1:
        raise CommandError("There is more than one account; choose one with --user.")
    return found[0]
