# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Info pages of an event: list, create, edit, delete and reorder."""
from django.db import IntegrityError, transaction
from django.db.models import Max
from rest_framework import status as http
from rest_framework.exceptions import NotFound
from rest_framework.response import Response

from manage.errors import ApiError, invalid
from manage.permissions import get_managed_event, get_writable_event
from manage.serializers.pages import PageSerializer
from manage.views.base import ManageAPIView
from program.models import Page


def _validated(data, *, partial=False):
    serializer = PageSerializer(data=data, partial=partial)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


def _slug_taken():
    return ApiError("page_slug_taken", status=http.HTTP_409_CONFLICT, fields={"slug": ["page_slug_taken"]})


def _save(page, data):
    """Apply ``data`` and save (plain ``save()``: it sanitises the bodies)."""
    for name, value in data.items():
        setattr(page, name, value)
    clash = Page.objects.filter(event=page.event, slug=page.slug).exclude(pk=page.pk)
    if clash.exists():
        raise _slug_taken()
    try:
        with transaction.atomic():
            page.save()
    except IntegrityError as exc:
        raise _slug_taken() from exc
    return page


def _listing(event):
    return Response(PageSerializer(event.pages.order_by("position", "id"), many=True).data)


class PageListView(ManageAPIView):
    def get(self, request, pk):
        return _listing(get_managed_event(request.user, pk))

    def post(self, request, pk):
        event = get_writable_event(request.user, pk)
        data = _validated(request.data)
        last = event.pages.aggregate(last=Max("position"))["last"]
        page = Page(event=event, position=0 if last is None else last + 1)
        return Response(PageSerializer(_save(page, data)).data, status=http.HTTP_201_CREATED)


class PageDetailView(ManageAPIView):
    @staticmethod
    def _page(event, pid):
        page = Page.objects.filter(event=event, pk=pid).first()
        if page is None:
            raise NotFound
        return page

    def patch(self, request, pk, pid):
        event = get_writable_event(request.user, pk)
        page = self._page(event, pid)
        data = _validated(request.data, partial=True)
        return Response(PageSerializer(_save(page, data)).data)

    def delete(self, request, pk, pid):
        event = get_writable_event(request.user, pk)
        self._page(event, pid).delete()
        return Response(status=http.HTTP_204_NO_CONTENT)


class PageOrderView(ManageAPIView):
    def post(self, request, pk):
        event = get_writable_event(request.user, pk)
        ids = request.data.get("ids") if isinstance(request.data, dict) else None
        existing = set(event.pages.values_list("pk", flat=True))
        if (
            not isinstance(ids, list)
            or not all(isinstance(i, int) and not isinstance(i, bool) for i in ids)
            or len(set(ids)) != len(ids)
            or set(ids) != existing
        ):
            return invalid({"ids": ["invalid"]})
        with transaction.atomic():
            for position, page_id in enumerate(ids):
                Page.objects.filter(event=event, pk=page_id).update(position=position)
        return _listing(event)
