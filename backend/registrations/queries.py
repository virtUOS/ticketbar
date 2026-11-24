# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Read-only queries about registrations shared by mails and the public API."""
from registrations.engine.status import WAITLISTED
from registrations.models import Registration


def waitlist_position(registration):
    """1-based place among eligible waiters of the same quota.

    Ordered by (created_at, id); with e-mail verification required only
    verified waiters count as ahead.
    """
    waiters = Registration.objects.filter(
        quota_id=registration.quota_id, status=WAITLISTED
    )
    if registration.event.require_email_verification:
        waiters = waiters.filter(email_verified_at__isnull=False)
    ahead = [
        (created_at, pk)
        for created_at, pk in waiters.values_list("created_at", "id")
        if (created_at, pk) < (registration.created_at, registration.pk)
    ]
    return len(ahead) + 1
