# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Registrations as the team sees them: raw status, the frontend renders labels."""
from manage.serializers.organizers import display_name
from registrations.models import Message


def email_unverified(registration):
    return (
        registration.event.require_email_verification
        and registration.email_verified_at is None
    )


def list_entry(registration, positions):
    """``positions``: ``registrations.queries.waitlist_positions`` of the page."""
    return {
        "id": registration.pk,
        "name": registration.name,
        "email": registration.email,
        "status": registration.status,
        "email_unverified": email_unverified(registration),
        "quota": {"id": registration.quota_id, "name": registration.quota.name},
        "companions": registration.companions,
        "created_at": registration.created_at,
        "waitlist_position": positions.get(registration.pk),
        "attendance_due_at": registration.attendance_due_at,
        "attendance_confirmed_at": registration.attendance_confirmed_at,
    }


def message_subjects(entries):
    """German subjects of the messages the entries refer to, in one query."""
    ids = {
        e.data["message_id"]
        for e in entries
        if e.kind == "message" and isinstance(e.data, dict) and isinstance(e.data.get("message_id"), int)
    }
    return dict(Message.objects.filter(pk__in=ids).values_list("pk", "subject_de")) if ids else {}


def timeline_entry(entry, subjects=None):
    """``subjects``: ``message_subjects`` of the timeline (avoids a query per entry)."""
    data = entry.data
    if entry.kind == "message":
        data = {**(data or {}), "subject": (subjects or {}).get((data or {}).get("message_id"), "")}
    return {
        "kind": entry.kind,
        "data": data,
        "actor_name": display_name(entry.actor) if entry.actor is not None else None,
        "created_at": entry.created_at,
    }


def detail_entry(registration, questions, positions):
    """``questions``: the event's current questions; labels follow the active
    language. Answers to deleted questions are left out."""
    answers = registration.answers or {}
    timeline = list(registration.timeline.select_related("actor").order_by("created_at", "id"))
    subjects = message_subjects(timeline)
    return {
        **list_entry(registration, positions),
        "companion_names": registration.companion_names,
        "language": registration.language,
        "status_changed_at": registration.status_changed_at,
        "email_verified_at": registration.email_verified_at,
        "answers": [
            {"question_id": q.pk, "label": q.label, "value": answers.get(str(q.pk))}
            for q in questions
        ],
        "timeline": [timeline_entry(e, subjects) for e in timeline],
    }
