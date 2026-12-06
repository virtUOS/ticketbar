# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Public directory of organizers and folders, counting listed upcoming events."""
from django.db.models import Count

from events.models import Event
from organizers.models import Organizer, OrganizerFolder
from registrations.serializers import PUBLIC_EVENT_STATUSES


def _public_events():
    return Event.objects.select_related("venue", "organizer").filter(
        status__in=PUBLIC_EVENT_STATUSES, locked_by_admin=False
    )


def listed_events(now):
    """Public events that are upcoming and meant to appear in listings."""
    return _public_events().filter(ends_at__gt=now, listed=True)


def build_directory(now):
    counts = {
        row["organizer"]: row["n"]
        for row in listed_events(now)
        .order_by()
        .values("organizer")
        .annotate(n=Count("id"))
    }
    organizers = Organizer.objects.filter(pk__in=counts).order_by("name", "id")
    folders = {f.pk: f for f in OrganizerFolder.objects.all()}
    totals = {}
    for org in organizers:
        pk = org.folder_id
        while pk is not None:
            totals[pk] = totals.get(pk, 0) + counts[org.pk]
            pk = folders[pk].parent_id
    return {
        "folders": [
            {
                "slug": f.slug,
                "name": f.name,
                "parent": folders[f.parent_id].slug if f.parent_id else None,
                "count": totals[f.pk],
            }
            for f in sorted(folders.values(), key=lambda f: (f.name, f.pk))
            if totals.get(f.pk)
        ],
        "organizers": [
            {
                "slug": o.slug,
                "name": o.name,
                "folder": folders[o.folder_id].slug if o.folder_id else None,
                "count": counts[o.pk],
            }
            for o in organizers
        ],
    }


def folder_path(organizer):
    """Folders from the top down to the organizer's own folder."""
    path = []
    folder = organizer.folder
    while folder is not None:
        path.append({"slug": folder.slug, "name": folder.name})
        folder = folder.parent
    return path[::-1]
