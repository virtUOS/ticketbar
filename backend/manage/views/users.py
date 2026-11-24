# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""User search for picking organizer admins and team members."""
from django.db.models import Q
from rest_framework import status as http
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from manage.errors import error
from manage.permissions import has_any_management_role
from manage.serializers.organizers import oidc_users, user_entry
from manage.views.base import ManageAPIView

MIN_QUERY_LENGTH = 3
MAX_RESULTS = 20


class UserSearchView(ManageAPIView):
    def get(self, request):
        if not has_any_management_role(request.user):
            raise PermissionDenied
        q = (request.query_params.get("q") or "").strip()
        if len(q) < MIN_QUERY_LENGTH:
            return error("query_too_short", http.HTTP_400_BAD_REQUEST)
        users = oidc_users().filter(
            Q(username__icontains=q)
            | Q(first_name__icontains=q)
            | Q(last_name__icontains=q)
            | Q(email__icontains=q)
        )
        users = users.order_by("last_name", "first_name", "username", "pk")[:MAX_RESULTS]
        return Response([user_entry(u) for u in users])
