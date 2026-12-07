# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Role checks: system admin, organizer admin, login-rule-based creation rights."""
from django.db.models import Q

from events.models import Event
from organizers.models import LoginRule, Organizer
from organizers.rules import rule_matches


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


def rule_organizer_ids(user) -> set[int]:
    """Organizers whose login rules match the user (one query, OIDC accounts only)."""
    if not (_is_active(user) and user.subject):
        return set()
    claims = getattr(user, "claims", None)
    rows = LoginRule.objects.values_list(
        "organizer_id", "all_accounts", "claim_key", "claim_values"
    )
    return {
        organizer_id
        for organizer_id, all_accounts, key, values in rows
        if rule_matches(all_accounts, key, values, claims)
    }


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
        | Q(pk__in=rule_organizer_ids(user))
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
