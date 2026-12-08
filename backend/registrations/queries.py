# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Read-only queries about registrations shared by mails and the public API."""
from collections import defaultdict

from django.db.models import F, Q, Sum

from events.models import Quota
from registrations.engine.allocation import WaitEntry, waiting_order
from registrations.engine.status import CONFIRMED, HOLDS_SEAT, PENDING, WAITLISTED
from registrations.models import Registration

USAGE_KEYS = ("held", "confirmed", "pending", "waitlisted")


def _positions(event_ids):
    """``{registration id: 1-based position}`` of the eligible waiters of the events.

    The position follows the promotion order of ``engine.allocation`` (a quota's
    own waiters first, then those of other public quotas), counting only
    eligible waiters. Unverified waiters (when the event requires
    verification) get no entry.
    """
    event_ids = set(event_ids)
    rows = (
        Registration.objects.filter(event_id__in=event_ids, status=WAITLISTED)
        .order_by("created_at", "id")
        .values_list(
            "event_id",
            "id",
            "quota_id",
            "email_verified_at",
            "event__require_email_verification",
        )
    )
    waiting = defaultdict(list)
    for event_id, pk, quota_id, verified_at, needs_verification in rows:
        eligible = verified_at is not None or not needs_verification
        waiting[event_id].append(WaitEntry(pk, quota_id, 1, eligible))
    quotas = defaultdict(list)
    # (id, is_public): mirrors allocation.is_public
    for event_id, quota_id, access, uni_only in Quota.objects.filter(
        event_id__in=waiting.keys()
    ).order_by("position", "id").values_list("event_id", "id", "access", "uni_only"):
        quotas[event_id].append((quota_id, access == Quota.Access.PUBLIC and not uni_only))
    positions = {}
    for event_id, waitlist in waiting.items():
        order = waiting_order(quotas[event_id], waitlist)
        positions.update({pk: i for i, pk in enumerate(order, start=1)})
    return positions


def waitlist_position(registration):
    """1-based place of a waiting registration in the promotion order.

    Counts all eligible waiters ahead of it, across public quotas (see
    ``_positions``). ``None`` for unverified waiters and non-waiting ones.
    """
    if registration.status != WAITLISTED:
        return None
    return _positions([registration.event_id]).get(registration.pk)


def waitlist_positions(registrations):
    """``waitlist_position`` for many registrations in two queries.

    Returns ``{registration id: position}`` for the waitlisted, eligible ones
    among ``registrations``.
    """
    waiting = [r for r in registrations if r.status == WAITLISTED]
    if not waiting:
        return {}
    positions = _positions({r.event_id for r in waiting})
    return {r.pk: positions[r.pk] for r in waiting if r.pk in positions}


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
