# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Program planner: the plan, its rooms and placing items."""
from django.db import transaction
from django.db.models import Max
from django.utils import timezone
from rest_framework import status as http
from rest_framework.exceptions import NotFound
from rest_framework.response import Response

from manage.errors import invalid
from manage.permissions import get_managed_event, get_writable_event
from manage.serializers.program import RoomSerializer
from manage.views.base import ManageAPIView
from program import planning
from program.models import Item, Room
from program.placement import unplace
from registrations.services import RegistrationError, lock_event


class ProgramView(ManageAPIView):
    def get(self, request, pk):
        return Response(planning.plan_payload(get_managed_event(request.user, pk)))

    def patch(self, request, pk):
        event = get_writable_event(request.user, pk)
        planning.set_snap_minutes(event, request.data.get("snap_minutes"))
        return Response(planning.plan_payload(event))


class ItemPlacementView(ManageAPIView):
    def patch(self, request, pk, iid):
        event = get_writable_event(request.user, pk)
        if not Item.objects.filter(event=event, pk=iid).exists():
            raise NotFound
        data = request.data
        try:
            planning.place(
                event,
                iid,
                version=data.get("version"),
                date=data.get("date"),
                start_time=data.get("start_time"),
                room_id=data.get("room"),
                plenary=data.get("plenary"),
            )
        except RegistrationError as exc:
            if exc.code == "not_found":  # deleted between the check and the lock
                raise NotFound from None
            raise
        event.refresh_from_db()
        return Response(planning.plan_payload(event))


class SuggestionView(ManageAPIView):
    def get(self, request, pk):
        return Response(planning.suggestion(get_managed_event(request.user, pk)))


class ApplyView(ManageAPIView):
    def post(self, request, pk):
        event = get_writable_event(request.user, pk)
        try:
            planning.apply_placements(event, request.data.get("placements"))
        except RegistrationError as exc:
            if exc.code == "not_found":
                raise NotFound from None
            raise
        event.refresh_from_db()
        return Response(planning.plan_payload(event))


class PublishView(ManageAPIView):
    def post(self, request, pk):
        event = get_writable_event(request.user, pk)
        planning.set_published(event, request.data.get("published"))
        event.refresh_from_db()
        return Response(planning.plan_payload(event))


# --- Rooms (like the tracks) -------------------------------------------------


def _validated(data, *, partial=False):
    serializer = RoomSerializer(data=data, partial=partial)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


def _save(room, data):
    for name, value in data.items():
        setattr(room, name, value)
    room.save()
    return room


def _listing(event):
    return Response(RoomSerializer(event.rooms.order_by("position", "id"), many=True).data)


def _room(event, rid):
    room = Room.objects.filter(event=event, pk=rid).first()
    if room is None:
        raise NotFound
    return room


class RoomListView(ManageAPIView):
    def get(self, request, pk):
        return _listing(get_managed_event(request.user, pk))

    def post(self, request, pk):
        event = get_writable_event(request.user, pk)
        data = _validated(request.data)
        last = event.rooms.aggregate(last=Max("position"))["last"]
        room = Room(event=event, position=0 if last is None else last + 1)
        return Response(RoomSerializer(_save(room, data)).data, status=http.HTTP_201_CREATED)


class RoomDetailView(ManageAPIView):
    def patch(self, request, pk, rid):
        event = get_writable_event(request.user, pk)
        room = _room(event, rid)
        data = _validated(request.data, partial=True)
        return Response(RoomSerializer(_save(room, data)).data)

    def delete(self, request, pk, rid):
        """Take the room's items out of the plan, then delete the room."""
        event = get_writable_event(request.user, pk)
        _room(event, rid)
        with transaction.atomic():
            locked = lock_event(event.pk)
            room = _room(event, rid)
            count = unplace(
                Item.objects.filter(event=event, room=room),
                published=locked.program_published,
                now=timezone.now(),
            )
            room.delete()
        return Response({"unplaced": count})


class RoomOrderView(ManageAPIView):
    def post(self, request, pk):
        event = get_writable_event(request.user, pk)
        ids = request.data.get("ids")
        existing = set(event.rooms.values_list("pk", flat=True))
        if (
            not isinstance(ids, list)
            or not all(isinstance(i, int) and not isinstance(i, bool) for i in ids)
            or len(set(ids)) != len(ids)
            or set(ids) != existing
        ):
            return invalid({"ids": ["invalid"]})
        with transaction.atomic():
            for position, room_id in enumerate(ids):
                Room.objects.filter(event=event, pk=room_id).update(position=position)
        return _listing(event)


class NotifyScheduleView(ManageAPIView):
    def post(self, request, pk):
        event = get_writable_event(request.user, pk)
        return Response({"sent": planning.notify_schedule(event, actor=request.user)})
