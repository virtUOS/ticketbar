# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Serializers of the public registration API.

Output is built for the active language (modeltranslation picks the
translated field), so callers render inside ``translation.override`` when a
specific language is requested.
"""
from django.utils import timezone, translation
from rest_framework import serializers

from events.models import Event, Quota
from events.schedule import event_day_bounds
from mailing.calendar_links import links_for
from registrations.engine.allocation import is_open
from registrations.engine.status import ACTIVE, CONFIRMED, WAITLISTED
from registrations.inquiries import asked_question_ids
from registrations.messages import visible_messages
from registrations.models import Registration, split_name
from registrations.queries import waitlist_position
from registrations.services import quota_states

LANGUAGES = tuple(Registration.Language.values)


class RegistrationInputSerializer(serializers.Serializer):
    """Type and length checks before ``services.register`` validates content."""

    # CharField trims whitespace; blank is rejected unless allowed.
    title = serializers.CharField(max_length=50, allow_blank=True, default="")
    first_name = serializers.CharField(max_length=70, required=False)
    last_name = serializers.CharField(max_length=70, required=False)
    # Legacy body of pages opened before the name fields existed.
    name = serializers.CharField(max_length=200, required=False)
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

    def validate(self, attrs):
        legacy = attrs.pop("name", None)
        if legacy is not None and "first_name" not in attrs and "last_name" not in attrs:
            attrs["first_name"], attrs["last_name"] = split_name(legacy)
            if len(attrs["first_name"]) > 70 or len(attrs["last_name"]) > 70:
                raise serializers.ValidationError(
                    {"name": [serializers.ErrorDetail("too long", code="max_length")]}
                )
        missing = {
            field: [serializers.ErrorDetail("required", code="required")]
            for field in ("first_name", "last_name")
            if field not in attrs
        }
        if missing:
            raise serializers.ValidationError(missing)
        return attrs


class AnswerInputSerializer(serializers.Serializer):
    """Body of the answer endpoint; the value's content is checked by the service."""

    question_id = serializers.IntegerField(min_value=1, max_value=2**31 - 1)
    value = serializers.JSONField(allow_null=True)


def error_codes(errors):
    """DRF ``serializer.errors`` as ``{field: [code, ...]}``; blank counts as required."""
    return {
        field: ["required" if e.code in ("blank", "null") else e.code for e in details]
        for field, details in errors.items()
    }


def quota_state(state, now):
    """Public state of a quota without revealing seat numbers."""
    if state.opens_at is not None and now < state.opens_at:
        return "not_yet"
    if not is_open(state, now):
        return "over"
    if state.seats - state.held > 0:
        return "open"
    return "waitlist" if state.when_full == Quota.WhenFull.WAITLIST else "full"


def event_state(event, quota_infos, now):
    """Public ``(state, opens_at)`` of an event: open|waitlist|full|closed|not_yet.

    ``quota_infos`` are ``(quota_state, quota opens_at)`` of its public quotas.
    ``opens_at`` is only set for ``not_yet``: the event's own window start if
    it lies ahead, else the earliest opening of its public quotas.
    """
    if event.status != Event.Status.PUBLISHED or event.locked_by_admin:
        return "closed", None
    if (
        event.registration_closes_at and now >= event.registration_closes_at
    ) or now >= event.starts_at:
        return "closed", None
    if event.registration_opens_at and now < event.registration_opens_at:
        return "not_yet", event.registration_opens_at
    names = {n for n, _ in quota_infos}
    for state in ("open", "waitlist", "full"):
        if state in names:
            return state, None
    if "not_yet" in names:
        return "not_yet", min(o for n, o in quota_infos if n == "not_yet")
    return "closed", None


def _iso(value):
    return serializers.DateTimeField().to_representation(value) if value else None


