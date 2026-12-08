# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Participant login window, mounted under ``oidc/participant/``."""
from django.urls import path

from participants.views import ParticipantLoginCallbackView, ParticipantLoginStartView

urlpatterns = [
    path("start/", ParticipantLoginStartView.as_view(), name="participant-oidc-start"),
    path(
        "callback/", ParticipantLoginCallbackView.as_view(), name="participant-oidc-callback"
    ),
]
