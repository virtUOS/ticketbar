# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Organizer folders: any management role reads, system admins write."""
from django.db import transaction
from django.db.models import Count
from django.db.models.deletion import ProtectedError
from rest_framework import status as http
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.response import Response

from manage.errors import ApiError
from manage.permissions import has_any_management_role, require_system_admin
from manage.serializers.folders import FolderSerializer
from manage.views.base import ManageAPIView
from organizers.models import OrganizerFolder


def _queryset():
    return OrganizerFolder.objects.annotate(
        children_count=Count("children", distinct=True),
        organizers_count=Count("organizers", distinct=True),
    )


def _response(folder, status=http.HTTP_200_OK):
    return Response(FolderSerializer(_queryset().get(pk=folder.pk)).data, status=status)


class FolderListView(ManageAPIView):
    def get(self, request):
        if not has_any_management_role(request.user):
            raise PermissionDenied
        return Response(FolderSerializer(_queryset().order_by("name", "pk"), many=True).data)

    def post(self, request):
        require_system_admin(request.user)
        serializer = FolderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return _response(serializer.save(), http.HTTP_201_CREATED)


class FolderDetailView(ManageAPIView):
    @staticmethod
    def get_folder(pk):
        folder = OrganizerFolder.objects.filter(pk=pk).first()
        if folder is None:
            raise NotFound
        return folder

    def patch(self, request, pk):
        require_system_admin(request.user)
        serializer = FolderSerializer(self.get_folder(pk), data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        return _response(serializer.save())

    def delete(self, request, pk):
        require_system_admin(request.user)
        folder = self.get_folder(pk)
        try:
            with transaction.atomic():
                folder.delete()
        except ProtectedError:
            raise ApiError("folder_not_empty", status=http.HTTP_409_CONFLICT) from None
        return Response(status=http.HTTP_204_NO_CONTENT)
