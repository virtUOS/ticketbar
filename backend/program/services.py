# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Contribution submissions by participants.

All writes lock rows in the global order event, registration, item
(``select_for_update``), the same order as the seat logic. The registration
lock keeps the per-person ``submission_limit`` from being exceeded by
parallel requests; the event lock serializes participant edits with the
team's decisions and notifications.
Errors are ``RegistrationError`` codes; validation problems come as
``RegistrationError("invalid", fields={field: [code]})``.
"""
from django.db import transaction
from django.utils import timezone

from program.models import Contributor, Item
from program.placement import unplace
from registrations.engine.status import ACTIVE, CONFIRMED, WAITLISTED
from registrations.models import Registration, TimelineEntry
from registrations.serializers import PUBLIC_EVENT_STATUSES
from registrations.services import RegistrationError, _add_timeline, lock_event

TITLE_MAX = 200
ABSTRACT_MAX = 3000
NAME_MAX = 200
AFFILIATION_MAX = 200
MAX_CONTRIBUTORS = 10

ELIGIBLE = {CONFIRMED, WAITLISTED}


def event_is_public(event):
    """Same visibility rule as ``_public_events()`` (status and admin lock)."""
    return event.status in PUBLIC_EVENT_STATUSES and not event.locked_by_admin


def _window_open(event, now):
    if not event.submissions_enabled or not event_is_public(event):
        return False
    if event.submissions_open_at and now < event.submissions_open_at:
        return False
    if event.submissions_close_at and now >= event.submissions_close_at:
        return False
    return True


def _eligible(registration):
    if registration.status not in ELIGIBLE:
        return False
    event = registration.event
    return not (
        event.require_email_verification and registration.email_verified_at is None
    )


def _closed_or_ineligible(registration, now):
    if not _window_open(registration.event, now):
        return "submissions_closed"
    if not _eligible(registration):
        return "not_eligible"
    return None


def may_submit(registration, now=None):
    """None if ``registration`` may submit now, otherwise the first reason."""
    now = now or timezone.now()
    code = _closed_or_ineligible(registration, now)
    if code:
        return code
    limit = registration.event.submission_limit
    if limit is not None:
        count = Item.objects.filter(submitted_by=registration).exclude(
            status=Item.Status.WITHDRAWN
        ).count()
        if count >= limit:
            return "submission_limit"
    return None


def _text(value, field, errors, *, max_length, required):
    if value is None:
        value = ""
    if not isinstance(value, str):
        errors[field] = ["invalid"]
        return ""
    value = value.strip()
    if required and not value:
        errors[field] = ["required"]
    elif len(value) > max_length:
        errors[field] = ["max_length"]
    return value


def _contributors(value, errors, limit=MAX_CONTRIBUTORS):
    if value is None:
        return []
    if not isinstance(value, list):
        errors["contributors"] = ["invalid"]
        return []
    if len(value) > limit:
        errors["contributors"] = ["too_many"]
        return []
    people = []
    for entry in value:
        if not isinstance(entry, dict):
            errors["contributors"] = ["invalid"]
            return []
        local = {}
        name = _text(
            entry.get("name"), "name", local, max_length=NAME_MAX, required=True
        )
        affiliation = _text(
            entry.get("affiliation"),
            "affiliation",
            local,
            max_length=AFFILIATION_MAX,
            required=False,
        )
        if local:
            errors["contributors"] = local.get("name") or local["affiliation"]
            return []
        people.append({"name": name, "affiliation": affiliation})
    return people


def _validate(event, data):
    """Return cleaned values or raise ``RegistrationError("invalid", ...)``."""
    errors = {}
    title = _text(
        data.get("title"), "title", errors, max_length=TITLE_MAX, required=True
    )
    abstract = _text(
        data.get("abstract"),
        "abstract",
        errors,
        max_length=ABSTRACT_MAX,
        required=False,
    )

    duration = data.get("duration_minutes")
    if duration is None:
        errors["duration_minutes"] = ["required"]
    elif (
        isinstance(duration, bool)
        or not isinstance(duration, int)
        or duration not in (event.submission_durations or [])
    ):
        errors["duration_minutes"] = ["invalid"]

    track = None
    track_id = data.get("track")
    if track_id is not None:
        if isinstance(track_id, bool) or not isinstance(track_id, int):
            errors["track"] = ["invalid"]
        else:
            track = event.tracks.filter(pk=track_id).first()
            if track is None:
                errors["track"] = ["invalid"]

    contributors = _contributors(data.get("contributors"), errors)
    affiliation = _text(
        data.get("affiliation"),
        "affiliation",
        errors,
        max_length=AFFILIATION_MAX,
        required=False,
    )
    if data.get("consent") is not True:
        errors["consent"] = ["consent_required"]

    if errors:
        raise RegistrationError("invalid", fields=errors)
    return {
        "title": title,
        "abstract": abstract,
        "duration_minutes": duration,
        "track": track,
        "contributors": contributors,
        "affiliation": affiliation,
    }


def _lock(registration):
    """Lock the event, then the registration (global lock order)."""
    lock_event(registration.event_id)
    return Registration.objects.select_for_update().get(pk=registration.pk)


def _own_item(registration, item_id):
    try:
        pk = int(item_id) if not isinstance(item_id, bool) else None
    except (TypeError, ValueError):
        pk = None
    item = (
        Item.objects.select_for_update()
        .filter(pk=pk, submitted_by=registration)
        .first()
        if pk is not None
        else None
    )
    if item is None:
        raise RegistrationError("not_found")
    return item


def _set_contributors(item, registration, clean):
    """Replace the contributors with the submitter's own row plus the others.

    The own row is identified by its registration, not by position: it keeps
    the place the team gave it, and is re-added first if the team removed it.
    """
    rows = list(item.contributors.order_by("position", "id"))
    index = next(
        (i for i, c in enumerate(rows) if c.registration_id == registration.id), 0
    )
    people = [
        Contributor(item=item, name=p["name"], affiliation=p["affiliation"])
        for p in clean["contributors"]
    ]
    people.insert(
        min(index, len(people)),
        Contributor(
            item=item,
            name=registration.name,
            affiliation=clean["affiliation"],
            registration=registration,
        ),
    )
    for position, person in enumerate(people):
        person.position = position
    item.contributors.all().delete()
    Contributor.objects.bulk_create(people)


def _apply(item, registration, clean):
    """Store texts in the registration's language only (other one stays empty)."""
    lang = registration.language
    setattr(item, f"title_{lang}", clean["title"])
    setattr(item, f"abstract_{lang}", clean["abstract"])
    item.duration_minutes = clean["duration_minutes"]
    item.track = clean["track"]


