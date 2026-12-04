# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Contribution submissions by participants.

All writes lock the registration row (``select_for_update``) so the
per-person ``submission_limit`` cannot be exceeded by parallel requests.
Errors are ``RegistrationError`` codes; validation problems come as
``RegistrationError("invalid", fields={field: [code]})``.
"""
from django.db import transaction
from django.utils import timezone

from program.models import Contributor, Item
from registrations.engine.status import ACTIVE, CONFIRMED, WAITLISTED
from registrations.models import Registration, TimelineEntry
from registrations.serializers import PUBLIC_EVENT_STATUSES
from registrations.services import RegistrationError, _add_timeline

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
    item.contributors.all().delete()
    rows = [
        Contributor(
            item=item,
            position=0,
            name=registration.name,
            affiliation=clean["affiliation"],
            registration=registration,
        )
    ]
    rows += [
        Contributor(
            item=item, position=i, name=p["name"], affiliation=p["affiliation"]
        )
        for i, p in enumerate(clean["contributors"], start=1)
    ]
    Contributor.objects.bulk_create(rows)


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

    Locks the item row (same order as ``notify_decisions``: items only), so a
    decision can never slip in between notification and ``decision_notified_at``.
    """
    now = now or timezone.now()
    if not isinstance(decision, str) or decision not in DECISIONS:
        raise RegistrationError("invalid", fields={"decision": ["invalid"]})
    with transaction.atomic():
        item = Item.objects.select_for_update().get(pk=item.pk)
        if item.submitted_by_id is None or item.status == Item.Status.WITHDRAWN:
            raise RegistrationError("not_editable")
        if item.decision_notified_at is not None:
            raise RegistrationError("decision_notified")
        item.status = DECISIONS[decision]
        item.decided_at = None if decision == "submitted" else now
        item.save(update_fields=["status", "decided_at", "updated_at"])
    return item


def pending_notifications(event):
    """Contributions whose decision has not been communicated yet."""
    return Item.objects.filter(
        event=event,
        status__in=[Item.Status.ACCEPTED, Item.Status.REJECTED],
        submitted_by__isnull=False,
        decision_notified_at__isnull=True,
    )


def _title_in(item, language):
    return getattr(item, f"title_{language}", "") or item.title_de or item.title_en


def notify_decisions(event, *, note_by_lang, actor, now=None):
    """Write one timeline entry per decided, not yet notified contribution."""
    now = now or timezone.now()
    count = 0
    with transaction.atomic():
        items = list(
            pending_notifications(event)
            .select_for_update(of=("self",))
            .select_related("submitted_by")
            .order_by("id")
        )
        for item in items:
            registration = item.submitted_by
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
                    "title": _title_in(item, registration.language),
                    "note": note_by_lang.get(registration.language, ""),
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
