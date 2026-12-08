from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods, require_POST

from daybook.journal import exchange, monthgrid
from daybook.journal.forms import EntryForm, ImportForm
from daybook.journal.models import MOOD_FACES, Entry, Mood, local_today
from daybook.journal.queries import collect_facts, memories
from daybook.journal.search import filter_entries, parse_query
from daybook.journal.stats import WEEKDAY_NAMES, current_streak, summarize
from daybook.journal.text import relative_day


def owned(request):
    return Entry.objects.owned_by(request.user)


def quote(entry: Entry) -> str:
    return f"“{entry.display_title}”"


@login_required
def entry_list(request):
    today = local_today()
    query = parse_query(request.GET.get("q", ""), today)
    for problem in query.problems:
        messages.warning(request, problem)
    base = owned(request)
    found = filter_entries(base.prefetch_related("tags"), query)
    page = Paginator(found, settings.DAYBOOK_PAGE_SIZE).get_page(request.GET.get("page"))
    days = base.values_list("entry_date", flat=True).distinct()
    context = {
        "page": page,
        "query": query,
        "q": query.text,
        "has_entries": base.exists(),
        "streak": current_streak(days, today),
        "wrote_today": base.filter(entry_date=today).exists(),
        "memories": memories(base, today).count(),
    }
    return render(request, "journal/entry_list.html", context)


@login_required
def entry_detail(request, pk: int):
    entry = get_object_or_404(owned(request).prefetch_related("tags"), pk=pk)
    context = {
        "entry": entry,
        "newer": owned(request).newer_than(entry).first(),
        "older": owned(request).older_than(entry).first(),
    }
    return render(request, "journal/entry_detail.html", context)


def requested_day(request) -> date | None:
    raw = request.GET.get("date", "")
    try:
        day = date.fromisoformat(raw)
    except ValueError:
        return None
    return day if day <= local_today() else None


@login_required
@require_http_methods(["GET", "POST"])
def entry_create(request):
    initial = {}
    day = requested_day(request)
    if day:
        initial["entry_date"] = day
    data = request.POST if request.method == "POST" else None
    form = EntryForm(data, owner=request.user, initial=initial)
    if request.method == "POST" and form.is_valid():
        entry = form.save()
        messages.success(request, f"Saved {quote(entry)}.")
        return redirect(entry)
    return render(request, "journal/entry_form.html", {"form": form, "creating": True})


@login_required
@require_http_methods(["GET", "POST"])
def entry_update(request, pk: int):
    entry = get_object_or_404(owned(request), pk=pk)
    data = request.POST if request.method == "POST" else None
    form = EntryForm(data, instance=entry, owner=request.user)
    if request.method == "POST" and form.is_valid():
        entry = form.save()
        messages.success(request, f"Updated {quote(entry)}.")
        return redirect(entry)
    return render(request, "journal/entry_form.html", {"form": form, "entry": entry, "creating": False})


@login_required
@require_http_methods(["GET", "POST"])
def entry_delete(request, pk: int):
    entry = get_object_or_404(owned(request), pk=pk)
    if request.method == "POST":
        label = quote(entry)
        entry.delete()
        messages.success(request, f"Deleted {label}.")
        return redirect("journal:entries")
    return render(request, "journal/entry_confirm_delete.html", {"entry": entry})