def submit(registration, data, now=None):
    """Create a submitted session for ``registration``."""
    now = now or timezone.now()
    with transaction.atomic():
        registration = _lock(registration)
        code = may_submit(registration, now)
        if code:
            raise RegistrationError(code)
        clean = _validate(registration.event, data)
        item = Item(
            event=registration.event,
            kind=Item.Kind.SESSION,
            status=Item.Status.SUBMITTED,
            submitted_by=registration,
            consent_at=now,
        )
        _apply(item, registration, clean)
        item.save()
        _set_contributors(item, registration, clean)
        _add_timeline(
            registration,
            TimelineEntry.Kind.CONTRIBUTION_SUBMITTED,
            {"item": item.id, "title": clean["title"]},
            now,
        )
    return item


def update_submission(registration, item_id, data, now=None):
    """Edit an own, still submitted contribution while the window is open."""
    now = now or timezone.now()
    with transaction.atomic():
        registration = _lock(registration)
        item = _own_item(registration, item_id)
        if item.status != Item.Status.SUBMITTED:
            raise RegistrationError("not_editable")
        code = _closed_or_ineligible(registration, now)
        if code:
            raise RegistrationError(code)
        clean = _validate(registration.event, data)
        _apply(item, registration, clean)
        item.save()
        _set_contributors(item, registration, clean)
    return item


def withdraw(registration, item_id, now=None):
    """Withdraw an own, still submitted contribution (also after the window)."""
    with transaction.atomic():
        registration = _lock(registration)
        item = _own_item(registration, item_id)
        if item.status != Item.Status.SUBMITTED:
            raise RegistrationError("not_editable")
        if registration.status not in ACTIVE:
            raise RegistrationError("not_eligible")
        item.status = Item.Status.WITHDRAWN
        item.save(update_fields=["status", "updated_at"])
    return item


# --- Team side: decisions, notifications, contributors -----------------------

