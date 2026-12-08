# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Public API routes, mounted under ``api/public/``."""
from django.urls import path

from program.public import (
    ContributionView,
    ContributionWithdrawView,
    PublicPageView,
    RegistrationPageView,
    SubmitContributionView,
)
from program.public_program import PublicProgramView
from registrations import api

urlpatterns = [
    path("directory/", api.DirectoryView.as_view()),
    path("organizers/<slug:slug>/events/", api.OrganizerEventsView.as_view()),
    path("events/<slug:slug>/", api.PublicEventView.as_view()),
    path("events/<slug:slug>/program/", PublicProgramView.as_view()),
    path("events/<slug:slug>/pages/<slug:page>/", PublicPageView.as_view()),
    path("events/<slug:slug>/registrations/", api.RegisterView.as_view()),
    path("events/<slug:slug>/uni-login/", api.UniLoginView.as_view()),
    path("preview/<str:token>/", api.PublicPreviewView.as_view()),
    path("codes/<str:code>/", api.CodeView.as_view()),
    path("registrations/<str:token>/", api.MyRegistrationView.as_view()),
    path(
        "registrations/<str:token>/pages/<slug:page>/",
        RegistrationPageView.as_view(),
    ),
    path(
        "registrations/<str:token>/contributions/",
        SubmitContributionView.as_view(),
    ),
    path(
        "registrations/<str:token>/contributions/<int:item_id>/",
        ContributionView.as_view(),
    ),
    path(
        "registrations/<str:token>/contributions/<int:item_id>/withdraw/",
        ContributionWithdrawView.as_view(),
    ),
    path("registrations/<str:token>/verify/", api.VerifyView.as_view()),
    path("registrations/<str:token>/cancel/", api.CancelView.as_view()),
    path("registrations/<str:token>/answers/", api.AnswerView.as_view()),
    path("registrations/<str:token>/attend/", api.AttendView.as_view()),
    path("registrations/<str:token>/calendar.ics", api.CalendarView.as_view()),
]
