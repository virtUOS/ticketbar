# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Access rules of the management API.

An organizer is *visible* to a user who belongs to it, administers it or may
create events for it (system admins see all). Not visible -> 404; visible but the user may
not do this -> 403. Inactive users are treated as anonymous throughout.
"""
from django.db.models import Q
from rest_framework import status as http
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.permissions import BasePermission

from accounts.roles import (
    admin_organizers,
    can_manage_event,
    creatable_organizers,
    is_organizer_admin,
    is_system_admin,
    managed_events,
    membership_role,
)
from events.models import Event
from manage.errors import ApiError
from organizers.models import Organizer


def is_active_user(user) -> bool:
    return bool(
        user is not None
        and getattr(user, "is_authenticated", False)
        and getattr(user, "is_active", False)
    )


class IsActiveUser(BasePermission):
    """Logged-in and active."""

    def has_permission(self, request, view):
        return is_active_user(request.user)


def visible_organizers(user):
    """Organizers the user administers or may create events for."""
    if not is_active_user(user):
        return Organizer.objects.none()
    if is_system_admin(user):
        return Organizer.objects.all()
    return Organizer.objects.filter(
        Q(pk__in=admin_organizers(user).values("pk"))
        | Q(pk__in=creatable_organizers(user).values("pk"))
    )


def is_admin_of(user, organizer) -> bool:
    return is_active_user(user) and is_organizer_admin(user, organizer)


def require_system_admin(user):
    if not (is_active_user(user) and is_system_admin(user)):
        raise PermissionDenied


def get_visible_organizer(user, slug):
    """The organizer, or NotFound when the user cannot see it."""
    organizer = visible_organizers(user).filter(slug=slug).first()
    if organizer is None:
        raise NotFound
    return organizer


def check_organizer_admin(user, organizer):
    """403 unless the user administers the (visible) organizer."""
    if not is_admin_of(user, organizer):
        raise PermissionDenied


def check_organizer_visible(user, organizer):
    """404 unless the organizer is visible to the user."""
    if not visible_organizers(user).filter(pk=organizer.pk).exists():
        raise NotFound


def get_organizer_for_admin(user, slug):
    """The organizer, if the user administers it; 404 if invisible, else 403."""
    organizer = get_visible_organizer(user, slug)
    check_organizer_admin(user, organizer)
    return organizer


def get_organizer_for_member(user, slug):
    """``(organizer, role)`` for a member of any level; 404 if the organizer is
    invisible, 403 if visible without a membership (e.g. only a group grant)."""
    organizer = get_visible_organizer(user, slug)
    role = membership_role(user, organizer)
    if role is None:
        raise PermissionDenied
    return organizer, role


def has_any_management_role(user) -> bool:
    """May manage or create at least one event (or administers an organizer)."""
    if not is_active_user(user):
        return False
    return (
        is_system_admin(user)
        or admin_organizers(user).exists()
        or creatable_organizers(user).exists()
        or managed_events(user).exists()
    )


def get_managed_event(user, event_id):
    """The event, or NotFound when it is missing or the user cannot manage it.

    Never 403 for events: an unmanaged event looks like a missing one.
    """
    event = Event.objects.select_related("organizer").filter(pk=event_id).first()
    if event is None or not can_manage_event(user, event):
        raise NotFound
    return event


def check_event_writable(user, event, *, cancelled_ok=False):
    """Locked events are read-only except for admins (403 ``event_locked``);
    cancelled events for everyone (409 ``event_cancelled``) unless ``cancelled_ok``.
    """
    if event.locked_by_admin and not is_admin_of(user, event.organizer):
        raise ApiError("event_locked", status=http.HTTP_403_FORBIDDEN)
    if event.status == Event.Status.CANCELLED and not cancelled_ok:
        raise ApiError("event_cancelled", status=http.HTTP_409_CONFLICT)


def get_writable_event(user, event_id, *, cancelled_ok=False):
    """``get_managed_event`` plus ``check_event_writable``."""
    event = get_managed_event(user, event_id)
    check_event_writable(user, event, cancelled_ok=cancelled_ok)
    return event


def check_may_create_for(user, event):
    """403 unless the user may create events for the event's organizer."""
    if not (
        is_admin_of(user, event.organizer)
        or creatable_organizers(user).filter(pk=event.organizer_id).exists()
    ):
        raise PermissionDenied


def check_event_admin(user, event):
    """403 unless the user administers the event's organizer (or is system admin)."""
    if not is_admin_of(user, event.organizer):
        raise PermissionDenied
