# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Role checks: system admin, organizer admin, group-based creation rights."""
from basicbar_auth import conf as auth_conf
from django.db.models import Q

from organizers.models import Organizer


def groups_of(user) -> frozenset[str]:
    """OIDC groups of the user, without leading/trailing slashes."""
    claims = getattr(user, "claims", None) or {}
    raw = claims.get(auth_conf.get("OIDC_GROUPS_CLAIM")) or []
    if isinstance(raw, str):
        raw = [raw]
    groups = {str(g).strip("/") for g in raw}
    groups.discard("")
    return frozenset(groups)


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
    return organizer.admins.filter(user=user).exists()


def creatable_organizers(user):
    """Organizers the user may create events for."""
    if not getattr(user, "is_authenticated", False):
        return Organizer.objects.none()
    if is_system_admin(user):
        return Organizer.objects.all()
    if not user.subject:  # only OIDC accounts
        return Organizer.objects.none()
    return Organizer.objects.filter(
        Q(admins__user=user)
        | Q(group_grants__group__in=groups_of(user) | {"*"})
    ).distinct()
