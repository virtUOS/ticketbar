# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Public program API: the published, announced part of the plan.

Times are local-time text (``"HH:MM"``, ``"YYYY-MM-DD"``); an end past
midnight stays above 24 h (``"25:00"``). ``changed`` is computed here so the
browser clock does not matter. A GET never writes.
"""
from datetime import timedelta

from django.utils import timezone, translation
from rest_framework import status as http
from rest_framework.response import Response

from program.planning import _hhmm, _minutes, plan_days
from program.public import public_pages
from program.services import text_in
from program.visibility import visible_items
from registrations.api import (
    NOT_FOUND,
    _public_events,
    _PublicView,
    _request_language,
)

CHANGED_WINDOW = timedelta(hours=24)


def _sort_key(item):
    room = item.room
    return (
        item.date,
        item.start_time,
        0 if item.plenary else 1,
        room.position if room else 0,
        room.id if room else 0,
        item.id,
    )


def _item_payload(item, lang, now):
    start = _minutes(item.start_time)
    changed = item.changed_at is not None and now - item.changed_at < CHANGED_WINDOW
    return {
        "id": item.id,
        "kind": item.kind,
        "title": text_in(item, "title", lang),
        "abstract": text_in(item, "abstract", lang),
        "date": item.date.isoformat(),
        "start": _hhmm(start),
        "end": _hhmm(start + item.duration_minutes),
        "room": None if item.plenary else item.room_id,
        "plenary": item.plenary,
        "track": item.track_id,
        "contributors": [
            {"name": c.name, "affiliation": c.affiliation}
            for c in item.contributors.all()
        ],
        "changed": changed,
    }


def _days(event, items):
    days = {
        d.date.isoformat(): {
            "date": d.date.isoformat(),
            "start": _hhmm(d.start),
            "end": _hhmm(d.end),
        }
        for d in plan_days(event)
    }
    for item in items:
        key = item.date.isoformat()
        days.setdefault(key, {"date": key, "start": None, "end": None})
    return [days[k] for k in sorted(days)]


def public_program_payload(event, lang, now):
    with translation.override(lang):
        payload = {
            "event": {"slug": event.slug, "title": event.title},
            "pages": public_pages(event),
            "published": bool(event.program_published),
            "days": [],
            "rooms": [],
            "tracks": [],
            "items": [],
        }
        if not event.program_published:
            return payload
        items = sorted(visible_items(event), key=_sort_key)
        used = {i.track_id for i in items if i.track_id}
        payload["days"] = _days(event, items)
        payload["rooms"] = [
            {"id": r.id, "name": text_in(r, "name", lang)}
            for r in event.rooms.order_by("position", "id")
        ]
        payload["tracks"] = [
            {"id": t.id, "name": text_in(t, "name", lang), "color": t.color}
            for t in event.tracks.order_by("position", "id")
            if t.id in used
        ]
        payload["items"] = [_item_payload(i, lang, now) for i in items]
        return payload


class PublicProgramView(_PublicView):
    def get(self, request, slug):
        event = _public_events().filter(slug=slug).first()
        if event is None:
            return Response(NOT_FOUND, status=http.HTTP_404_NOT_FOUND)
        response = Response(
            public_program_payload(event, _request_language(request), timezone.now())
        )
        response["Cache-Control"] = "no-cache"
        return response
