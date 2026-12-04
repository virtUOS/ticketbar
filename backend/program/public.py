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

from program.models import Page
from registrations.api import (
    NOT_FOUND,
    _public_events,
    _PublicView,
    _registration,
    _request_language,
)
from registrations.serializers import PUBLIC_EVENT_STATUSES, has_confirmed_seat


def _event_is_public(event):
    """Same visibility rule as ``_public_events()`` (status and admin lock)."""
    return event.status in PUBLIC_EVENT_STATUSES and not event.locked_by_admin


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
    if not _event_is_public(registration.event) or not has_confirmed_seat(
        registration
    ):
        return []
    return _page_items(registration.event, Page.Visibility.REGISTERED)


def _page_payload(event, page, pages):
    return {
        "slug": page.slug,
        "title": page.title,
        "body": page.body,
        "event": {"slug": event.slug, "title": event.title},
        "pages": pages,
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
            return Response(_page_payload(event, obj, public_pages(event)))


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
                _page_payload(event, obj, participant_pages(registration))
            )