def _public_quota_states(event, now):
    """``(general, uni)``: ``(name, state, opens_at)`` of the code-free quotas, split
    into the general ones and the uni-only ones."""
    names = dict(event.quotas.values_list("id", "name"))
    general, uni = [], []
    for s in quota_states(event, lock=False):
        if s.access == Quota.Access.PUBLIC:
            (uni if s.uni_only else general).append(
                (names[s.id], quota_state(s, now), s.opens_at)
            )
    return general, uni


def _event_states(event, now):
    """``(general quota triples, state, opens_at, uni_state)`` of the public offer."""
    general, uni = _public_quota_states(event, now)
    state, opens_at = event_state(event, [(st, o) for _, st, o in general], now)
    uni_state, _ = event_state(event, [(st, o) for _, st, o in uni], now)
    return general, state, opens_at, uni_state


def _days(event):
    dt = serializers.DateTimeField()
    return [
        {"starts_at": dt.to_representation(s), "ends_at": dt.to_representation(e)}
        for s, e in event_day_bounds(event)
    ]


def _organizer(event):
    return {"slug": event.organizer.slug, "name": event.organizer.name}


def public_event_list_item(event, now):
    _, state, opens_at, uni_state = _event_states(event, now)
    return {
        "slug": event.slug,
        "title": event.title,
        "summary": event.summary,
        "starts_at": serializers.DateTimeField().to_representation(event.starts_at),
        "ends_at": serializers.DateTimeField().to_representation(event.ends_at),
        "days": _days(event),
        "location_line": event.location_line(),
        "registration_open": event.is_open_for_registration(now),
        "state": state,
        "uni_state": uni_state,
        "opens_at": _iso(opens_at),
    }


def _venue_fields(event):
    venue = event.venue if event.venue_id else None
    return {
        "location_line": event.location_line(),
        "directions": venue.directions if venue else "",
        "accessibility": venue.accessibility if venue else "",
        "map_url": venue.map_url if venue else "",
    }


def uni_quotas_for(event, claims, now):
    """University-only quotas without a code whose rule ``claims`` meet, with their public state.

    The claims themselves are never part of the answer.
    """
    quotas = {
        q.id: q
        for q in event.quotas.filter(uni_only=True, access=Quota.Access.PUBLIC)
        if q.uni_rule_matches(claims)
    }
    return [
        {"name": quotas[s.id].name, "state": quota_state(s, now)}
        for s in quota_states(event, lock=False)
        if s.id in quotas
    ]


def public_event(event, now=None):
    """Event data for the public registration page."""
    from program.public import public_pages  # local: program.public imports the api
    from program.visibility import has_public_program

    now = now or timezone.now()
    states, state, opens_at, uni_state = _event_states(event, now)
    quotas = [{"name": n, "state": st} for n, st, _ in states]
    return {
        "slug": event.slug,
        "organizer": _organizer(event),
        "title": event.title,
        "summary": event.summary,
        "description": event.description,
        "starts_at": serializers.DateTimeField().to_representation(event.starts_at),
        "ends_at": serializers.DateTimeField().to_representation(event.ends_at),
        "days": _days(event),
        **_venue_fields(event),
        "contact_email": event.effective_contact_email(),
        "max_companions": event.max_companions,
        "require_email_verification": event.require_email_verification,
        "registration_open": event.is_open_for_registration(now),
        "state": state,
        "uni_state": uni_state,
        "opens_at": _iso(opens_at),
        "questions": [
            {
                "id": q.id,
                "label": q.label,
                "kind": q.kind,
                "options": q.options,
                "option_labels": q.option_labels(_active_language()),
                "hint": q.hint or "",
                "required": q.required,
                "allow_other": q.allow_other,
            }
            for q in event.questions.all()
            if q.in_form
        ],
        "quotas": quotas,
        "pages": public_pages(event),
        "program": has_public_program(event),
    }


def _active_language():
    """The active request language, normalised to a supported one ("de" fallback)."""
    lang = (translation.get_language() or "").split("-")[0].lower()
    return lang if lang in LANGUAGES else "de"


