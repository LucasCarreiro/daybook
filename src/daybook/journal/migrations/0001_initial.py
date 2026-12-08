import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models

import daybook.journal.models


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Tag",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("name", models.CharField(max_length=40)),
                ("slug", models.SlugField(allow_unicode=True, max_length=60)),
                (
                    "owner",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="journal_tags",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "ordering": ["name"],
            },
        ),
        migrations.CreateModel(
            name="Entry",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "entry_date",
                    models.DateField(default=daybook.journal.models.local_today, verbose_name="date"),
                ),
                ("title", models.CharField(blank=True, max_length=200)),
                ("body", models.TextField()),
                (
                    "mood",
                    models.PositiveSmallIntegerField(
                        blank=True,
                        choices=[
                            (1, "Awful"),
                            (2, "Low"),
                            (3, "Okay"),
                            (4, "Good"),
                            (5, "Great"),
                        ],
                        null=True,
                    ),
                ),
                ("starred", models.BooleanField(default=False)),
                (
                    "created_at",
                    models.DateTimeField(default=django.utils.timezone.now, editable=False),
                ),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "owner",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="journal_entries",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "tags",
                    models.ManyToManyField(blank=True, related_name="entries", to="journal.tag"),
                ),
            ],
            options={
                "verbose_name_plural": "entries",
                "ordering": ["-entry_date", "-created_at", "-pk"],
            },
        ),
        migrations.AddConstraint(
            model_name="tag",
            constraint=models.UniqueConstraint(fields=("owner", "slug"), name="journal_tag_slug_per_owner"),
        ),
        migrations.AddIndex(
            model_name="entry",
            index=models.Index(fields=["owner", "entry_date"], name="journal_entry_owner_date"),
        ),
    ]
