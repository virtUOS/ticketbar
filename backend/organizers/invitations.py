# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Life cycle of organizer invitations: accepting and purging."""
from datetime import timedelta

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from mailing.send import delete_mails
from organizers.models import Membership, Organizer, OrganizerInvitation

PURGE_AFTER_DAYS = 30


def grant_membership(organizer, user, role, added_by):
    """Create the membership or raise it; never lowers an existing level."""
    membership, created = Membership.objects.get_or_create(
        organizer=organizer, user=user,
        defaults={"role": role, "added_by": added_by},
    )
    if not created and Membership.RANK[role] > Membership.RANK[membership.role]:
        membership.role = role
        membership.added_by = added_by
        membership.save(update_fields=["role", "added_by"])
    return membership


def accept(invitation_id, user):
    """Accept under the locks of organizer and invitation.

    Returns the invitation. Raises ``InvitationUsed`` / ``InvitationExpired``.
    Must run inside ``transaction.atomic()``."""
    invitation = OrganizerInvitation.objects.get(pk=invitation_id)
    # Same lock order as the member views (organizer first), so a concurrent
    # PATCH of the member's level cannot interleave.
    organizer = Organizer.objects.select_for_update().get(pk=invitation.organizer_id)
    invitation = (
        OrganizerInvitation.objects.select_for_update().select_related("organizer")
        .get(pk=invitation_id)
    )
    if invitation.accepted_at is not None:
        if invitation.accepted_by_id != user.pk:
            raise InvitationUsed
        return invitation
    if invitation.is_expired():
        raise InvitationExpired
    grant_membership(organizer, user, invitation.role, invitation.invited_by)
    invitation.accepted_at = timezone.now()
    invitation.accepted_by = user
    invitation.accepted_email = user.email
    invitation.save(update_fields=["accepted_at", "accepted_by", "accepted_email"])
    return invitation


class InvitationUsed(Exception):
    pass


class InvitationExpired(Exception):
    pass


def purge_old(now=None):
    """Delete invitations 30 days after acceptance / expiry, with their mails."""
    cutoff = (now or timezone.now()) - timedelta(days=PURGE_AFTER_DAYS)
    with transaction.atomic():
        old = OrganizerInvitation.objects.filter(
            Q(accepted_at__lte=cutoff)
            | Q(accepted_at__isnull=True, expires_at__lte=cutoff)
        )
        pks = list(old.values_list("pk", flat=True))
        delete_mails("org-invite", pks)
        OrganizerInvitation.objects.filter(pk__in=pks).delete()
    return len(pks)
