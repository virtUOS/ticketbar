# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Management API (``/api/manage/``)."""
from django.urls import path

from manage.views.codes import CodeDetailView, CodeListView, CodeSendView
from manage.views.events import (
    EventCancelView,
    EventCopyView,
    EventDetailView,
    EventListView,
    EventLockView,
    EventPreviewTokenView,
    EventStatusView,
    QuestionDetailView,
    QuestionListView,
    QuotaDetailView,
    QuotaListView,
)
from manage.views.folders import FolderDetailView, FolderListView
from manage.views.inquiries import InquiryListView
from manage.views.members import (
    MemberDetailView,
    MemberInvitationResendView,
    MemberInvitationView,
    MemberListView,
)
from manage.views.messages import MessageDetailView, MessageListView
from manage.views.organizers import (
    LoginRuleDetailView,
    LoginRuleListView,
    OrganizerDetailView,
    OrganizerListView,
)
from manage.views.pages import PageDetailView, PageListView, PageOrderView
from manage.views.planning import (
    ApplyView,
    ItemPlacementView,
    NotifyScheduleView,
    ProgramView,
    PublishView,
    RoomDetailView,
    RoomListView,
    RoomOrderView,
    SuggestionView,
)
from manage.views.program import (
    ItemDecideView,
    ItemDetailView,
    ItemExportView,
    ItemListView,
    ItemNotifyView,
    TrackDetailView,
    TrackListView,
    TrackOrderView,
)
from manage.views.question_templates import QuestionTemplateDetailView, QuestionTemplateListView
from manage.views.registrations import (
    ACTIONS,
    RegistrationActionView,
    RegistrationBulkView,
    RegistrationDetailView,
    RegistrationExportView,
    RegistrationListView,
    RegistrationNoteView,
)
from manage.views.team import (
    InvitationAcceptView,
    InvitationInfoView,
    TeamInvitationView,
    TeamMemberView,
    TeamView,
)
from manage.views.users import UserSearchView
from manage.views.venues import VenueDetailView, VenueListView

app_name = "manage"
urlpatterns = [
    path("organizers/", OrganizerListView.as_view()),
    path("organizers/<slug:slug>/", OrganizerDetailView.as_view()),
    path("organizers/<slug:slug>/members/", MemberListView.as_view()),
    path("organizers/<slug:slug>/members/<int:user_id>/", MemberDetailView.as_view()),
    path("organizers/<slug:slug>/invitations/<int:iid>/", MemberInvitationView.as_view()),
    path(
        "organizers/<slug:slug>/invitations/<int:iid>/resend/",
        MemberInvitationResendView.as_view(),
    ),
    path("organizers/<slug:slug>/rules/", LoginRuleListView.as_view()),
    path("organizers/<slug:slug>/rules/<int:pk>/", LoginRuleDetailView.as_view()),
    path("folders/", FolderListView.as_view()),
    path("folders/<int:pk>/", FolderDetailView.as_view()),
    path("venues/", VenueListView.as_view()),
    path("venues/<int:pk>/", VenueDetailView.as_view()),
    path("question-templates/", QuestionTemplateListView.as_view()),
    path("question-templates/<int:pk>/", QuestionTemplateDetailView.as_view()),
    path("users/", UserSearchView.as_view()),
    path("events/", EventListView.as_view()),
    path("events/<int:pk>/", EventDetailView.as_view()),
    path("events/<int:pk>/preview-token/", EventPreviewTokenView.as_view()),
    *[
        path(f"events/<int:pk>/{name}/", EventStatusView.as_view(transition=name))
        for name in ("publish", "pause", "resume", "end")
    ],
    path("events/<int:pk>/cancel/", EventCancelView.as_view()),
    path("events/<int:pk>/lock/", EventLockView.as_view(locked=True)),
    path("events/<int:pk>/unlock/", EventLockView.as_view(locked=False)),
    path("events/<int:pk>/copy/", EventCopyView.as_view()),
    path("events/<int:pk>/quotas/", QuotaListView.as_view()),
    path("events/<int:pk>/quotas/<int:qid>/", QuotaDetailView.as_view()),
    path("events/<int:pk>/questions/", QuestionListView.as_view()),
    path("events/<int:pk>/questions/<int:qid>/", QuestionDetailView.as_view()),
    path("events/<int:pk>/questions/<int:qid>/inquiries/", InquiryListView.as_view()),
    path("events/<int:pk>/pages/", PageListView.as_view()),
    path("events/<int:pk>/pages/order/", PageOrderView.as_view()),
    path("events/<int:pk>/pages/<int:pid>/", PageDetailView.as_view()),
    path("events/<int:pk>/tracks/", TrackListView.as_view()),
    path("events/<int:pk>/tracks/order/", TrackOrderView.as_view()),
    path("events/<int:pk>/tracks/<int:tid>/", TrackDetailView.as_view()),
    path("events/<int:pk>/items/", ItemListView.as_view()),
    path("events/<int:pk>/items/notify/", ItemNotifyView.as_view()),
    path("events/<int:pk>/items/export.csv", ItemExportView.as_view()),
    path("events/<int:pk>/items/<int:iid>/", ItemDetailView.as_view()),
    path("events/<int:pk>/items/<int:iid>/decide/", ItemDecideView.as_view()),
    path("events/<int:pk>/items/<int:iid>/placement/", ItemPlacementView.as_view()),
    path("events/<int:pk>/program/", ProgramView.as_view()),
    path("events/<int:pk>/program/suggestion/", SuggestionView.as_view()),
    path("events/<int:pk>/program/apply/", ApplyView.as_view()),
    path("events/<int:pk>/program/publish/", PublishView.as_view()),
    path("events/<int:pk>/program/notify-schedule/", NotifyScheduleView.as_view()),
    path("events/<int:pk>/rooms/", RoomListView.as_view()),
    path("events/<int:pk>/rooms/order/", RoomOrderView.as_view()),
    path("events/<int:pk>/rooms/<int:rid>/", RoomDetailView.as_view()),
    path("events/<int:pk>/codes/", CodeListView.as_view()),
    path("events/<int:pk>/codes/send/", CodeSendView.as_view()),
    path("events/<int:pk>/codes/<int:cid>/", CodeDetailView.as_view()),
    path("events/<int:pk>/messages/", MessageListView.as_view()),
    path("events/<int:pk>/messages/<int:mid>/", MessageDetailView.as_view()),
    path("events/<int:pk>/team/", TeamView.as_view()),
    path("events/<int:pk>/team/<int:user_id>/", TeamMemberView.as_view()),
    path("events/<int:pk>/team/invitations/<int:iid>/", TeamInvitationView.as_view()),
    path("events/<int:pk>/registrations/", RegistrationListView.as_view()),
    path("events/<int:pk>/registrations/bulk/", RegistrationBulkView.as_view()),
    path("events/<int:pk>/registrations/<int:rid>/", RegistrationDetailView.as_view()),
    *[
        path(
            f"events/<int:pk>/registrations/<int:rid>/{name}/",
            RegistrationActionView.as_view(operation=name),
        )
        for name in ACTIONS
    ],
    path("events/<int:pk>/registrations/<int:rid>/notes/", RegistrationNoteView.as_view()),
    path("events/<int:pk>/export.csv", RegistrationExportView.as_view(fmt="csv")),
    path("events/<int:pk>/export.xlsx", RegistrationExportView.as_view(fmt="xlsx")),
    path("invitations/<str:token>/", InvitationInfoView.as_view()),
    path("invitations/<str:token>/accept/", InvitationAcceptView.as_view()),
]
