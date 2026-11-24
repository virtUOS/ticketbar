# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Management API (``/api/manage/``)."""
from django.urls import path

from manage.views.organizers import (
    GroupGrantDetailView,
    GroupGrantListView,
    OrganizerAdminDetailView,
    OrganizerAdminListView,
    OrganizerDetailView,
    OrganizerListView,
)
from manage.views.users import UserSearchView
from manage.views.venues import VenueDetailView, VenueListView

app_name = "manage"
urlpatterns = [
    path("organizers/", OrganizerListView.as_view()),
    path("organizers/<slug:slug>/", OrganizerDetailView.as_view()),
    path("organizers/<slug:slug>/admins/", OrganizerAdminListView.as_view()),
    path("organizers/<slug:slug>/admins/<int:user_id>/", OrganizerAdminDetailView.as_view()),
    path("organizers/<slug:slug>/grants/", GroupGrantListView.as_view()),
    path("organizers/<slug:slug>/grants/<int:pk>/", GroupGrantDetailView.as_view()),
    path("venues/", VenueListView.as_view()),
    path("venues/<int:pk>/", VenueDetailView.as_view()),
    path("users/", UserSearchView.as_view()),
]
