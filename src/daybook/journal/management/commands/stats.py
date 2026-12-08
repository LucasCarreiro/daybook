import json

from django.core.management.base import BaseCommand

from daybook.journal.management.helpers import pick_user
from daybook.journal.models import MOOD_FACES, Entry, Mood, local_today
from daybook.journal.queries import collect_facts
from daybook.journal.stats import WEEKDAY_NAMES, summarize


def streak_text(streak) -> str:
    if streak is None:
        return "none"
    days = "day" if streak.days == 1 else "days"
    return f"{streak.days} {days} ({streak.start.isoformat()} to {streak.end.isoformat()})"


class Command(BaseCommand):
    help = "Show writing statistics for a journal."

    def add_arguments(self, parser):
        parser.add_argument("--user", help="Account to inspect (needed when there is more than one).")
        parser.add_argument("--json", dest="as_json", action="store_true", help="Print the numbers as JSON.")

    def handle(self, *args, user, as_json, **options):
        owner = pick_user(user)
        summary = summarize(collect_facts(Entry.objects.owned_by(owner)), local_today())
        if as_json:
            self.stdout.write(dumps(owner, summary))
            return
        name = owner.get_username()
        if not summary.entries:
            self.stdout.write(f"{name} has not written anything yet.")
            return
        width = max(summary.weekdays) or 1
        lines = [
            f"Journal of {name}",
            f"  entries        {summary.entries}",
            f"  words          {summary.words} (about {summary.average_words} per entry)",
            f"  days written   {summary.days_written} of {summary.span_days} since {summary.first_day.isoformat()} ({summary.coverage}%)",
            f"  streak now     {streak_text(summary.current)}",
            f"  longest streak {streak_text(summary.longest)}",
        ]
        if summary.average_mood is not None:
            lines.append(f"  average mood   {summary.average_mood} from {summary.rated} rated entries")
        if summary.top_tags:
            lines.append(
                "  top tags       " + ", ".join(f"{tag} ({uses})" for tag, uses in summary.top_tags[:5])
            )
        lines.append("")
        lines.append("By weekday")
        for index, count in enumerate(summary.weekdays):
            bar = "█" * round(20 * count / width)
            lines.append(f"  {WEEKDAY_NAMES[index][:3]} {bar:<20} {count}")
        if summary.rated:
            lines.append("")
            lines.append("By mood")
            mood_width = max(summary.moods.values()) or 1
            for value, count in summary.moods.items():
                bar = "█" * round(20 * count / mood_width)
                lines.append(f"  {MOOD_FACES[value]} {Mood(value).label:<5} {bar:<20} {count}")
        self.stdout.write("\n".join(lines))


def dumps(owner, summary) -> str:
    def streak(value):
        if value is None:
            return None
        return {"days": value.days, "start": value.start.isoformat(), "end": value.end.isoformat()}

    data = {
        "user": owner.get_username(),
        "entries": summary.entries,
        "words": summary.words,
        "average_words": summary.average_words,
        "days_written": summary.days_written,
        "first_day": summary.first_day.isoformat() if summary.first_day else None,
        "last_day": summary.last_day.isoformat() if summary.last_day else None,
        "coverage_percent": summary.coverage,
        "current_streak": streak(summary.current),
        "longest_streak": streak(summary.longest),
        "average_mood": summary.average_mood,
        "moods": {Mood(value).label.lower(): count for value, count in summary.moods.items()},
        "weekdays": {WEEKDAY_NAMES[index].lower(): count for index, count in enumerate(summary.weekdays)},
        "top_tags": [{"tag": tag, "entries": uses} for tag, uses in summary.top_tags],
    }
    return json.dumps(data, ensure_ascii=False, indent=2)
