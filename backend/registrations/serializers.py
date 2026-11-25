# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Serializers of the public registration API.

Output is built for the active language (modeltranslation picks the
translated field), so callers render inside ``translation.override`` when a
specific language is requested.
"""
from django.utils import timezone
from rest_framework import serializers

from events.models import Event, Quota
from registrations.engine.allocation import is_open
from registrations.engine.status import ACTIVE, WAITLISTED
from registrations.models import Registration
from registrations.queries import waitlist_position
from registrations.services import quota_states

LANGUAGES = tuple(Registration.Language.values)


class RegistrationInputSerializer(serializers.Serializer):
    """Type and length checks before ``services.register`` validates content."""

    name = serializers.CharField(max_length=200)  # trims whitespace, no blank
    email = serializers.EmailField(max_length=254)
    companions = serializers.IntegerField(min_value=0, max_value=1000, default=0)
    companion_names = serializers.CharField(
        max_length=1000, allow_blank=True, default="", trim_whitespace=False
    )
    answers = serializers.DictField(default=dict)
    language = serializers.ChoiceField(choices=LANGUAGES, required=False)
    code = serializers.CharField(
        max_length=32, allow_blank=True, required=False, default=""
    )
    # Honeypot: real users never see or fill it.
    website = serializers.CharField(allow_blank=True, required=False, default="")


def quota_state(state, now):
    """Public state of a quota without revealing seat numbers."""
    if state.opens_at is not None and now < state.opens_at:
        return "not_yet"
    if not is_open(state, now):
        return "over"
    if state.seats - state.held > 0:
        return "open"
    return "waitlist" if state.when_full == Quota.WhenFull.WAITLIST else "full"


def event_state(event, quota_state_names, now):
    """Public state of an event: open|waitlist|full|closed|not_yet.

    ``quota_state_names`` are the quota_state() values of its public quotas.
    """
    if not event.is_open_for_registration(now):
        return "closed"
    names = set(quota_state_names)
    for state in ("open", "waitlist", "full", "not_yet"):
        if state in names:
            return state
    return "closed"


def _public_quota_states(event, now):
    names = dict(event.quotas.values_list("id", "name"))
    return [
        (names[s.id], quota_state(s, now))
        for s in quota_states(event, lock=False)
        if s.access == Quota.Access.PUBLIC
    ]


def _organizer(event):
    return {"slug": event.organizer.slug, "name": event.organizer.name}


def public_event_list_item(event, now):
    states = _public_quota_states(event, now)
    return {
        "slug": event.slug,
        "title": event.title,
        "summary": event.summary,
        "starts_at": serializers.DateTimeField().to_representation(event.starts_at),
        "ends_at": serializers.DateTimeField().to_representation(event.ends_at),
        "location_line": event.location_line(),
        "registration_open": event.is_open_for_registration(now),
        "state": event_state(event, [s for _, s in states], now),
    }


def _venue_fields(event):
    venue = event.venue if event.venue_id else None
    return {
        "location_line": event.location_line(),
        "directions": venue.directions if venue else "",
        "accessibility": venue.accessibility if venue else "",
        "map_url": venue.map_url if venue else "",
    }


def public_event(event, now=None):
    """Event data for the public registration page."""
    now = now or timezone.now()
    states = _public_quota_states(event, now)
    quotas = [{"name": n, "state": s} for n, s in states]
    return {
        "slug": event.slug,
        "organizer": _organizer(event),
        "title": event.title,
        "summary": event.summary,
        "description": event.description,
        "starts_at": serializers.DateTimeField().to_representation(event.starts_at),
        "ends_at": serializers.DateTimeField().to_representation(event.ends_at),
        **_venue_fields(event),
        "contact_email": event.effective_contact_email(),
        "max_companions": event.max_companions,
        "require_email_verification": event.require_email_verification,
        "registration_open": event.is_open_for_registration(now),
        "state": event_state(event, [s for _, s in states], now),
        "questions": [
            {
                "id": q.id,
                "label": q.label,
                "kind": q.kind,
                "options": q.options,
                "required": q.required,
            }
            for q in event.questions.all()
        ],
        "quotas": quotas,
    }


def my_registration(registration, now=None):
    """The participant's "My registration" view (never includes the token)."""
    now = now or timezone.now()
    event = registration.event
    dt = serializers.DateTimeField()
    status = registration.status
    return {
        "status": status,
        "email_unverified": event.require_email_verification
        and registration.email_verified_at is None,
        "waitlist_position": (
            waitlist_position(registration) if status == WAITLISTED else None
        ),
        "can_cancel": status in ACTIVE and now < event.starts_at,
        "name": registration.name,
        "email": registration.email,
        "companions": registration.companions,
        "companion_names": registration.companion_names,
        "answers": registration.answers,
        "language": registration.language,
        "event": {
            "slug": event.slug,
            "title": event.title,
            "summary": event.summary,
            "starts_at": dt.to_representation(event.starts_at),
            "ends_at": dt.to_representation(event.ends_at),
            **_venue_fields(event),
            "online_url": event.online_url,
            "contact_email": event.effective_contact_email(),
        },
    }


PUBLIC_EVENT_STATUSES = (Event.Status.PUBLISHED, Event.Status.PAUSED)
