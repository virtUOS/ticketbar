# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""An organizer's members (admin, member) and invitations to join.

Everyone with a membership sees the list; members may add or
invite further *members* only, never raise anyone's level (admins decide
levels). Changes take a lock on the organizer, so two admins cannot remove
or demote each other into "no admin left".
"""
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework import status as http
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response

from accounts.roles import is_system_admin
from mailing.invitations import send_organizer_invitation
from mailing.send import delete_mails
from manage.errors import ApiError
from manage.permissions import get_organizer_for_member, is_admin_of
from manage.serializers.organizers import display_name, mask_email, masked_user_entry
from manage.views.base import ManageAPIView
from manage.views.team import parse_user_or_email
from organizers.models import Membership, Organizer, OrganizerInvitation

MAIL_PREFIX = "org-invite"

# The editor level is no longer offered (existing ones became members); the
# model keeps the value so rank checks stay valid.
ADD_ROLES = ("member", "admin")
INVITE_ROLES = ("member",)
CHANGE_ROLES = ("member", "admin")


def _name(user, viewer, viewer_is_admin):
    """Display name of ``user`` (or None); an address is masked for non-admins."""
    if user is None:
        return None
    name = display_name(user)
    if not viewer_is_admin and user.pk != viewer.pk and "@" in name:
        return mask_email(name)
    return name


def _member_entry(membership, viewer, viewer_is_admin):
    """Full address for admins and for the viewer's own entry; otherwise
    masked, so adding someone by id cannot reveal their address."""
    user = membership.user
    is_self = user.pk == viewer.pk
    if viewer_is_admin or is_self:
        entry = {"user_id": user.pk, "name": display_name(user), "email": user.email}
    else:
        entry = masked_user_entry(user, key="user_id")
    return {
        **entry,
        "role": membership.role,
        "added_by": _name(membership.added_by, viewer, viewer_is_admin),
        "added_at": membership.added_at,
        "is_self": is_self,
    }


def _may_manage(invitation, viewer, viewer_is_admin):
    return viewer_is_admin or invitation.invited_by_id == viewer.pk


def _invitation_entry(invitation, viewer, viewer_is_admin):
    # Never the token: it is the secret that grants membership.
    own = _may_manage(invitation, viewer, viewer_is_admin)
    return {
        "id": invitation.pk,
        "email": invitation.email if own else mask_email(invitation.email),
        "role": invitation.role,
        "invited_by": _name(invitation.invited_by, viewer, viewer_is_admin),
        "created_at": invitation.created_at,
        "expires_at": invitation.expires_at,
        "can_manage": own,
    }


def _open_invitations(organizer, at):
    return organizer.invitations.filter(accepted_at__isnull=True, expires_at__gt=at)


def _parse_role(data, allowed, *, default=None):
    role = data.get("role", default)
    # Checked for type first: a list or dict is no valid role either.
    if not isinstance(role, str) or role not in allowed:
        raise ValidationError({"role": ["invalid"]}, code="invalid")
    return role


def _lock(organizer):
    Organizer.objects.select_for_update().get(pk=organizer.pk)


def _would_lose_last_admin(organizer, membership, new_role, actor):
    """True if ``membership`` stops being admin and no *other* active admin
    remains; the system admin may do that anyway. Call under ``_lock``.

    Deactivated admins do not count, so the last active admin can neither
    leave nor be removed, but may still clean up a deactivated co-admin."""
    if membership.role != Membership.Role.ADMIN or new_role == Membership.Role.ADMIN:
        return False
    if is_system_admin(actor):
        return False
    return not (
        organizer.memberships.filter(role=Membership.Role.ADMIN, user__is_active=True)
        .exclude(pk=membership.pk)
        .exists()
    )


def _check_may_renew(invitation, is_admin):
    """Only admins renew invitations above member level: someone demoted
    since sending one must not keep an editor invitation alive."""
    if not is_admin and invitation.role != OrganizerInvitation.Role.MEMBER:
        raise PermissionDenied


def _renew(invitation, inviter, at):
    invitation.resent_count += 1
    invitation.expires_at = at + timedelta(days=OrganizerInvitation.VALID_DAYS)
    # The record names who sent the latest mail.
    invitation.invited_by = inviter
    invitation.save(update_fields=["resent_count", "expires_at", "invited_by"])


class MemberListView(ManageAPIView):
    def get(self, request, slug):
        organizer, my_role = get_organizer_for_member(request.user, slug)
        is_admin = is_admin_of(request.user, organizer)
        members = organizer.memberships.select_related("user", "added_by").order_by(
            "user__last_name", "user__first_name", "user__username", "pk"
        )
        invitations = (
            _open_invitations(organizer, timezone.now())
            .select_related("invited_by")
            .order_by("created_at", "pk")
        )
        return Response(
            {
                "my_role": "admin" if is_admin else my_role,
                "members": [_member_entry(m, request.user, is_admin) for m in members],
                "invitations": [
                    _invitation_entry(i, request.user, is_admin) for i in invitations
                ],
            }
        )

    def post(self, request, slug):
        organizer, _ = get_organizer_for_member(request.user, slug)
        is_admin = is_admin_of(request.user, organizer)
        user, email = parse_user_or_email(request.data)
        if user is not None:
            role = _parse_role(request.data, ADD_ROLES, default="member")
            if role != Membership.Role.MEMBER and not is_admin:
                raise PermissionDenied
            return self._add(request.user, is_admin, organizer, user, role)
        role = _parse_role(request.data, INVITE_ROLES, default="member")
        return self._invite(request.user, is_admin, organizer, email, role)

    def _add(self, viewer, is_admin, organizer, user, role):
        try:
            with transaction.atomic():
                _lock(organizer)
                membership, created = Membership.objects.get_or_create(
                    organizer=organizer, user=user, defaults={"role": role, "added_by": viewer}
                )
        except IntegrityError:  # concurrent duplicate
            created = False
        if not created:
            raise ValidationError({"user_id": ["duplicate"]}, code="duplicate")
        return Response(_member_entry(membership, viewer, is_admin), status=http.HTTP_201_CREATED)

    def _invite(self, inviter, is_admin, organizer, email, role):
        """Invite by mail. An open invitation for the address is reused (its
        validity renewed, its mail sent again, its level kept) by its inviter
        or an admin; anyone else gets 409 ``already_invited``."""
        with transaction.atomic():
            _lock(organizer)
            if organizer.memberships.filter(
                user__email__iexact=email, user__is_active=True
            ).exists():
                raise ApiError("already_member", status=http.HTTP_409_CONFLICT)
            at = timezone.now()
            invitation = _open_invitations(organizer, at).filter(email=email).first()
            if invitation is None:
                invitation = OrganizerInvitation.objects.create(
                    organizer=organizer, email=email, role=role, invited_by=inviter
                )
                status = http.HTTP_201_CREATED
            elif not _may_manage(invitation, inviter, is_admin):
                raise ApiError("already_invited", status=http.HTTP_409_CONFLICT)
            else:
                _check_may_renew(invitation, is_admin)
                _renew(invitation, inviter, at)
                status = http.HTTP_200_OK
        # After commit: the mail never refers to a rolled-back invitation.
        send_organizer_invitation(invitation, inviter)
        return Response(_invitation_entry(invitation, inviter, is_admin), status=status)


class MemberDetailView(ManageAPIView):
    def patch(self, request, slug, user_id):
        organizer, _ = get_organizer_for_member(request.user, slug)
        is_admin = is_admin_of(request.user, organizer)
        if not is_admin:
            raise PermissionDenied
        role = _parse_role(request.data, CHANGE_ROLES)
        with transaction.atomic():
            _lock(organizer)
            membership = (
                organizer.memberships.select_related("user", "added_by")
                .filter(user_id=user_id)
                .first()
            )
            if membership is None:
                raise NotFound
            if _would_lose_last_admin(organizer, membership, role, request.user):
                raise ApiError("last_admin", status=http.HTTP_409_CONFLICT)
            membership.role = role
            membership.save(update_fields=["role"])
        return Response(_member_entry(membership, request.user, is_admin))

    def delete(self, request, slug, user_id):
        organizer, _ = get_organizer_for_member(request.user, slug)
        if not is_admin_of(request.user, organizer) and user_id != request.user.pk:
            raise PermissionDenied
        with transaction.atomic():
            _lock(organizer)
            membership = organizer.memberships.filter(user_id=user_id).first()
            if membership is None:
                raise NotFound
            if _would_lose_last_admin(organizer, membership, None, request.user):
                raise ApiError("last_admin", status=http.HTTP_409_CONFLICT)
            membership.delete()
            # Invitations the removed person sent and nobody accepted yet
            # would still let people join on their behalf. Team memberships
            # stay untouched.
            pending = organizer.invitations.filter(invited_by_id=user_id, accepted_at__isnull=True)
            pks = list(pending.values_list("pk", flat=True))
            delete_mails(MAIL_PREFIX, pks)
            OrganizerInvitation.objects.filter(pk__in=pks).delete()
        return Response(status=http.HTTP_204_NO_CONTENT)


def _get_manageable_invitation(organizer, iid, viewer, is_admin, at):
    """Open invitation ``iid`` (404 otherwise); 403 unless admin or inviter."""
    invitation = _open_invitations(organizer, at).filter(pk=iid).first()
    if invitation is None:
        raise NotFound
    if not _may_manage(invitation, viewer, is_admin):
        raise PermissionDenied
    return invitation


class MemberInvitationView(ManageAPIView):
    def delete(self, request, slug, iid):
        organizer, _ = get_organizer_for_member(request.user, slug)
        is_admin = is_admin_of(request.user, organizer)
        with transaction.atomic():
            _lock(organizer)
            invitation = _get_manageable_invitation(
                organizer, iid, request.user, is_admin, timezone.now()
            )
            delete_mails(MAIL_PREFIX, [invitation.pk])
            invitation.delete()
        return Response(status=http.HTTP_204_NO_CONTENT)


class MemberInvitationResendView(ManageAPIView):
    def post(self, request, slug, iid):
        organizer, _ = get_organizer_for_member(request.user, slug)
        is_admin = is_admin_of(request.user, organizer)
        with transaction.atomic():
            _lock(organizer)
            at = timezone.now()
            invitation = _get_manageable_invitation(organizer, iid, request.user, is_admin, at)
            _check_may_renew(invitation, is_admin)
            _renew(invitation, request.user, at)
        send_organizer_invitation(invitation, request.user)
        return Response(_invitation_entry(invitation, request.user, is_admin))
