# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Role checks: system admin, organizer admin, group-based creation rights."""
from basicbar_auth import conf as auth_conf
from django.db.models import Q

from events.models import Event
from organizers.models import Organizer


def groups_of(user) -> frozenset[str]:
    """OIDC groups of the user, without leading/trailing slashes."""
    claims = getattr(user, "claims", None) or {}
    raw = claims.get(auth_conf.get("OIDC_GROUPS_CLAIM")) or []
    if isinstance(raw, str):
        raw = [raw]
    elif not isinstance(raw, list | tuple):
        return frozenset()
    groups = {str(g).strip("/") for g in raw}
    groups.discard("")
    return frozenset(groups)


def _is_active(user) -> bool:
    return bool(
        getattr(user, "is_authenticated", False) and getattr(user, "is_active", False)
    )


def is_system_admin(user) -> bool:
    return bool(
        getattr(user, "is_authenticated", False)
        and (user.is_staff or user.is_superuser)
    )


def is_organizer_admin(user, organizer) -> bool:
    if not getattr(user, "is_authenticated", False):
        return False
    if is_system_admin(user):
        return True
    return organizer.memberships.filter(user=user, role="admin").exists()


def membership_role(user, organizer) -> str | None:
    """The user's level in the organizer, or None. System admins without an
    own membership count as admin."""
    if not getattr(user, "is_authenticated", False):
        return None
    role = (
        organizer.memberships.filter(user=user).values_list("role", flat=True).first()
    )
    if role is None and is_system_admin(user):
        return "admin"
    return role


def creatable_organizers(user):
    """Organizers the user may create events for."""
    if not getattr(user, "is_authenticated", False):
        return Organizer.objects.none()
    if is_system_admin(user):
        return Organizer.objects.all()
    if not user.subject:  # only OIDC accounts
        return Organizer.objects.none()
    return Organizer.objects.filter(
        Q(memberships__user=user)
        | Q(group_grants__group__in=groups_of(user) | {"*"})
    ).distinct()


def admin_organizers(user):
    """Organizers the user administers (system admin: all)."""
    if not getattr(user, "is_authenticated", False):
        return Organizer.objects.none()
    if is_system_admin(user):
        return Organizer.objects.all()
    return Organizer.objects.filter(
        memberships__user=user, memberships__role="admin"
    ).distinct()


def member_organizers(user):
    """Organizers the user belongs to at any level (system admin: only real
    memberships)."""
    if not getattr(user, "is_authenticated", False):
        return Organizer.objects.none()
    return Organizer.objects.filter(memberships__user=user).distinct()


def can_manage_event(user, event) -> bool:
    """System admin, admin of the event's organizer, or team member."""
    if not _is_active(user):
        return False
    if is_system_admin(user):
        return True
    return Event.objects.filter(
        Q(team__user=user)
        | Q(organizer__memberships__user=user, organizer__memberships__role="admin"),
        pk=event.pk,
    ).exists()


def managed_events(user):
    """All events ``can_manage_event`` allows (one query, no duplicates)."""
    if not _is_active(user):
        return Event.objects.none()
    if is_system_admin(user):
        return Event.objects.all()
    return Event.objects.filter(
        Q(team__user=user)
        | Q(organizer__memberships__user=user, organizer__memberships__role="admin")
    ).distinct()
