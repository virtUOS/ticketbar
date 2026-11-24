# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Public links embedded in mails and calendar entries."""
from django.conf import settings


def manage_url(registration):
    """The participant's "My registration" page (built in plan 1c)."""
    return f"{settings.TICKETBAR_PUBLIC_BASE_URL}/r/{registration.token}"


def verify_url(registration):
    return f"{manage_url(registration)}?verify=1"
