from django.contrib import admin

from daybook.journal.models import Entry, Tag


@admin.register(Entry)
class EntryAdmin(admin.ModelAdmin):
    list_display = ["display_title", "owner", "entry_date", "mood", "starred", "words"]
    list_filter = ["starred", "mood", "entry_date", "owner"]
    search_fields = ["title", "body", "owner__username"]
    date_hierarchy = "entry_date"
    filter_horizontal = ["tags"]
    readonly_fields = ["created_at", "updated_at"]
    list_select_related = ["owner"]

    @admin.display(description="title")
    def display_title(self, entry):
        return entry.display_title

    @admin.display(description="words")
    def words(self, entry):
        return entry.word_count


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ["name", "slug", "owner"]
    list_filter = ["owner"]
    search_fields = ["name", "slug"]
    prepopulated_fields = {"slug": ["name"]}
