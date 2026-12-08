from django import template

from daybook.journal import markup
from daybook.journal.models import MOOD_FACES, Mood
from daybook.journal.text import weekday_slug

register = template.Library()


@register.filter
def rich(text):
    return markup.render(text or "")


@register.filter
def weekday_class(day):
    return f"day-{weekday_slug(day)}" if day else ""


@register.filter
def mood_face(value):
    return MOOD_FACES.get(value, "")


@register.filter
def mood_label(value):
    return Mood(value).label if value in MOOD_FACES else ""


@register.filter
def plural(count, words="entry,entries"):
    singular, many = words.split(",")
    return singular if count == 1 else many
