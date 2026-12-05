# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Placement helpers of program items.

Imports only ``program.models`` so that ``events.schedule`` can use it
without an import cycle."""
from django.db.models import F

from program.models import Item


def placement_key(item):
    """Comparable description of where an item is placed (None if unplaced)."""
    if not item.is_placed:
        return None
    return {
        "date": item.date.isoformat(),
        "start": item.start_time.strftime("%H:%M"),
        "room": item.room_id,
        "plenary": item.plenary,
        "duration": item.duration_minutes,
    }


def change_snapshot(item):
    return {
        "placement": placement_key(item),
        "title_de": item.title_de,
        "title_en": item.title_en,
    }


def mark_changed(item, before, *, published, now):
    """Set ``changed_at`` for a relevant change of a published program.

    Relevant: placement or title changed and the item was or is placed.
    Does not save."""
    if not published:
        return
    after = change_snapshot(item)
    if after == before:
        return
    if before["placement"] is None and after["placement"] is None:
        return
    item.changed_at = now


def unplace(items_qs, *, published, now):
    """Remove items from the plan; returns the number of items changed.

    Sessions lose ``plenary``, breaks keep it (they are plenary by nature)."""
    changes = {"version": F("version") + 1}
    if published:
        changes["changed_at"] = now
    count = 0
    for kind, plenary in ((Item.Kind.SESSION, False), (Item.Kind.BREAK, True)):
        count += items_qs.filter(kind=kind).update(
            date=None, start_time=None, room=None, plenary=plenary, **changes
        )
    return count
