# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Venues of an organizer."""
from django.db import transaction
from django.db.models.deletion import ProtectedError
from rest_framework import status as http
from rest_framework.exceptions import NotFound
from rest_framework.response import Response

from manage.errors import ApiError
from manage.permissions import (
    check_organizer_admin,
    check_organizer_visible,
    get_organizer_for_admin,
    get_visible_organizer,
)
from manage.serializers.venues import VenueOrganizerSerializer, VenueSerializer
from manage.views.base import ManageAPIView
from venues.models import Venue


def _organizer_slug(data):
    serializer = VenueOrganizerSerializer(data=data)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data["organizer"]


class VenueListView(ManageAPIView):
    def get(self, request):
        organizer = get_visible_organizer(request.user, _organizer_slug(request.query_params))
        venues = organizer.venues.select_related("organizer").order_by("name_de", "pk")
        return Response(VenueSerializer(venues, many=True).data)

    def post(self, request):
        organizer = get_organizer_for_admin(request.user, _organizer_slug(request.data))
        serializer = VenueSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        venue = serializer.save(organizer=organizer)
        return Response(VenueSerializer(venue).data, status=http.HTTP_201_CREATED)


class VenueDetailView(ManageAPIView):
    def get_venue(self, request, pk, *, admin):
        venue = Venue.objects.select_related("organizer").filter(pk=pk).first()
        if venue is None:
            raise NotFound
        check_organizer_visible(request.user, venue.organizer)
        if admin:
            check_organizer_admin(request.user, venue.organizer)
        return venue

    def get(self, request, pk):
        return Response(VenueSerializer(self.get_venue(request, pk, admin=False)).data)

    def patch(self, request, pk):
        venue = self.get_venue(request, pk, admin=True)
        serializer = VenueSerializer(venue, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def delete(self, request, pk):
        venue = self.get_venue(request, pk, admin=True)
        try:
            with transaction.atomic():
                venue.delete()
        except ProtectedError:
            # Used by an event: deactivate it instead (is_active=false).
            raise ApiError("venue_in_use", status=http.HTTP_409_CONFLICT) from None
        return Response(status=http.HTTP_204_NO_CONTENT)