def _answer_value(question, value, lang):
    """Stored answer shown in ``lang``; stale values stay as stored."""
    if question.kind == "choice" and isinstance(value, str):
        return question.option_label(value, lang)
    if question.kind == "multi" and isinstance(value, list):
        return [question.option_label(v, lang) for v in value]
    return value


def _labeled_answers(registration):
    """Answers with their question labels (active language), in question order."""
    answers = registration.answers or {}
    lang = _active_language()
    return [
        {
            "question_id": q.id,
            "label": q.label,
            "value": _answer_value(q, answers[str(q.id)], lang),
        }
        for q in registration.event.questions.all()
        if str(q.id) in answers
    ]


def _my_questions(registration):
    """Questions visible to this person (in the form or asked), in question order."""
    asked = asked_question_ids(registration)
    answers = registration.answers or {}
    lang = _active_language()
    return [
        {
            "id": q.id,
            "label": q.label,
            "kind": q.kind,
            "options": q.options,
            "option_labels": q.option_labels(lang),
            "hint": q.hint or "",
            "required": q.required,
            "allow_other": q.allow_other,
            "answer": answers.get(str(q.id)),
            "open": q.id in asked and str(q.id) not in answers,
        }
        for q in registration.event.questions.all()
        if q.in_form or q.id in asked
    ]


def _messages(registration, dt):
    """Visible messages in the registration's language, newest first (no author)."""
    out = []
    for m in visible_messages(registration):
        subject, body = m.text(registration.language)
        out.append(
            {
                "id": m.pk,
                "subject": subject,
                "body": body,
                "created_at": dt.to_representation(m.created_at),
            }
        )
    return out


def has_confirmed_seat(registration):
    """Confirmed seat whose email is verified (if the event demands it)."""
    unverified = (
        registration.event.require_email_verification
        and registration.email_verified_at is None
    )
    return registration.status == CONFIRMED and not unverified


def my_registration(registration, now=None):
    """The participant's "My registration" view.

    Never includes the token as a field; only ``calendar_links`` carry it,
    inside the "My registration" link in the calendar entry's description
    (the participant already holds it, as the page is opened with it).
    """
    from program.public import (  # local: avoids an import cycle
        participant_pages,
        submissions_payload,
    )

    now = now or timezone.now()
    event = registration.event
    dt = serializers.DateTimeField()
    status = registration.status
    unverified = event.require_email_verification and registration.email_verified_at is None
    confirmed = has_confirmed_seat(registration)
    return {
        "status": status,
        "email_unverified": unverified,
        "waitlist_position": (
            waitlist_position(registration) if status == WAITLISTED else None
        ),
        "can_cancel": status in ACTIVE and now < event.starts_at,
        "can_answer": status in ACTIVE and now < event.starts_at,
        "questions": _my_questions(registration),
        "attendance": {
            "due_at": _iso(registration.attendance_due_at),
            "confirmed_at": _iso(registration.attendance_confirmed_at),
            "can_confirm": (
                confirmed
                and now < event.starts_at
                and registration.attendance_confirmed_at is None
                and registration.attendance_due_at is not None
            ),
        },
        "calendar_links": links_for(registration) if confirmed else [],
        "pages": participant_pages(registration),
        "submissions": submissions_payload(registration, now),
        "name": registration.name,
        "email": registration.email,
        "companions": registration.companions,
        "companion_names": registration.companion_names,
        "answers": _labeled_answers(registration),
        "language": registration.language,
        "messages": _messages(registration, dt),
        "event": {
            "slug": event.slug,
            "title": event.title,
            "summary": event.summary,
            "starts_at": dt.to_representation(event.starts_at),
            "ends_at": dt.to_representation(event.ends_at),
            "days": _days(event),
            **_venue_fields(event),
            # Only for a confirmed, verified registration.
            "online_url": event.online_url if confirmed else "",
            "contact_email": event.effective_contact_email(),
        },
    }


PUBLIC_EVENT_STATUSES = (Event.Status.PUBLISHED, Event.Status.PAUSED)
