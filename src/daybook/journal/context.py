from django.conf import settings

from daybook import __version__
from daybook.journal.models import local_today


def site(request):
    return {
        "allow_signup": settings.DAYBOOK_ALLOW_SIGNUP,
        "today": local_today(),
        "daybook_version": __version__,
    }
