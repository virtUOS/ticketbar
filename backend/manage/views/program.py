# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Tracks of an event: list, create, edit, delete and reorder."""
from django.db import transaction
from django.db.models import Max
from django.http import HttpResponse
from django.utils import timezone, translation
from django.utils.translation import pgettext
from rest_framework import status as http
from rest_framework.exceptions import NotFound
from rest_framework.response import Response

from manage import exports
from manage.errors import ApiError, invalid
from manage.permissions import get_managed_event, get_writable_event
from manage.serializers.program import (
    ItemPatchSerializer,
    ItemWriteSerializer,
    TrackSerializer,
    item_entry,
)
from manage.views.base import ManageAPIView
from manage.views.registrations import _export_language
from program import services
from program.models import Item, Track
from program.placement import change_snapshot, mark_changed
from registrations.services import RegistrationError, lock_event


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


NOTE_MAX = 2000


def _items(event):
    return (
        Item.objects.filter(event=event)
        .select_related("submitted_by")
        .prefetch_related("contributors")
        .order_by("id")
    )


def _item(event, iid):
    item = _items(event).filter(pk=iid).first()
    if item is None:
        raise NotFound
    return item


def _entry(event, iid):
    return Response(item_entry(_item(event, iid)))


def _filtered(event, params):
    items = _items(event)
    for name, choices in (("status", Item.Status.values), ("kind", Item.Kind.values)):
        value = params.get(name)
        if value:
            if value not in choices:
                raise RegistrationError("invalid", fields={name: ["invalid"]})
            items = items.filter(**{name: value})
    track = params.get("track")
    if track:
        if not track.isdigit():
            raise RegistrationError("invalid", fields={"track": ["invalid"]})
        items = items.filter(track_id=int(track))
    return items


class ItemListView(ManageAPIView):
    def get(self, request, pk):
        event = get_managed_event(request.user, pk)
        return Response(
            {
                "items": [item_entry(i) for i in _filtered(event, request.query_params)],
                "pending_notifications": services.pending_notifications(event).count(),
            }
        )

    def post(self, request, pk):
        event = get_writable_event(request.user, pk)
        serializer = ItemWriteSerializer(data=request.data, context={"event": event})
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            item = Item(
                event=event,
                status=Item.Status.ACCEPTED,
                **serializer.validated_data,
            )
            item.plenary = item.kind == Item.Kind.BREAK
            item.save()
            services.replace_contributors(item, request.data.get("contributors"))
        return Response(item_entry(_item(event, item.pk)), status=http.HTTP_201_CREATED)


class ItemDetailView(ManageAPIView):
    def patch(self, request, pk, iid):
        """Edit the team fields; never touches status, decision or submitter.

        The row is re-read under lock (event first, global order) and only
        the sent columns are saved, so a parallel decision or notification
        is never overwritten.
        """
        event = get_writable_event(request.user, pk)
        _item(event, iid)  # 404 before validation
        serializer = ItemPatchSerializer(
            data=request.data, partial=True, context={"event": event}
        )
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        with transaction.atomic():
            locked = lock_event(event.pk)
            item = Item.objects.select_for_update().get(pk=iid, event=event)
            if "kind" in data and data["kind"] != item.kind:
                return invalid({"kind": ["invalid"]})
            before = change_snapshot(item)
            fields = [name for name in data if name != "kind"]
            for name in fields:
                setattr(item, name, data[name])
            if not (item.title_de or item.title_en):
                return invalid({"title_de": ["required"]})
            item.version += 1
            mark_changed(
                item, before, published=locked.program_published, now=timezone.now()
            )
            item.save(update_fields=[*fields, "version", "changed_at", "updated_at"])
            if "contributors" in request.data:
                services.replace_contributors(item, request.data["contributors"])
        return _entry(event, iid)

    def delete(self, request, pk, iid):
        event = get_writable_event(request.user, pk)
        item = _item(event, iid)
        if item.submitted_by_id is not None:
            raise ApiError("item_is_submission", status=http.HTTP_409_CONFLICT)
        item.delete()
        return Response(status=http.HTTP_204_NO_CONTENT)


class ItemDecideView(ManageAPIView):
    def post(self, request, pk, iid):
        event = get_writable_event(request.user, pk)
        item = _item(event, iid)
        services.decide(item, request.data.get("decision"), actor=request.user)
        return _entry(event, iid)


class ItemNotifyView(ManageAPIView):
    def post(self, request, pk):
        event = get_writable_event(request.user, pk)
        notes = {}
        for lang in ("de", "en"):
            value = request.data.get(f"note_{lang}", "")
            if not isinstance(value, str) or len(value.strip()) > NOTE_MAX:
                return invalid({f"note_{lang}": ["invalid"]})
            notes[lang] = value.strip()
        sent = services.notify_decisions(event, note_by_lang=notes, actor=request.user)
        return Response({"sent": sent})


def _placement_cells(item, lang, plenary):
    """Day, start and room (in ``lang``) of a placed item, else empty."""
    if not item.is_placed:
        return ["", "", ""]
    if item.plenary:
        where = plenary
    else:
        other = "en" if lang == "de" else "de"
        where = getattr(item.room, f"name_{lang}", "") or getattr(item.room, f"name_{other}", "")
    return [item.date.isoformat(), item.start_time.strftime("%H:%M"), where]


class ItemExportView(ManageAPIView):
    def get(self, request, pk):
        event = get_managed_event(request.user, pk)
        lang = _export_language(request)
        with translation.override(lang):
            header = [
                pgettext("export column", "ID"),
                pgettext("export column", "Type"),
                pgettext("export column", "Status"),
                pgettext("export column", "Title"),
                pgettext("export column", "Track"),
                pgettext("export column", "Duration (min)"),
                pgettext("export column", "Day"),
                pgettext("export column", "Start"),
                pgettext("export column", "Room"),
                pgettext("export column", "Contributors"),
                pgettext("export column", "Submitted by"),
                pgettext("export column", "Email"),
                pgettext("export column", "Abstract"),
            ]
            labels = {
                "session": pgettext("export value", "Session"),
                "break": pgettext("export value", "Break"),
                "submitted": pgettext("export value", "Submitted"),
                "accepted": pgettext("export value", "Accepted"),
                "rejected": pgettext("export value", "Rejected"),
                "withdrawn": pgettext("export value", "Withdrawn"),
            }
            plenary = pgettext("export value", "Plenary")
        rows = []
        for item in _items(event).select_related("track", "room"):
            reg = item.submitted_by
            people = "; ".join(
                f"{c.name} ({c.affiliation})" if c.affiliation else c.name
                for c in item.contributors.all()
            )
            rows.append(
                [
                    item.pk,
                    labels[item.kind],
                    labels[item.status],
                    item.title_de or item.title_en,
                    (item.track.name_de or item.track.name_en) if item.track else "",
                    item.duration_minutes,
                    *_placement_cells(item, lang, plenary),
                    people,
                    reg.name if reg else "",
                    reg.email if reg else "",
                    item.abstract_de or item.abstract_en,
                ]
            )
        body = [[exports.safe_cell(v) for v in row] for row in rows]
        response = HttpResponse(
            exports.to_csv([exports.safe_cell(h) for h in header], body),
            content_type="text/csv; charset=utf-8",
        )
        filename = f"{event.slug}-beitraege-{timezone.localdate().isoformat()}.csv"
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response