@login_required
@require_POST
def entry_star(request, pk: int):
    entry = get_object_or_404(owned(request), pk=pk)
    entry.starred = not entry.starred
    entry.save(update_fields=["starred", "updated_at"])
    if entry.starred:
        messages.success(request, f"Starred {quote(entry)}.")
    else:
        messages.info(request, f"Removed the star from {quote(entry)}.")
    target = request.POST.get("next", "")
    if target and url_has_allowed_host_and_scheme(
        target, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return redirect(target)
    return redirect(entry)


@login_required
def day_view(request, day: date):
    entries = owned(request).filter(entry_date=day).prefetch_related("tags").order_by("created_at", "pk")
    today = local_today()
    context = {
        "day": day,
        "entries": entries,
        "previous_day": day - timedelta(days=1) if day > date.min else None,
        "next_day": day + timedelta(days=1) if day < today else None,
        "is_future": day > today,
        "relative": relative_day(day, today),
    }
    return render(request, "journal/day.html", context)


@login_required
def calendar_today(request):
    today = local_today()
    return redirect("journal:calendar_month", year=today.year, month=today.month)


@login_required
def calendar_month(request, year: int, month: int):
    if not monthgrid.valid_month(year, month):
        raise Http404("No such month.")
    first = date(year, month, 1)
    last = (first + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    rows = (
        owned(request)
        .filter(entry_date__gte=first - timedelta(days=7), entry_date__lte=last + timedelta(days=7))
        .values_list("entry_date", "mood")
    )
    counts: dict[date, int] = defaultdict(int)
    moods: dict[date, list[int]] = defaultdict(list)
    for day, mood in rows:
        counts[day] += 1
        if mood:
            moods[day].append(mood)
    info = {
        day: (count, sum(moods[day]) / len(moods[day]) if moods[day] else None)
        for day, count in counts.items()
    }
    today = local_today()
    weeks = monthgrid.month_grid(year, month, today, settings.DAYBOOK_FIRST_WEEKDAY, info)
    in_month = [cell for week in weeks for cell in week if cell.in_month]
    context = {
        "month_start": first,
        "weeks": weeks,
        "headers": monthgrid.weekday_headers(settings.DAYBOOK_FIRST_WEEKDAY),
        "previous": monthgrid.shift_month(year, month, -1),
        "next": monthgrid.shift_month(year, month, 1),
        "entry_count": sum(cell.count for cell in in_month),
        "days_written": sum(1 for cell in in_month if cell.count),
        "is_current": (year, month) == (today.year, today.month),
        "mood_faces": [(value, MOOD_FACES[value], Mood(value).label) for value in range(1, 6)],
    }
    return render(request, "journal/calendar.html", context)


@login_required
def on_this_day(request):
    today = local_today()
    entries = list(memories(owned(request), today).prefetch_related("tags"))
    groups: dict[int, list[Entry]] = defaultdict(list)
    for entry in entries:
        groups[today.year - entry.entry_date.year].append(entry)
    context = {
        "groups": sorted(groups.items()),
        "count": len(entries),
    }
    return render(request, "journal/on_this_day.html", context)


@login_required
def tag_list(request):
    tags = list(request.user.journal_tags.annotate(uses=Count("entries")).filter(uses__gt=0).order_by("name"))
    biggest = max((tag.uses for tag in tags), default=1)
    for tag in tags:
        tag.size = 1 + round(4 * (tag.uses - 1) / (biggest - 1)) if biggest > 1 else 1
    return render(request, "journal/tags.html", {"tags": tags})


@login_required
def stats_view(request):
    summary = summarize(collect_facts(owned(request)), local_today())
    peak = max(summary.weekdays) or 1
    weekdays = [
        (WEEKDAY_NAMES[index], count, round(100 * count / peak))
        for index, count in enumerate(summary.weekdays)
    ]
    mood_peak = max(summary.moods.values()) or 1
    moods = [
        (value, MOOD_FACES[value], Mood(value).label, count, round(100 * count / mood_peak))
        for value, count in summary.moods.items()
    ]
    busiest = None
    if summary.busiest_month:
        year, month, count = summary.busiest_month
        busiest = (date(year, month, 1), count)
    context = {"summary": summary, "weekdays": weekdays, "moods": moods, "busiest": busiest}
    return render(request, "journal/stats.html", context)


@login_required
@require_http_methods(["GET", "POST"])
def backup(request):
    if request.method == "POST":
        form = ImportForm(request.POST, request.FILES)
    else:
        form = ImportForm()
    if request.method == "POST" and form.is_valid():
        report = exchange.restore(
            request.user,
            form.cleaned_data["backup"],
            allow_duplicates=form.cleaned_data["allow_duplicates"],
        )
        messages.success(request, report.sentence())
        return redirect("journal:backup")
    context = {"form": form, "entry_count": owned(request).count()}
    return render(request, "journal/backup.html", context)


def download_name(request, extension: str) -> str:
    safe = "".join(char if char.isalnum() or char in "-_" else "-" for char in request.user.get_username())
    return f"daybook-{safe}-{local_today().isoformat()}.{extension}"


@login_required
def export_file(request, kind: str):
    entries = owned(request).prefetch_related("tags").order_by("entry_date", "created_at", "pk")
    if kind == "json":
        body = exchange.export_json(request.user, entries)
        response = HttpResponse(body, content_type="application/json; charset=utf-8")
    elif kind == "md":
        body = exchange.export_markdown(request.user, entries)
        response = HttpResponse(body, content_type="text/markdown; charset=utf-8")
    else:
        raise Http404("Unknown export format.")
    response["Content-Disposition"] = f'attachment; filename="{download_name(request, kind)}"'
    return response
