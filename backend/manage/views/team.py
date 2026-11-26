# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""An event's team: members, invitations by mail and accepting them."""
from datetime import timedelta

from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework import status as http
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from common.throttling import PublicReadThrottle
from events.models import Event, TeamInvitation, TeamMember
from mailing.invitations import send_invitation
from manage.errors import NON_FIELD_KEY, ApiError
from manage.permissions import get_managed_event, get_writable_event, is_admin_of
from manage.serializers.organizers import display_name, masked_user_entry, oidc_users
from manage.views.base import ManageAPIView
from organizers import invitations as organizer_invitations
from organizers.models import OrganizerInvitation


def _member_entry(user, viewer, viewer_is_admin):
    """Full entry for organizer/system admins and for the viewer's own entry;
    otherwise masked, so adding someone by id cannot reveal their address."""
    if viewer_is_admin or user.pk == viewer.pk:
        return {"user_id": user.pk, "name": display_name(user), "email": user.email}
    return masked_user_entry(user, key="user_id")


def _invitation_entry(invitation):
    # Never the token: it is the secret that grants membership.
    return {"id": invitation.pk, "email": invitation.email, "expires_at": invitation.expires_at}


def _open_invitations(event, at):
    return event.team_invitations.filter(accepted_at__isnull=True, expires_at__gt=at)


def parse_user_or_email(data):
    """``(user, None)`` or ``(None, email)``; 400 ``invalid`` otherwise.

    Shared by event teams and organizer members."""
    has_user = "user_id" in data
    has_email = "email" in data
    if has_user == has_email:
        raise ValidationError({NON_FIELD_KEY: ["user_id_or_email"]}, code="invalid")
    if has_user:
        user_id = data["user_id"]
        user = None
        if isinstance(user_id, int) and not isinstance(user_id, bool):
            user = oidc_users().filter(pk=user_id).first()
        if user is None:
            raise ValidationError({"user_id": ["invalid"]}, code="invalid")
        return user, None
    email = data["email"]
    email = email.strip().lower() if isinstance(email, str) else ""
    try:
        validate_email(email)
    except DjangoValidationError:
        raise ValidationError({"email": ["invalid"]}, code="invalid") from None
    return None, email


class TeamView(ManageAPIView):
    def get(self, request, pk):
        event = get_managed_event(request.user, pk)
        members = (
            event.team.select_related("user")
            .order_by("user__last_name", "user__first_name", "user__username", "pk")
        )
        invitations = _open_invitations(event, timezone.now()).order_by("created_at", "pk")
        is_admin = is_admin_of(request.user, event.organizer)
        return Response(
            {
                "members": [_member_entry(m.user, request.user, is_admin) for m in members],
                "invitations": [_invitation_entry(i) for i in invitations],
            }
        )

    def post(self, request, pk):
        event = get_writable_event(request.user, pk)
        user, email = parse_user_or_email(request.data)
        if user is not None:
            return self._add_member(request.user, event, user)
        return self._invite(request.user, event, email)

    def _add_member(self, viewer, event, user):
        try:
            with transaction.atomic():
                _, created = TeamMember.objects.get_or_create(event=event, user=user)
        except IntegrityError:  # concurrent duplicate
            created = False
        if not created:
            raise ValidationError({"user_id": ["duplicate"]}, code="duplicate")
        return Response(_member_entry(user, viewer, is_admin_of(viewer, event.organizer)), status=http.HTTP_201_CREATED)

    def _invite(self, inviter, event, email):
        """Invite by mail; an open invitation for the address is reused, its
        validity renewed and its mail sent again. Existing accounts with that
        address are invited too, never added directly (consent)."""
        with transaction.atomic():
            Event.objects.select_for_update().get(pk=event.pk)
            at = timezone.now()
            invitation = _open_invitations(event, at).filter(email=email).first()
            if invitation is None:
                invitation = TeamInvitation.objects.create(
                    event=event, email=email, invited_by=inviter
                )
                status = http.HTTP_201_CREATED
            else:
                invitation.resent_count += 1
                invitation.expires_at = at + timedelta(days=TeamInvitation.VALID_DAYS)
                # The record names who sent the latest mail.
                invitation.invited_by = inviter
                invitation.save(update_fields=["resent_count", "expires_at", "invited_by"])
                status = http.HTTP_200_OK
        # After commit: the mail never refers to a rolled-back invitation.
        send_invitation(invitation, inviter)
        return Response(_invitation_entry(invitation), status=status)


