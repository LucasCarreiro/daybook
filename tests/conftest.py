from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model

from daybook.journal.models import Entry, local_today
from daybook.journal.tagging import resolve_tags

PASSWORD = "quiet-harbour-2026"


@pytest.fixture
def today():
    return local_today()


@pytest.fixture
def alice(db):
    return get_user_model().objects.create_user(username="alice", password=PASSWORD)


@pytest.fixture
def bob(db):
    return get_user_model().objects.create_user(username="bob", password=PASSWORD)


@pytest.fixture
def make_entry(today):
    def make(owner, body="Some words about the day.", days_ago=0, tags=(), **fields):
        fields.setdefault("entry_date", today - timedelta(days=days_ago))
        entry = Entry.objects.create(owner=owner, body=body, **fields)
        if tags:
            entry.tags.set(resolve_tags(owner, tags))
        return entry

    return make


@pytest.fixture
def signed_in(client, alice):
    client.force_login(alice)
    return client
