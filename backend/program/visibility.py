# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Which program items the public may see.

An item is public only if it is accepted, placed, and its decision (if any)
has been communicated. Imports models only, so ``public.py`` and
``public_program.py`` can both use it without an import cycle.
"""
from django.db.models import Prefetch, Q

from program.models import Contributor, Item


def visible_items(event):
    """Publicly visible items of ``event`` (empty unless the program is published)."""
    if not event.program_published:
        return Item.objects.none()
    return (
        Item.objects.filter(
            Q(room__isnull=False) | Q(plenary=True),
            event=event,
            status=Item.Status.ACCEPTED,
            date__isnull=False,
            start_time__isnull=False,
        )
        .filter(Q(decided_at__isnull=True) | Q(decision_notified_at__isnull=False))
        .select_related("room", "track")
        .prefetch_related(
            Prefetch(
                "contributors",
                queryset=Contributor.objects.order_by("position", "id"),
            )
        )
    )


def is_publicly_visible(item):
    """The rule of ``visible_items`` for a single item (ignores ``program_published``)."""
    return (
        item.status == Item.Status.ACCEPTED
        and item.date is not None
        and item.start_time is not None
        and (item.room_id is not None or item.plenary)
        and (item.decided_at is None or item.decision_notified_at is not None)
    )


def has_public_program(event):
    return bool(event.program_published) and visible_items(event).exists()
