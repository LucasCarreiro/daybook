from __future__ import annotations

from calendar import isleap
from collections import defaultdict
from datetime import date

from django.db.models import Q

from daybook.journal import markup
from daybook.journal.stats import Fact
from daybook.journal.text import count_words


def memories(queryset, today: date):
    same_day = Q(entry_date__month=today.month, entry_date__day=today.day)
    if today.month == 2 and today.day == 28 and not isleap(today.year):
        same_day |= Q(entry_date__month=2, entry_date__day=29)
    return queryset.filter(same_day, entry_date__year__lt=today.year)


def collect_facts(queryset) -> list[Fact]:
    names: dict[int, list[str]] = defaultdict(list)
    for entry_id, name in queryset.filter(tags__isnull=False).values_list("pk", "tags__name"):
        names[entry_id].append(name)
    return [
        Fact(day=day, words=count_words(markup.plain(body)), mood=mood, tags=tuple(names.get(pk, ())))
        for pk, day, body, mood in queryset.values_list("pk", "entry_date", "body", "mood")
    ]
