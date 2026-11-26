# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Life cycle of organizer invitations: accepting and purging."""
from datetime import timedelta

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from mailing.models import SentMail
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

    Returns the invitation. Raises ``InvitationGone`` / ``InvitationUsed`` / ``InvitationExpired``.
    Must run inside ``transaction.atomic()``."""
    organizer_id = (
        OrganizerInvitation.objects.filter(pk=invitation_id)
        .values_list("organizer_id", flat=True)
        .first()
    )
    if organizer_id is None:
        raise InvitationGone
    # Same lock order as the member views (organizer first), so a concurrent
    # PATCH of the member's level cannot interleave.
    organizer = Organizer.objects.select_for_update().get(pk=organizer_id)
    invitation = (
        OrganizerInvitation.objects.select_for_update().select_related("organizer")
        .filter(pk=invitation_id)
        .first()
    )
    if invitation is None:  # withdrawn or purged since the lookup
        raise InvitationGone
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


class InvitationGone(Exception):
    pass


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
        _purge_orphan_mails()
    return len(pks)


def _purge_orphan_mails():
    """Delete ``org-invite:<pk>[:<n>]`` mails whose invitation is gone (a
    withdrawal may commit between an invitation and its mail being sent)."""
    keys = SentMail.objects.filter(key__startswith="org-invite:").values_list("key", flat=True)
    mails = {}
    for key in keys:
        parts = key.split(":")
        if len(parts) in (2, 3) and parts[1].isdigit():
            mails.setdefault(int(parts[1]), []).append(key)
    existing = set(
        OrganizerInvitation.objects.filter(pk__in=list(mails)).values_list("pk", flat=True)
    )
    orphans = [pk for pk in mails if pk not in existing]
    delete_mails("org-invite", orphans)
