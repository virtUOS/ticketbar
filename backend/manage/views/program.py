# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Tracks of an event: list, create, edit, delete and reorder."""
from django.db import transaction
from django.db.models import Max
from rest_framework import status as http
from rest_framework.exceptions import NotFound
from rest_framework.response import Response

from manage.errors import invalid
from manage.permissions import get_managed_event, get_writable_event
from manage.serializers.program import TrackSerializer
from manage.views.base import ManageAPIView
from program.models import Track


def _validated(data, *, partial=False):
    serializer = TrackSerializer(data=data, partial=partial)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


def _save(track, data):
    for name, value in data.items():
        setattr(track, name, value)
    track.save()
    return track


def _listing(event):
    return Response(TrackSerializer(event.tracks.order_by("position", "id"), many=True).data)


class TrackListView(ManageAPIView):
    def get(self, request, pk):
        return _listing(get_managed_event(request.user, pk))

    def post(self, request, pk):
        event = get_writable_event(request.user, pk)
        data = _validated(request.data)
        last = event.tracks.aggregate(last=Max("position"))["last"]
        track = Track(event=event, position=0 if last is None else last + 1)
        return Response(TrackSerializer(_save(track, data)).data, status=http.HTTP_201_CREATED)


class TrackDetailView(ManageAPIView):
    @staticmethod
    def _track(event, tid):
        track = Track.objects.filter(event=event, pk=tid).first()
        if track is None:
            raise NotFound
        return track

    def patch(self, request, pk, tid):
        event = get_writable_event(request.user, pk)
        track = self._track(event, tid)
        data = _validated(request.data, partial=True)
        return Response(TrackSerializer(_save(track, data)).data)

    def delete(self, request, pk, tid):
        event = get_writable_event(request.user, pk)
        self._track(event, tid).delete()
        return Response(status=http.HTTP_204_NO_CONTENT)


class TrackOrderView(ManageAPIView):
    def post(self, request, pk):
        event = get_writable_event(request.user, pk)
        ids = request.data.get("ids")
        existing = set(event.tracks.values_list("pk", flat=True))
        if (
            not isinstance(ids, list)
            or not all(isinstance(i, int) and not isinstance(i, bool) for i in ids)
            or len(set(ids)) != len(ids)
            or set(ids) != existing
        ):
            return invalid({"ids": ["invalid"]})
        with transaction.atomic():
            for position, track_id in enumerate(ids):
                Track.objects.filter(event=event, pk=track_id).update(position=position)
        return _listing(event)