class TeamMemberView(ManageAPIView):
    def delete(self, request, pk, user_id):
        event = get_writable_event(request.user, pk)
        with transaction.atomic():
            # Lock the event so two members cannot remove each other at once.
            Event.objects.select_for_update().get(pk=event.pk)
            member = event.team.filter(user_id=user_id).first()
            if member is None:
                raise NotFound
            if event.team.count() == 1 and not is_admin_of(request.user, event.organizer):
                raise ApiError("last_member", status=http.HTTP_409_CONFLICT)
            member.delete()
            # Invitations the removed member sent and nobody accepted yet
            # would still let people join on their behalf.
            event.team_invitations.filter(
                invited_by_id=user_id, accepted_at__isnull=True
            ).delete()
        return Response(status=http.HTTP_204_NO_CONTENT)


class TeamInvitationView(ManageAPIView):
    def delete(self, request, pk, iid):
        event = get_writable_event(request.user, pk)
        deleted, _ = event.team_invitations.filter(pk=iid, accepted_at__isnull=True).delete()
        if not deleted:
            raise NotFound
        return Response(status=http.HTTP_204_NO_CONTENT)


class InvitationInfoView(ManageAPIView):
    """What an invitation is about, for the page behind the mail link.

    No login (and so no CSRF) needed; never reveals the invited address.
    """

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [PublicReadThrottle]

    def get(self, request, token):
        invitation = (
            TeamInvitation.objects.select_related("event__organizer").filter(token=token).first()
        )
        if invitation is None:
            org_invitation = (
                OrganizerInvitation.objects.select_related("organizer").filter(token=token).first()
            )
            if org_invitation is None:
                raise NotFound
            return Response(
                {
                    "kind": "organizer",
                    "organizer": org_invitation.organizer.name,
                    "role": org_invitation.role,
                    "expired": org_invitation.is_expired(),
                    "accepted": org_invitation.accepted_at is not None,
                }
            )
        event = invitation.event
        return Response(
            {
                "kind": "team",
                "event_title": event.title,
                "organizer": event.organizer.name,
                "expired": invitation.is_expired(),
                "accepted": invitation.accepted_at is not None,
            }
        )


class InvitationAcceptView(ManageAPIView):
    def post(self, request, token):
        user = request.user
        if not user.subject:  # only accounts from the identity provider
            raise PermissionDenied
        with transaction.atomic():
            invitation = TeamInvitation.objects.select_for_update().filter(token=token).first()
            if invitation is None:
                return self._accept_organizer(user, token)
            if invitation.accepted_at is not None:
                # Idempotent for the same user, without re-joining a team the
                # user was removed from since.
                if invitation.accepted_by_id != user.pk:
                    raise ApiError("invitation_used", status=http.HTTP_409_CONFLICT)
                return Response({"kind": "team", "event_id": invitation.event_id})
            if invitation.is_expired():
                raise ApiError("invitation_expired", status=http.HTTP_410_GONE)
            # A cancelled event takes no new team members; a locked one does
            # (the lock only stops changes by the team).
            if invitation.event.status == Event.Status.CANCELLED:
                raise ApiError("event_cancelled", status=http.HTTP_409_CONFLICT)
            try:
                with transaction.atomic():
                    TeamMember.objects.get_or_create(event_id=invitation.event_id, user=user)
            except IntegrityError:  # added concurrently: already a member
                pass
            invitation.accepted_at = timezone.now()
            invitation.accepted_by = user
            invitation.accepted_email = user.email
            invitation.save(update_fields=["accepted_at", "accepted_by", "accepted_email"])
        return Response({"kind": "team", "event_id": invitation.event_id})

    def _accept_organizer(self, user, token):
        found = OrganizerInvitation.objects.filter(token=token).values_list("pk", flat=True).first()
        if found is None:
            raise NotFound
        try:
            invitation = organizer_invitations.accept(found, user)
        except organizer_invitations.InvitationGone:
            raise NotFound from None
        except organizer_invitations.InvitationUsed:
            raise ApiError("invitation_used", status=http.HTTP_409_CONFLICT) from None
        except organizer_invitations.InvitationExpired:
            raise ApiError("invitation_expired", status=http.HTTP_410_GONE) from None
        return Response({"kind": "organizer", "organizer": invitation.organizer.slug})
