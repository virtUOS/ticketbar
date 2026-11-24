# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""User search for picking organizer admins and team members.

Privacy: for everyone but system admins, e-mail addresses are only searched
when the query contains "@" (as a prefix of the full address, so only someone
who already knows the address finds it), and are otherwise shown masked
(``a***@domain``).
"""
from django.db.models import Q
from rest_framework import status as http
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from accounts.roles import is_system_admin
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
        sysadmin = is_system_admin(request.user)
        by_email = not sysadmin and "@" in q
        names = Q(username__icontains=q) | Q(first_name__icontains=q) | Q(last_name__icontains=q)
        if sysadmin:
            match = names | Q(email__icontains=q)
        elif by_email:
            match = Q(email__istartswith=q)
        else:
            match = names
        users = oidc_users().filter(match)
        users = users.order_by("last_name", "first_name", "username", "pk")[:MAX_RESULTS]
        entries = [user_entry(u) for u in users]
        if not (sysadmin or by_email):
            for entry in entries:
                entry["email"] = mask_email(entry["email"])
        return Response(entries)


def mask_email(email):
    """``anna@uos.de`` -> ``a***@uos.de``."""
    local, at, domain = (email or "").partition("@")
    if not at:
        return ""
    return f"{local[:1]}***@{domain}"