DECISIONS = {
    "accepted": Item.Status.ACCEPTED,
    "rejected": Item.Status.REJECTED,
    "submitted": Item.Status.SUBMITTED,
}
TEAM_MAX_CONTRIBUTORS = 50


def decide(item, decision, *, actor, now=None):
    """Accept, reject or reopen a submitted contribution until it is notified.

    Locks the event, then the item (global order event, registration, item,
    like ``notify_decisions``), so a decision can never slip in between
    notification and ``decision_notified_at``.
    """
    now = now or timezone.now()
    if not isinstance(decision, str) or decision not in DECISIONS:
        raise RegistrationError("invalid", fields={"decision": ["invalid"]})
    with transaction.atomic():
        event = lock_event(item.event_id)
        item = Item.objects.select_for_update().get(pk=item.pk)
        if item.submitted_by_id is None or item.status == Item.Status.WITHDRAWN:
            raise RegistrationError("not_editable")
        if item.decision_notified_at is not None:
            raise RegistrationError("decision_notified")
        leaves_plan = item.status == Item.Status.ACCEPTED and decision != "accepted"
        item.status = DECISIONS[decision]
        item.decided_at = None if decision == "submitted" else now
        fields = ["status", "decided_at", "updated_at"]
        if leaves_plan and (item.date or item.start_time or item.room_id):
            # unplace bumps the version itself (exactly +1 per write).
            unplace(
                Item.objects.filter(pk=item.pk),
                published=event.program_published,
                now=now,
            )
        else:
            item.version += 1
            fields.append("version")
        item.save(update_fields=fields)
        item.refresh_from_db()
    return item


def pending_notifications(event):
    """Contributions whose decision has not been communicated yet."""
    return Item.objects.filter(
        event=event,
        status__in=[Item.Status.ACCEPTED, Item.Status.REJECTED],
        submitted_by__isnull=False,
        decision_notified_at__isnull=True,
    )


def text_in(item, field, language):
    """``field`` (title/abstract) in ``language``, else the other language."""
    return (
        getattr(item, f"{field}_{language}", "")
        or getattr(item, f"{field}_de")
        or getattr(item, f"{field}_en")
        or ""
    )


def notify_decisions(event, *, note_by_lang, actor, now=None):
    """Write one timeline entry per decided, not yet notified contribution.

    Locks the event first (global order), then the items. A missing note in
    the registration's language falls back to the other language.
    """
    now = now or timezone.now()
    count = 0
    with transaction.atomic():
        lock_event(event.pk)
        items = list(
            pending_notifications(event)
            .select_for_update(of=("self",))
            .select_related("submitted_by")
            .order_by("id")
        )
        for item in items:
            registration = item.submitted_by
            lang = registration.language
            other = "en" if lang == "de" else "de"
            kind = (
                TimelineEntry.Kind.CONTRIBUTION_ACCEPTED
                if item.status == Item.Status.ACCEPTED
                else TimelineEntry.Kind.CONTRIBUTION_REJECTED
            )
            _add_timeline(
                registration,
                kind,
                {
                    "item": item.id,
                    "title": text_in(item, "title", lang),
                    "note": note_by_lang.get(lang) or note_by_lang.get(other, ""),
                },
                now,
                actor=actor,
            )
            item.decision_notified_at = now
            item.save(update_fields=["decision_notified_at", "updated_at"])
            count += 1
    return count


def replace_contributors(item, value):
    """Replace all contributors of ``item`` with the team-provided list.

    ``registration`` is kept only for ids that already belong to this item.
    """
    errors = {}
    people = _contributors(value, errors, limit=TEAM_MAX_CONTRIBUTORS)
    if errors:
        raise RegistrationError("invalid", fields=errors)
    linked = {
        c.registration_id
        for c in item.contributors.all()
        if c.registration_id is not None
    }
    rows = []
    for position, (person, entry) in enumerate(zip(people, value or [], strict=True)):
        link = entry.get("registration")
        if not isinstance(link, int) or isinstance(link, bool) or link not in linked:
            link = None
        rows.append(
            Contributor(
                item=item,
                position=position,
                name=person["name"],
                affiliation=person["affiliation"],
                registration_id=link,
            )
        )
    with transaction.atomic():
        item.contributors.all().delete()
        Contributor.objects.bulk_create(rows)
