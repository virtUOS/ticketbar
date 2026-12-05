# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Public API for info pages ("Hinweisseiten").

Pages "for registered people only" may carry private links (e.g. hotel
allotments): they are served solely via a registration token with a confirmed
seat, and every other case answers 404 ``not_found``, never 403.
"""
from django.utils import translation
from rest_framework import status as http
from rest_framework.response import Response

from program import services
from program.models import Item, Page
from program.planning import _hhmm, _minutes
from program.services import event_is_public
from program.visibility import has_public_program, is_publicly_visible
from registrations.api import (
    NOT_FOUND,
    _public_events,
    _PublicView,
    _registration,
    _RegistrationView,
    _request_language,
    error_response,
)
from registrations.engine.status import ACTIVE
from registrations.serializers import has_confirmed_seat
from registrations.services import RegistrationError


def _page_items(event, visibility):
    pages = event.pages.filter(is_published=True, visibility=visibility).order_by(
        "position", "id"
    )
    return [{"slug": p.slug, "title": p.title} for p in pages]


def public_pages(event):
    """Published pages visible to everybody, in the active language."""
    return _page_items(event, Page.Visibility.PUBLIC)


def participant_pages(registration):
    """Published "registered" pages; empty unless the seat is confirmed and
    the event is publicly visible (an admin lock hides them as well)."""
    if not event_is_public(registration.event) or not has_confirmed_seat(
        registration
    ):
        return []
    return _page_items(registration.event, Page.Visibility.REGISTERED)


def _page_payload(event, page, pages, program):
    return {
        "slug": page.slug,
        "title": page.title,
        "body": page.body,
        "event": {"slug": event.slug, "title": event.title},
        "pages": pages,
        "program": program,
    }


def _not_found():
    return Response(NOT_FOUND, status=http.HTTP_404_NOT_FOUND)


class PublicPageView(_PublicView):
    def get(self, request, slug, page):
        event = _public_events().filter(slug=slug).first()
        if event is None:
            return _not_found()
        with translation.override(_request_language(request)):
            obj = event.pages.filter(
                slug=page, is_published=True, visibility=Page.Visibility.PUBLIC
            ).first()
            if obj is None:
                return _not_found()
            return Response(
                _page_payload(
                    event, obj, public_pages(event), has_public_program(event)
                )
            )


class RegistrationPageView(_PublicView):
    def get(self, request, token, page):
        registration = _registration(token)
        if registration is None or not participant_pages(registration):
            return _not_found()
        event = registration.event
        with translation.override(_request_language(request)):
            obj = event.pages.filter(
                slug=page, is_published=True, visibility=Page.Visibility.REGISTERED
            ).first()
            if obj is None:
                return _not_found()
            return Response(
                _page_payload(
                    event, obj, participant_pages(registration), False
                )
            )


def _shown_status(item):
    """A decision stays invisible ("submitted") until it is communicated."""
    decided = item.status in (Item.Status.ACCEPTED, Item.Status.REJECTED)
    if decided and item.decision_notified_at is None:
        return Item.Status.SUBMITTED
    return item.status


def _placement(item, registration):
    """Day, time and room, only once the program is published and the item is
    publicly visible, and the event itself is public (same rule as the public program, not re-stated here)."""
    event = registration.event
    if (
        not event_is_public(event)
        or not event.program_published
        or not is_publicly_visible(item)
    ):
        return None
    start = _minutes(item.start_time)
    return {
        "date": item.date.isoformat(),
        "start": _hhmm(start),
        "end": _hhmm(start + item.duration_minutes),
        "room": (
            None
            if item.plenary
            else services.text_in(item.room, "name", registration.language)
        ),
        "plenary": item.plenary,
    }


def _item_payload(item, registration, window_open):
    submitted = item.status == Item.Status.SUBMITTED
    lang = registration.language
    return {
        "id": item.id,
        "title": services.text_in(item, "title", lang),
        "abstract": services.text_in(item, "abstract", lang),
        "duration_minutes": item.duration_minutes,
        "track": item.track_id,
        "status": _shown_status(item),
        # ``own`` marks the submitter's row (by registration, not position).
        "contributors": [
            {
                "name": c.name,
                "affiliation": c.affiliation,
                "own": c.registration_id == registration.id,
            }
            for c in item.contributors.all()
        ],
        "can_edit": submitted and window_open,
        "can_withdraw": submitted and item.submitted_by.status in ACTIVE,
        "placement": _placement(item, registration),
    }


def submissions_payload(registration, now):
    """The "submissions" block of ``my_registration`` (None if not relevant).

    Titles and abstracts come in the registration's language (the columns
    the participant wrote), falling back to the other language if empty.
    Undisclosed decisions show as "submitted" (``_shown_status``).
    """
    event = registration.event
    items = list(
        registration.contributions.select_related("track", "submitted_by", "room")
        .prefetch_related("contributors")
        .order_by("id")
    )
    if not event.submissions_enabled and not items:
        return None
    reason = services.may_submit(registration, now)
    limit = event.submission_limit
    remaining = None
    if limit is not None:
        used = sum(1 for i in items if i.status != Item.Status.WITHDRAWN)
        remaining = max(limit - used, 0)
    # Editing needs only an open window and eligibility, not free capacity.
    window_open = reason in (None, "submission_limit")
    return {
        "open": reason is None,
        "reason": reason,
        "limit": limit,
        "remaining": remaining,
        "durations": list(event.submission_durations or []),
        "hint": event.submission_hint,
        "tracks": [{"id": t.id, "name": t.name} for t in event.tracks.all()],
        "items": [_item_payload(i, registration, window_open) for i in items],
    }


class _ContributionBase(_RegistrationView):
    success_status = http.HTTP_200_OK

    def run(self, request, token, action):
        registration = _registration(token)
        if registration is None:
            return _not_found()
        try:
            action(registration)
        except RegistrationError as exc:
            if exc.code == "not_found":
                return _not_found()
            return error_response(exc)
        response = self.respond(request, _registration(token))
        response.status_code = self.success_status
        return response


def _data(request):
    return request.data if isinstance(request.data, dict) else {}


class SubmitContributionView(_ContributionBase):
    success_status = http.HTTP_201_CREATED

    def post(self, request, token):
        return self.run(
            request,
            token,
            lambda reg: services.submit(reg, _data(request)),
        )


class ContributionView(_ContributionBase):
    def patch(self, request, token, item_id):
        return self.run(
            request,
            token,
            lambda reg: services.update_submission(reg, item_id, _data(request)),
        )


class ContributionWithdrawView(_ContributionBase):
    def post(self, request, token, item_id):
        return self.run(
            request, token, lambda reg: services.withdraw(reg, item_id)
        )
