# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""The question library: system admins write, event teams read and copy."""
from django.db.models import Max
from rest_framework import status as http
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.response import Response

from accounts.roles import is_system_admin
from events.models import QuestionTemplate
from manage.permissions import has_any_management_role, require_system_admin
from manage.serializers.question_templates import QuestionTemplateSerializer
from manage.views.base import ManageAPIView
from manage.views.events import _save_question, _validated


def _response(request, template, status=http.HTTP_200_OK):
    template = QuestionTemplate.objects.select_related("updated_by").get(pk=template.pk)
    return Response(QuestionTemplateSerializer(template, context={"request": request}).data, status=status)


class QuestionTemplateListView(ManageAPIView):
    def get(self, request):
        templates = QuestionTemplate.objects.select_related("updated_by")
        if not is_system_admin(request.user):
            if not has_any_management_role(request.user):
                raise PermissionDenied
            templates = templates.filter(is_active=True)
        return Response(QuestionTemplateSerializer(
                templates.order_by("position", "id"), many=True, context={"request": request}
            ).data)

    def post(self, request):
        require_system_admin(request.user)
        data = dict(_validated(QuestionTemplateSerializer, request.data))
        if "position" not in data:
            last = QuestionTemplate.objects.aggregate(last=Max("position"))["last"]
            data["position"] = 0 if last is None else last + 1
        data["updated_by"] = request.user
        template = _save_question(QuestionTemplate(), data)
        return _response(request, template, http.HTTP_201_CREATED)


class QuestionTemplateDetailView(ManageAPIView):
    @staticmethod
    def get_template(pk):
        template = QuestionTemplate.objects.filter(pk=pk).first()
        if template is None:
            raise NotFound
        return template

    def patch(self, request, pk):
        require_system_admin(request.user)
        template = self.get_template(pk)
        data = dict(_validated(QuestionTemplateSerializer, request.data, partial=True))
        data["updated_by"] = request.user
        return _response(request, _save_question(template, data))

    def delete(self, request, pk):
        require_system_admin(request.user)
        self.get_template(pk).delete()
        return Response(status=http.HTTP_204_NO_CONTENT)
