# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Organizers, their admins and OIDC group grants."""
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from rest_framework import status as http
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response

from accounts.roles import admin_organizers, is_system_admin
from events.models import Event
from manage.errors import ApiError
from manage.permissions import (
    get_organizer_for_admin,
    get_visible_organizer,
    is_admin_of,
    require_system_admin,
    visible_organizers,
)
from manage.serializers.organizers import (
    AdminAddSerializer,
    GroupGrantSerializer,
    OrganizerSerializer,
    OrganizerUpdateSerializer,
    display_name,
)
from manage.views.base import ManageAPIView
from organizers.models import Membership, Organizer


def _admin_ids(user):
    return set(admin_organizers(user).values_list("pk", flat=True))


class OrganizerListView(ManageAPIView):
    def get(self, request):
        organizers = visible_organizers(request.user).order_by("name", "pk")
        context = {"admin_ids": _admin_ids(request.user)}
        return Response(OrganizerSerializer(organizers, many=True, context=context).data)

    def post(self, request):
        require_system_admin(request.user)
        serializer = OrganizerSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        organizer = serializer.save()
        return Response(
            OrganizerSerializer(organizer, context={"admin_ids": {organizer.pk}}).data,
            status=http.HTTP_201_CREATED,
        )


class OrganizerDetailView(ManageAPIView):
    def get(self, request, slug):
        organizer = get_visible_organizer(request.user, slug)
        context = {"admin_ids": {organizer.pk} if is_admin_of(request.user, organizer) else set()}
        return Response(OrganizerSerializer(organizer, context=context).data)

    def patch(self, request, slug):
        organizer = get_organizer_for_admin(request.user, slug)
        serializer = OrganizerUpdateSerializer(
            organizer, data=request.data, partial=True, context={"admin_ids": {organizer.pk}}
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
            try:
                # Unused venues go with their organizer (Venue.organizer is PROTECT).
                organizer.venues.all().delete()
                organizer.delete()
            except ProtectedError:
                raise ApiError("organizer_in_use", status=http.HTTP_409_CONFLICT) from None
        return Response(status=http.HTTP_204_NO_CONTENT)


def _admin_entry(admin):
    user = admin.user
    return {"user_id": user.pk, "name": display_name(user), "email": user.email}


class OrganizerAdminListView(ManageAPIView):
    def get(self, request, slug):
        organizer = get_organizer_for_admin(request.user, slug)
        admins = organizer.memberships.filter(role="admin").select_related("user").order_by(
            "user__last_name", "user__first_name", "user__username", "pk"
        )
        return Response([_admin_entry(a) for a in admins])

    def post(self, request, slug):
        organizer = get_organizer_for_admin(request.user, slug)
        serializer = AdminAddSerializer(data=request.data, context={"organizer": organizer})
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                admin = Membership.objects.create(
                    organizer=organizer,
                    user=serializer.validated_data["user_id"],
                    role=Membership.Role.ADMIN,
                    added_by=request.user,
                )
        except IntegrityError:  # concurrent duplicate
            raise ValidationError({"user_id": ["duplicate"]}, code="duplicate") from None
        return Response(_admin_entry(admin), status=http.HTTP_201_CREATED)


class OrganizerAdminDetailView(ManageAPIView):
    def delete(self, request, slug, user_id):
        organizer = get_organizer_for_admin(request.user, slug)
        with transaction.atomic():
            # Lock the organizer so two admins cannot remove each other at once.
            Organizer.objects.select_for_update().get(pk=organizer.pk)
            admins = organizer.memberships.filter(role="admin")
            admin = admins.filter(user_id=user_id).first()
            if admin is None:
                raise NotFound
            if admins.count() == 1 and not is_system_admin(request.user):
                raise ApiError("last_admin", status=http.HTTP_409_CONFLICT)
            admin.delete()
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
