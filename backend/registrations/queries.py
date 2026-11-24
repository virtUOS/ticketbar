# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Read-only queries about registrations shared by mails and the public API."""
from django.db.models import F, Q, Sum

from registrations.engine.status import CONFIRMED, HOLDS_SEAT, PENDING, WAITLISTED
from registrations.models import Registration

USAGE_KEYS = ("held", "confirmed", "pending", "waitlisted")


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


def quota_usage(event_ids):
    """Seats per quota of the given events, in one aggregate query.

    Returns ``{quota_id: {"held", "confirmed", "pending", "waitlisted"}}``;
    every number counts seats (1 + companions). Quotas without registrations
    are missing; use ``usage_of`` for zero defaults.
    """
    seats = F("companions") + 1

    def total(condition):
        return Sum(seats, filter=condition, default=0)

    rows = (
        Registration.objects.filter(event_id__in=list(event_ids))
        .order_by()
        .values("quota_id")
        .annotate(
            held=total(Q(status__in=HOLDS_SEAT)),
            confirmed=total(Q(status=CONFIRMED)),
            pending=total(Q(status=PENDING)),
            waitlisted=total(Q(status=WAITLISTED)),
        )
    )
    return {row["quota_id"]: {k: row[k] for k in USAGE_KEYS} for row in rows}


def usage_of(usage, quota_id):
    return usage.get(quota_id) or dict.fromkeys(USAGE_KEYS, 0)
