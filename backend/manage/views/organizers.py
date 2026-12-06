# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Organizers and their OIDC group grants (members: ``manage.views.members``)."""
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from rest_framework import status as http
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response

from accounts.roles import admin_organizers, is_system_admin, membership_role
from events.models import Event
from mailing.send import delete_mails
from manage.errors import ApiError
from manage.permissions import (
    get_organizer_for_admin,
    get_visible_organizer,
    is_admin_of,
    require_system_admin,
    visible_organizers,
)
from manage.serializers.organizers import (
    GroupGrantSerializer,
    OrganizerSerializer,
    OrganizerUpdateSerializer,
)
from manage.views.base import ManageAPIView
from organizers.models import Organizer


def _admin_ids(user):
    return set(admin_organizers(user).values_list("pk", flat=True))


def _roles(user):
    """``{organizer pk: role}`` of the user's own memberships."""
    return dict(user.organizer_memberships.values_list("organizer_id", "role"))


def _list_context(user, organizers):
    roles = _roles(user)
    # Like membership_role: a system admin without a membership counts as admin.
    if is_system_admin(user):
        roles = {o.pk: roles.get(o.pk, "admin") for o in organizers}
    return {"admin_ids": _admin_ids(user), "roles": roles}


def _detail_context(user, organizer):
    return {
        "admin_ids": {organizer.pk} if is_admin_of(user, organizer) else set(),
        "roles": {organizer.pk: membership_role(user, organizer)},
    }


class OrganizerListView(ManageAPIView):
    def get(self, request):
        organizers = list(visible_organizers(request.user).order_by("name", "pk"))
        context = _list_context(request.user, organizers)
        return Response(OrganizerSerializer(organizers, many=True, context=context).data)

    def post(self, request):
        require_system_admin(request.user)
        serializer = OrganizerSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        organizer = serializer.save()
        return Response(
            OrganizerSerializer(organizer, context=_detail_context(request.user, organizer)).data,
            status=http.HTTP_201_CREATED,
        )


class OrganizerDetailView(ManageAPIView):
    def get(self, request, slug):
        organizer = get_visible_organizer(request.user, slug)
        context = _detail_context(request.user, organizer)
        return Response(OrganizerSerializer(organizer, context=context).data)

    def patch(self, request, slug):
        organizer = get_organizer_for_admin(request.user, slug)
        # Only the system administration files organizers into folders.
        if "folder" in request.data:
            require_system_admin(request.user)
        serializer = OrganizerUpdateSerializer(
            organizer,
            data=request.data,
            partial=True,
            context=_detail_context(request.user, organizer),
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def delete(self, request, slug):
        organizer = get_visible_organizer(request.user, slug)
        require_system_admin(request.user)
        with transaction.atomic():
            organizer = Organizer.objects.select_for_update().get(pk=organizer.pk)
            in_use = Event.objects.filter(organizer=organizer).exists() or Event.objects.filter(
                venue__organizer=organizer
            ).exists()
            if in_use:
                raise ApiError("organizer_in_use", status=http.HTTP_409_CONFLICT)
            # Invitation mails carry address and token; they go first.
            delete_mails(
                "org-invite", list(organizer.invitations.values_list("pk", flat=True))
            )
            try:
                # Unused venues go with their organizer (Venue.organizer is PROTECT).
                organizer.venues.all().delete()
                organizer.delete()
            except ProtectedError:
                raise ApiError("organizer_in_use", status=http.HTTP_409_CONFLICT) from None
        return Response(status=http.HTTP_204_NO_CONTENT)


class GroupGrantListView(ManageAPIView):
    def get(self, request, slug):
        organizer = get_organizer_for_admin(request.user, slug)
        grants = organizer.group_grants.order_by("group", "pk")
        return Response(GroupGrantSerializer(grants, many=True).data)

    def post(self, request, slug):
        organizer = get_organizer_for_admin(request.user, slug)
        serializer = GroupGrantSerializer(data=request.data, context={"organizer": organizer})
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                serializer.save(organizer=organizer)
        except IntegrityError:  # concurrent duplicate
            raise ValidationError({"group": ["duplicate"]}, code="duplicate") from None
        return Response(serializer.data, status=http.HTTP_201_CREATED)


class GroupGrantDetailView(ManageAPIView):
    def delete(self, request, slug, pk):
        organizer = get_organizer_for_admin(request.user, slug)
        deleted, _ = organizer.group_grants.filter(pk=pk).delete()
        if not deleted:
            raise NotFound
        return Response(status=http.HTTP_204_NO_CONTENT)
