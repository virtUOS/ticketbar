# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Base view of the management API.

Session authentication with CSRF enforced on every write, only active,
logged-in users, and errors in the app's ``{"code": ...}`` shape.
"""
from rest_framework.authentication import SessionAuthentication
from rest_framework.exceptions import ParseError
from rest_framework.views import APIView, set_rollback

from manage import errors
from manage.permissions import IsActiveUser


class ManageAPIView(APIView):
    # SessionAuthentication enforces CSRF for unsafe methods and returns
    # no user for inactive accounts.
    authentication_classes = [SessionAuthentication]
    permission_classes = [IsActiveUser]
    BODY_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        # Views read request.data as a mapping: a JSON list/scalar/null body
        # is malformed input (400 invalid_json), not a server error.
        if request.method in self.BODY_METHODS and not isinstance(request.data, dict):
            raise ParseError

    def handle_exception(self, exc):
        response = errors.handle(exc)
        if response is None:
            return super().handle_exception(exc)
        set_rollback()
        response.exception = True
        return response
