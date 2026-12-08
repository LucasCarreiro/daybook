from __future__ import annotations

from datetime import timedelta
from urllib.parse import urlencode

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone

from daybook.journal import markup
from daybook.journal.text import count_words, reading_minutes, shorten, weekday_slug


class Mood(models.IntegerChoices):
    AWFUL = 1, "Awful"
    LOW = 2, "Low"
    OKAY = 3, "Okay"
    GOOD = 4, "Good"
    GREAT = 5, "Great"


MOOD_FACES = {1: "😣", 2: "😕", 3: "😐", 4: "🙂", 5: "😄"}


def local_today():
    return timezone.localdate()


class Tag(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="journal_tags")
    name = models.CharField(max_length=40)
    slug = models.SlugField(max_length=60, allow_unicode=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["owner", "slug"], name="journal_tag_slug_per_owner"),
        ]

    def __str__(self) -> str:
        return self.name

    def get_absolute_url(self) -> str:
        return reverse("journal:entries") + "?" + urlencode({"q": f"tag:{self.slug}"})


class EntryQuerySet(models.QuerySet):
    def owned_by(self, user):
        return self.filter(owner=user)

    def newer_than(self, entry):
        stamp = (entry.entry_date, entry.created_at, entry.pk)
        return self.filter(
            Q(entry_date__gt=stamp[0])
            | Q(entry_date=stamp[0], created_at__gt=stamp[1])
            | Q(entry_date=stamp[0], created_at=stamp[1], pk__gt=stamp[2])
        ).order_by("entry_date", "created_at", "pk")

    def older_than(self, entry):
        stamp = (entry.entry_date, entry.created_at, entry.pk)
        return self.filter(
            Q(entry_date__lt=stamp[0])
            | Q(entry_date=stamp[0], created_at__lt=stamp[1])
            | Q(entry_date=stamp[0], created_at=stamp[1], pk__lt=stamp[2])
        ).order_by("-entry_date", "-created_at", "-pk")


class Entry(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="journal_entries"
    )
    entry_date = models.DateField("date", default=local_today)
    title = models.CharField(max_length=200, blank=True)
    body = models.TextField()
    mood = models.PositiveSmallIntegerField(choices=Mood.choices, null=True, blank=True)
    tags = models.ManyToManyField(Tag, blank=True, related_name="entries")
    starred = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    objects = EntryQuerySet.as_manager()

    class Meta:
        ordering = ["-entry_date", "-created_at", "-pk"]
        verbose_name_plural = "entries"
        indexes = [models.Index(fields=["owner", "entry_date"], name="journal_entry_owner_date")]

    def __str__(self) -> str:
        return f"{self.entry_date.isoformat()} {self.display_title}"

    def get_absolute_url(self) -> str:
        return reverse("journal:entry", args=[self.pk])

    def clean(self):
        super().clean()
        if self.entry_date and self.entry_date > local_today():
            raise ValidationError({"entry_date": "An entry can't be dated in the future."})

    @property
    def display_title(self) -> str:
        if self.title.strip():
            return self.title.strip()
        text = markup.plain(self.body)
        return shorten(text, 60) if text else "Untitled"

    @property
    def has_title(self) -> bool:
        return bool(self.title.strip())

    @property
    def word_count(self) -> int:
        return count_words(markup.plain(self.body))

    @property
    def reading_minutes(self) -> int:
        return reading_minutes(self.word_count)

    @property
    def excerpt(self) -> str:
        return shorten(markup.plain(self.body), 220)

    @property
    def weekday(self) -> str:
        return weekday_slug(self.entry_date)

    @property
    def mood_face(self) -> str:
        return MOOD_FACES.get(self.mood, "")

    @property
    def was_edited(self) -> bool:
        if not self.updated_at or not self.created_at:
            return False
        return self.updated_at - self.created_at > timedelta(minutes=1)
