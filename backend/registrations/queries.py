# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Read-only queries about registrations shared by mails and the public API."""
from bisect import bisect_left
from collections import defaultdict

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


def waitlist_positions(registrations):
    """``waitlist_position`` for many registrations in one query.

    Returns ``{registration id: position}`` for the waitlisted ones among
    ``registrations`` (which need ``event`` loaded or cheaply loadable).
    """
    waiting = [r for r in registrations if r.status == WAITLISTED]
    if not waiting:
        return {}
    quota_ids = {r.quota_id for r in waiting}
    eligible = defaultdict(list)
    rows = (
        Registration.objects.filter(quota_id__in=quota_ids, status=WAITLISTED)
        .order_by("created_at", "id")
        .values_list(
            "quota_id",
            "created_at",
            "id",
            "email_verified_at",
            "event__require_email_verification",
        )
    )
    for quota_id, created_at, pk, verified_at, needs_verification in rows:
        if verified_at is not None or not needs_verification:
            eligible[quota_id].append((created_at, pk))
    return {
        r.pk: bisect_left(eligible[r.quota_id], (r.created_at, r.pk)) + 1 for r in waiting
    }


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
