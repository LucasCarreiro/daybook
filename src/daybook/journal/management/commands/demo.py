import random
import secrets
from datetime import datetime, time, timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from daybook.journal.models import Entry, local_today
from daybook.journal.tagging import resolve_tags

SAMPLES = [
    (
        "Bread, finally",
        "The sourdough rose this time. I fed the starter twice yesterday and kept the bowl next to the oven.\n\n- 500 g flour\n- 350 g water\n- a lot of patience\n\nNext time: **less salt**.",
        5,
        ["cooking"],
    ),
    (
        "",
        "Rainy all day. Read on the sofa and finished the second half of the novel. The ending was quieter than I expected, which I liked.",
        3,
        ["reading"],
    ),
    (
        "Long walk by the river",
        "Took the path past the old mill and back over the footbridge, about 9 km. Saw a heron standing completely still for ten minutes.",
        4,
        ["outdoors", "walking"],
    ),
    (
        "Slow morning",
        "Woke up late, made coffee, and did nothing in particular until noon. *Exactly* what I needed after this week.",
        4,
        [],
    ),
    (
        "Deadline day",
        "Shipped the report at 17:40. Tired, but the charts came out clean.\n\n- [x] send the report\n- [x] book the dentist\n- [ ] answer the long email",
        3,
        ["work"],
    ),
    ("", "Headache most of the afternoon. Went to bed early.", 2, []),
    (
        "Market haul",
        "Picked up pears, a wedge of hard cheese and a bunch of dill. The stall with the honey was closed again.",
        4,
        ["cooking"],
    ),
    (
        "Fixed the bike",
        "Replaced the inner tube and adjusted the rear brake. Took three tries to get the wheel straight. Rode around the block twice just to enjoy it.",
        4,
        ["bike", "outdoors"],
    ),
    (
        "Call with Ana",
        "We talked for almost two hours. She is moving to Porto in spring and already has a list of bakeries to try.\n\n> Life is too short for bad bread.\n\nHard to argue with that.",
        5,
        ["friends"],
    ),
    ("", "Nothing special today. Work, dinner, one episode of the documentary series, bed.", 3, []),
    (
        "Museum afternoon",
        "The new photography room is worth the visit. Spent most of the time in front of a series of night-time harbour pictures.",
        4,
        ["art"],
    ),
    (
        "Grey and heavy",
        "Couldn't focus at all. Wrote three paragraphs and deleted two. Tomorrow will be better.",
        2,
        ["work"],
    ),
    (
        "Garden notes",
        "Planted the garlic in the back bed, twelve cloves in two rows. The mint is trying to take over everything again.",
        4,
        ["garden"],
    ),
    (
        "Board game night",
        "Five of us around the kitchen table. I lost badly at the trading game and won the short card game by pure luck.",
        5,
        ["friends", "games"],
    ),
    ("", "First frost this morning. The car windows took ten minutes to clear.", 3, ["weather"]),
    (
        "New recipe",
        "Tried a lentil soup with smoked paprika and lemon. Good enough to write down:\n\n1. Fry onion, carrot, garlic\n2. Add lentils, paprika, stock\n3. Simmer 25 minutes, finish with lemon",
        4,
        ["cooking"],
    ),
    (
        "Early run",
        "5 km before work. Legs heavy for the first kilometre, then everything settled. Sunrise over the rooftops.",
        5,
        ["running", "outdoors"],
    ),
    (
        "Waiting room",
        "Spent an hour at the clinic for a routine check. Read half a magazine about sailing boats I will never own.",
        3,
        [],
    ),
    (
        "Tidied the desk",
        "Threw out old notes, sorted the cables, found a pen I lost in the summer. The room feels twice as big.",
        4,
        ["home"],
    ),
    (
        "Too much screen time",
        "Noticed I picked up the phone forty times before lunch. Left it in the other room for the afternoon and it helped.",
        3,
        [],
    ),
]

PAST = [
    (
        "A year of this",
        "Looking back at the first pages of this journal. Some of the worries from back then feel small now.",
        4,
        ["reflection"],
    ),
    (
        "Snow day",
        "School closed, roads empty. Built a lopsided snowman with the neighbours' kids.",
        5,
        ["weather", "friends"],
    ),
]


class Command(BaseCommand):
    help = "Create an account filled with sample entries, to try daybook out."

    def add_arguments(self, parser):
        parser.add_argument("--user", default="demo", help="Account to create or fill (default demo).")
        parser.add_argument(
            "--password", help="Password for a new account; a random one is printed when left out."
        )
        parser.add_argument("--days", type=int, default=45, help="How many past days to cover (default 45).")
        parser.add_argument(
            "--seed", type=int, default=7, help="Random seed, for the same sample every time (default 7)."
        )

    def handle(self, *args, user, password, days, seed, **options):
        if not 1 <= days <= 3650:
            raise CommandError("--days must be between 1 and 3650.")
        model = get_user_model()
        account = model.objects.filter(username=user).first()
        created_password = None
        if account is None:
            created_password = password or secrets.token_urlsafe(9)
            account = model.objects.create_user(username=user, password=created_password)
        elif Entry.objects.owned_by(account).exists():
            raise CommandError(f"{user!r} already has entries; choose another --user.")
        rng = random.Random(seed)
        today = local_today()
        made = 0
        with transaction.atomic():
            sample = 0
            for back in range(days - 1, -1, -1):
                day = today - timedelta(days=back)
                if back > 0 and rng.random() < 0.22:
                    continue
                title, body, mood, tags = SAMPLES[sample % len(SAMPLES)]
                sample += 1
                made += self.add(account, day, title, body, mood, tags, rng)
                if rng.random() < 0.08:
                    extra = SAMPLES[(sample * 7) % len(SAMPLES)]
                    made += self.add(account, day, *extra, rng)
            for years, (title, body, mood, tags) in enumerate(PAST, start=1):
                try:
                    day = today.replace(year=today.year - years)
                except ValueError:
                    day = today.replace(year=today.year - years, day=28)
                made += self.add(account, day, title, body, mood, tags, rng)
        self.stdout.write(self.style.SUCCESS(f"Added {made} sample entries to {user!r}."))
        if created_password:
            self.stdout.write(f"Sign in as {user!r} with the password: {created_password}")

    def add(self, account, day, title, body, mood, tags, rng) -> int:
        moment = datetime.combine(day, time(hour=rng.randint(7, 22), minute=rng.randint(0, 59)))
        entry = Entry.objects.create(
            owner=account,
            entry_date=day,
            title=title,
            body=body,
            mood=mood,
            starred=rng.random() < 0.12,
            created_at=timezone.make_aware(moment),
        )
        entry.tags.set(resolve_tags(account, tags))
        Entry.objects.filter(pk=entry.pk).update(updated_at=entry.created_at)
        return 1
