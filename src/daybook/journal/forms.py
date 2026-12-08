from __future__ import annotations

from django import forms
from django.conf import settings
from django.contrib.auth.forms import UserCreationForm

from daybook.journal.exchange import BackupError, parse_backup
from daybook.journal.models import MOOD_FACES, Entry, Mood, local_today
from daybook.journal.tagging import TagError, parse_tag_names, resolve_tags


class EntryForm(forms.ModelForm):
    tags_text = forms.CharField(
        label="Tags",
        required=False,
        max_length=600,
        help_text="Separate tags with commas.",
        widget=forms.TextInput(attrs={"placeholder": "travel, family", "autocomplete": "off"}),
    )

    class Meta:
        model = Entry
        fields = ["entry_date", "title", "body", "mood", "starred"]
        labels = {"entry_date": "Date", "body": "Entry", "starred": "Star this entry"}
        widgets = {
            "entry_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "title": forms.TextInput(attrs={"placeholder": "Optional", "autocomplete": "off"}),
            "body": forms.Textarea(attrs={"rows": 16, "placeholder": "What happened today?"}),
            "mood": forms.RadioSelect,
        }

    def __init__(self, *args, owner, **kwargs):
        kwargs.setdefault("label_suffix", "")
        super().__init__(*args, **kwargs)
        self.owner = owner
        if self.instance.pk is None:
            self.instance.owner = owner
        else:
            self.initial.setdefault("tags_text", ", ".join(tag.name for tag in self.instance.tags.all()))
        self.fields["entry_date"].widget.attrs["max"] = local_today().isoformat()
        self.fields["mood"].choices = [("", "None")] + [
            (mood.value, f"{MOOD_FACES[mood.value]} {mood.label}") for mood in Mood
        ]
        self.fields["body"].strip = False

    def clean_body(self):
        body = self.cleaned_data["body"].replace("\r\n", "\n").replace("\r", "\n")
        if not body.strip():
            raise forms.ValidationError("Write something before saving.")
        return body.strip("\n").rstrip()

    def clean_tags_text(self):
        try:
            return parse_tag_names(self.cleaned_data.get("tags_text", ""))
        except TagError as error:
            raise forms.ValidationError(str(error)) from None

    def save(self, commit: bool = True) -> Entry:
        entry = super().save(commit=False)
        entry.owner = self.owner
        if commit:
            entry.save()
            entry.tags.set(resolve_tags(self.owner, self.cleaned_data.get("tags_text", [])))
        return entry


class SignupForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        fields = ("username",)


class ImportForm(forms.Form):
    backup = forms.FileField(
        label="Backup file",
        help_text="A .json file exported from daybook.",
        widget=forms.ClearableFileInput(attrs={"accept": ".json,application/json"}),
    )
    allow_duplicates = forms.BooleanField(
        label="Import entries that are already in my journal",
        required=False,
    )

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("label_suffix", "")
        super().__init__(*args, **kwargs)

    def clean_backup(self):
        upload = self.cleaned_data["backup"]
        limit = settings.DAYBOOK_IMPORT_LIMIT
        if upload.size > limit:
            raise forms.ValidationError(f"The file is larger than {limit // (1024 * 1024)} MB.")
        raw = upload.read()
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise forms.ValidationError("The file is not UTF-8 text.") from None
        try:
            return parse_backup(text)
        except BackupError as error:
            raise forms.ValidationError(str(error)) from None
