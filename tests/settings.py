import os
import tempfile
from pathlib import Path

os.environ.setdefault("DAYBOOK_DATA_DIR", str(Path(tempfile.gettempdir()) / "daybook-test-data"))
os.environ.setdefault("DAYBOOK_SECRET_KEY", "test-only-key-that-is-long-enough-for-django-0123456789")

from daybook.settings import *

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
DAYBOOK_PAGE_SIZE = 5
