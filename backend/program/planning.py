# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Program plan of an event: bridge between the models and ``program.engine``.

Writes lock in the global order: ``lock_event`` first, then the items
(``select_for_update``), always inside ``transaction.atomic()``. Errors are
``RegistrationError`` codes (``not_accepted``/``stale`` are 409 in the
management API); validation problems come as
``RegistrationError("invalid", fields={field: [code]})``.
"""
import math
import re
from datetime import date as date_cls
from datetime import time

from django.db import transaction
from django.db.models import Count, Prefetch, Q
from django.utils import timezone

from events.schedule import event_day_bounds
from program.engine import conflicts, suggest
from program.engine.model import Person, PlanDay, PlanItem, normalize_name
from program.models import Contributor, Item
from program.placement import change_snapshot, mark_changed, placement_key
from program.services import text_in
from registrations.models import TimelineEntry
from registrations.services import RegistrationError, _add_timeline, lock_event

ENDED = {"cancelled", "rejected"}
NOTIFIABLE = ("confirmed", "waitlisted")
SNAP_CHOICES = (5, 10, 15)
TIME_RE = re.compile(r"^(\d{2}):(\d{2})$")


# --- Reading -----------------------------------------------------------------


def _minutes(t):
    return t.hour * 60 + t.minute


def _hhmm(minutes):
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def plan_days(event):
    """The event's days in local time; ``end`` = start + duration (minutes).

    ``end`` may exceed 24*60 for a day running past midnight."""
    days = []
    for start, end in event_day_bounds(event):
        local = timezone.localtime(start).replace(second=0, microsecond=0)
        duration = math.ceil((end - local).total_seconds() / 60)
        begin = _minutes(local)
        days.append(PlanDay(date=local.date(), start=begin, end=begin + duration))
    return days


def plan_items(event):
    """Accepted items with everything ``to_engine``/``plan_item_entry`` read."""
    return (
        Item.objects.filter(event=event, status=Item.Status.ACCEPTED)
        .select_related("submitted_by")
        .prefetch_related(
            Prefetch(
                "contributors",
                queryset=Contributor.objects.select_related("registration").order_by(
                    "position", "id"
                ),
            )
        )
        .order_by("id")
    )


def to_engine(item):
    people = []
    seen = set()
    ended = item.submitted_by is not None and item.submitted_by.status in ENDED
    for c in item.contributors.all():
        if c.registration_id is not None:
            key = f"r:{c.registration_id}"
            if c.registration.status in ENDED:
                ended = True
        else:
            key = f"n:{normalize_name(c.name)}"
        if key not in seen:
            seen.add(key)
            people.append(Person(key=key, name=c.name))
    return PlanItem(
        id=item.pk,
        kind=item.kind,
        date=item.date,
        start=_minutes(item.start_time) if item.start_time else None,
        duration=item.duration_minutes,
        room=item.room_id,
        plenary=item.plenary,
        track=item.track_id,
        people=tuple(people),
        registration_ended=ended,
    )


def plan_item_entry(item):
    return {
        "id": item.pk,
        "kind": item.kind,
        "title_de": item.title_de or "",
        "title_en": item.title_en or "",
        "duration_minutes": item.duration_minutes,
        "track": item.track_id,
        "date": item.date.isoformat() if item.date else None,
        "start_time": item.start_time.strftime("%H:%M") if item.start_time else None,
        "room": item.room_id,
        "plenary": item.plenary,
        "version": item.version,
        "changed_at": item.changed_at,
        "contributors": [
            {"name": c.name, "affiliation": c.affiliation} for c in item.contributors.all()
        ],
    }


def warning_entry(warning):
    entry = {"code": warning.code, "items": list(warning.items)}
    if warning.person is not None:
        entry["person"] = warning.person
    return entry


def room_entry(room):
    """Same shape as ``manage.serializers.program.RoomSerializer``."""
    return {
        "id": room.pk,
        "name_de": room.name_de or "",
        "name_en": room.name_en or "",
        "position": room.position,
    }


def track_entry(track):
    """Same shape as ``manage.serializers.program.TrackSerializer``."""
    return {
        "id": track.pk,
        "name_de": track.name_de or "",
        "name_en": track.name_en or "",
        "color": track.color,
        "position": track.position,
    }


def pending_schedule_notifications(event, *, lock=False):
    """Accepted, placed items whose submitter (active) has already been told
    the decision but not the current placement yet.

    A schedule mail never precedes the (reversible) acceptance mail, so items
    whose decision has not been communicated do not count."""
    qs = Item.objects.filter(
        event=event,
        status=Item.Status.ACCEPTED,
        submitted_by__isnull=False,
        submitted_by__status__in=NOTIFIABLE,
        decision_notified_at__isnull=False,
    ).select_related("submitted_by", "room")
    if lock:
        qs = qs.select_for_update(of=("self",))
    return [
        i for i in qs.order_by("id") if i.is_placed and placement_key(i) != i.notified_placement
    ]


def plan_payload(event):
    days = plan_days(event)
    items = list(plan_items(event))
    warnings = conflicts.check(days, [to_engine(i) for i in items])
    return {
        "days": [
            {"date": d.date.isoformat(), "start": _hhmm(d.start), "end": _hhmm(d.end)}
            for d in days
        ],
        "snap_minutes": event.program_snap_minutes,
        "published": event.program_published,
        "rooms": [room_entry(r) for r in event.rooms.order_by("position", "id")],
        "tracks": [track_entry(t) for t in event.tracks.order_by("position", "id")],
        "items": [plan_item_entry(i) for i in items],
        "warnings": [warning_entry(w) for w in warnings],
        "pending_schedule_notifications": len(pending_schedule_notifications(event)),
    }


# --- Writing -----------------------------------------------------------------


def _is_empty(value):
    return value is None or value == ""


def validate_placement(event, item, *, date, start_time, room_id, plenary):
    """Cleaned ``{date, start_time, room, plenary}`` or ``RegistrationError``.

    All four empty means "take out of the plan" (valid). For a break,
    ``plenary=True`` with the other three empty also counts as empty."""
    is_break = item.kind == Item.Kind.BREAK
    if (
        _is_empty(date)
        and _is_empty(start_time)
        and _is_empty(room_id)
        and (plenary is None or plenary is False or (is_break and plenary is True))
    ):
        return {"date": None, "start_time": None, "room": None, "plenary": is_break}

    errors = {}
    day = None
    if isinstance(date, str):
        try:
            day = date_cls.fromisoformat(date)
        except ValueError:
            day = None
    if day is None or len(date) != 10 or day not in {d.date for d in plan_days(event)}:
        errors["date"] = ["not_a_day"]

    start = None
    match = TIME_RE.match(start_time) if isinstance(start_time, str) else None
    if match:
        hour, minute = int(match.group(1)), int(match.group(2))
        if hour < 24 and minute < 60 and (hour * 60 + minute) % event.program_snap_minutes == 0:
            start = time(hour, minute)
    if start is None:
        errors["start_time"] = ["off_grid"]

    room = None
    if not _is_empty(room_id):
        if isinstance(room_id, int) and not isinstance(room_id, bool):
            room = event.rooms.filter(pk=room_id).first()
        if room is None:
            errors["room"] = ["invalid"]

    if plenary is not None and not isinstance(plenary, bool):
        errors["plenary"] = ["invalid"]
    elif is_break:
        if plenary is not True or not _is_empty(room_id):
            errors["plenary"] = ["break_is_plenary"]
    elif bool(plenary) == (not _is_empty(room_id)):
        errors["plenary"] = ["room_xor_plenary"]

    if errors:
        raise RegistrationError("invalid", fields=errors)
    return {"date": day, "start_time": start, "room": room, "plenary": bool(plenary)}


def lock_item(event, item_id):
    """Lock and return the item; the caller already holds ``lock_event``."""
    try:
        return Item.objects.select_for_update().get(pk=item_id, event=event)
    except (Item.DoesNotExist, ValueError, TypeError):
        raise RegistrationError("not_found") from None


def check_version(item, version):
    if isinstance(version, bool) or not isinstance(version, int) or version != item.version:
        raise RegistrationError("stale")


PLACEMENT_FIELDS = ["date", "start_time", "room", "plenary"]


def store_placement(event, item, clean, *, now):
    """Write a cleaned placement on a locked item, bump ``version``."""
    before = change_snapshot(item)
    for name in PLACEMENT_FIELDS:
        setattr(item, name, clean[name])
    item.version += 1
    mark_changed(item, before, published=event.program_published, now=now)
    item.save(update_fields=[*PLACEMENT_FIELDS, "version", "changed_at", "updated_at"])


def place(event, item_id, *, version, date, start_time, room_id, plenary, now=None):
    """Place (or, with all values empty, unplace) one item.

    Checks under lock, in order: ``not_accepted``, ``stale``, validation."""
    now = now or timezone.now()
    with transaction.atomic():
        event = lock_event(event.pk)
        item = lock_item(event, item_id)
        if item.status != Item.Status.ACCEPTED:
            raise RegistrationError("not_accepted")
        check_version(item, version)
        clean = validate_placement(
            event, item, date=date, start_time=start_time, room_id=room_id, plenary=plenary
        )
        store_placement(event, item, clean, now=now)


def suggestion(event):
    """Read-only proposal for the accepted, unplaced sessions (breaks excluded)."""
    items = list(plan_items(event))
    rooms = list(event.rooms.order_by("position", "id").values_list("pk", flat=True))
    placed = [to_engine(i) for i in items if i.is_placed]
    pending = [to_engine(i) for i in items if not i.is_placed and i.kind != Item.Kind.BREAK]
    result = suggest.suggest(plan_days(event), rooms, placed, pending, event.program_snap_minutes)
    versions = {i.pk: i.version for i in items}
    return {
        "placements": [
            {
                "id": p.id,
                "version": versions[p.id],
                "date": p.date.isoformat(),
                "start_time": _hhmm(p.start),
                "room": p.room,
            }
            for p in result.placements
        ],
        "unplaced": list(result.unplaced),
    }


def apply_placements(event, placements, now=None):
    """Store all entries or none: the first error aborts the transaction."""
    now = now or timezone.now()
    entries = placements if isinstance(placements, list) else []
    ids = [e.get("id") if isinstance(e, dict) else None for e in entries]
    if (
        not entries
        or any(isinstance(i, bool) or not isinstance(i, int) for i in ids)
        or len(set(ids)) != len(ids)
    ):
        raise RegistrationError("invalid", fields={"placements": ["invalid"]})
    by_id = dict(zip(ids, entries, strict=True))
    with transaction.atomic():
        event = lock_event(event.pk)
        locked = {i: lock_item(event, i) for i in sorted(by_id)}
        for item_id in ids:
            item, entry = locked[item_id], by_id[item_id]
            if item.status != Item.Status.ACCEPTED:
                raise RegistrationError("not_accepted")
            check_version(item, entry.get("version"))
            clean = validate_placement(
                event,
                item,
                date=entry.get("date"),
                start_time=entry.get("start_time"),
                room_id=entry.get("room"),
                plenary=False,
            )
            store_placement(event, item, clean, now=now)


def set_published(event, value):
    """Publish or withdraw the program; does not touch ``changed_at``."""
    if not isinstance(value, bool):
        raise RegistrationError("invalid", fields={"published": ["invalid"]})
    with transaction.atomic():
        locked = lock_event(event.pk)
        locked.program_published = value
        locked.save(update_fields=["program_published"])


def set_snap_minutes(event, value):
    if isinstance(value, bool) or value not in SNAP_CHOICES:
        raise RegistrationError("invalid", fields={"snap_minutes": ["invalid"]})
    type(event).objects.filter(pk=event.pk).update(program_snap_minutes=value)
    event.program_snap_minutes = value


def placed_by_date(event_ids):
    """``{event_id: {"YYYY-MM-DD": number of placed items}}``."""
    rows = (
        Item.objects.filter(
            event_id__in=list(event_ids),
            status=Item.Status.ACCEPTED,
            date__isnull=False,
            start_time__isnull=False,
        )
        .filter(Q(room__isnull=False) | Q(plenary=True))
        .values("event_id", "date")
        .annotate(n=Count("id"))
        .order_by("event_id", "date")
    )
    result = {}
    for row in rows:
        result.setdefault(row["event_id"], {})[row["date"].isoformat()] = row["n"]
    return result


def notify_schedule(event, *, actor, now=None):
    """Tell submitters their placement: one timeline entry (and mail) per item.

    Locks the event first, then the items. Setting ``notified_placement``
    does not bump ``version``. Returns the number of entries written."""
    now = now or timezone.now()
    count = 0
    with transaction.atomic():
        lock_event(event.pk)
        for item in pending_schedule_notifications(event, lock=True):
            registration = item.submitted_by
            lang = registration.language
            other = "en" if lang == "de" else "de"
            end = _minutes(item.start_time) + item.duration_minutes
            room = ""
            if item.room is not None:
                room = (
                    getattr(item.room, f"name_{lang}", "")
                    or getattr(item.room, f"name_{other}", "")
                    or ""
                )
            _add_timeline(
                registration,
                TimelineEntry.Kind.CONTRIBUTION_SCHEDULED,
                {
                    "item": item.pk,
                    "title": text_in(item, "title", lang),
                    "date": item.date.isoformat(),
                    "start": item.start_time.strftime("%H:%M"),
                    "end": _hhmm(end % (24 * 60)),
                    "room": room,
                    "plenary": item.plenary,
                },
                now,
                actor=actor,
            )
            item.notified_placement = placement_key(item)
            item.save(update_fields=["notified_placement", "updated_at"])
            count += 1
    return count
