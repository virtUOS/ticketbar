# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Machine-translation drafts for the bilingual forms of the management SPA.

The package view allows any signed-in user; here only people with a management
role may use it, each with their own rate limit, and a text is capped at the
length the editor sends (``MAX_TRANSLATE_LENGTH`` of ``@basicbar/ui``). Without
a configured provider the package view answers 503 and the SPA hides the
suggestion buttons.
"""
from basicbar_integrations.views import TranslateView
from rest_framework.permissions import BasePermission
from rest_framework.response import Response

from common.throttling import TranslateThrottle
from manage.permissions import has_any_management_role

MAX_TEXT_LENGTH = 5000


class HasManagementRole(BasePermission):
    def has_permission(self, request, view):
        return has_any_management_role(request.user)


class ManageTranslateView(TranslateView):
    permission_classes = [HasManagementRole]
    throttle_classes = [TranslateThrottle]

    def post(self, request):
        if not isinstance(request.data, dict):  # a QueryDict is a dict, too
            return Response({"code": "invalid"}, status=400)
        if len(str(request.data.get("text", ""))) > MAX_TEXT_LENGTH:
            return Response({"code": "too_long"}, status=400)
        return super().post(request)
