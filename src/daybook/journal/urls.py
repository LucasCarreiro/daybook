from django.urls import path, register_converter

from daybook.journal import views
from daybook.journal.converters import IsoDateConverter

register_converter(IsoDateConverter, "isodate")

app_name = "journal"

urlpatterns = [
    path("", views.entry_list, name="entries"),
    path("entries/new/", views.entry_create, name="entry_create"),
    path("entries/<int:pk>/", views.entry_detail, name="entry"),
    path("entries/<int:pk>/edit/", views.entry_update, name="entry_update"),
    path("entries/<int:pk>/delete/", views.entry_delete, name="entry_delete"),
    path("entries/<int:pk>/star/", views.entry_star, name="entry_star"),
    path("day/<isodate:day>/", views.day_view, name="day"),
    path("calendar/", views.calendar_today, name="calendar"),
    path("calendar/<int:year>/<int:month>/", views.calendar_month, name="calendar_month"),
    path("on-this-day/", views.on_this_day, name="on_this_day"),
    path("tags/", views.tag_list, name="tags"),
    path("stats/", views.stats_view, name="stats"),
    path("backup/", views.backup, name="backup"),
    path("backup/export.<str:kind>", views.export_file, name="export"),
]
