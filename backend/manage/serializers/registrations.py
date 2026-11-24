# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Registrations as the team sees them: raw status, the frontend renders labels."""
from manage.serializers.organizers import display_name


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
    }


def timeline_entry(entry):
    return {
        "kind": entry.kind,
        "data": entry.data,
        "actor_name": display_name(entry.actor) if entry.actor is not None else None,
        "created_at": entry.created_at,
    }


def detail_entry(registration, questions, positions):
    """``questions``: the event's current questions; labels follow the active
    language. Answers to deleted questions are left out."""
    answers = registration.answers or {}
    timeline = registration.timeline.select_related("actor").order_by("created_at", "id")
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
        "timeline": [timeline_entry(e) for e in timeline],
    }
