# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Public links embedded in mails and calendar entries."""
from django.conf import settings


def manage_url(registration):
    """The participant's "My registration" page (built in plan 1c)."""
    return f"{settings.TICKETBAR_PUBLIC_BASE_URL}/r/{registration.token}"


def verify_url(registration):
    return f"{manage_url(registration)}?verify=1"


def attend_url(registration, yes):
    """"My registration" with the attendance answer preselected (GET changes nothing)."""
    return f"{manage_url(registration)}?attend={1 if yes else 0}"


def answer_url(registration, question_id, index=None):
    """"My registration" with a question (and option index) preselected (GET changes nothing)."""
    url = f"{manage_url(registration)}?q={question_id}"
    return url if index is None else f"{url}&a={index}"


def calendar_file_url(registration):
    return (
        f"{settings.TICKETBAR_PUBLIC_BASE_URL}/api/public/registrations/"
        f"{registration.token}/calendar.ics"
    )
