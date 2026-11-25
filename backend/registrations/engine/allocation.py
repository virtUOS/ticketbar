# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Seat allocation rules (pure Python, no Django)."""

from dataclasses import dataclass, replace
from datetime import datetime

from .status import CONFIRMED, PENDING, WAITLISTED


@dataclass(frozen=True)
class QuotaState:
    id: int
    access: str  # "public" | "code"
    opens_at: datetime | None
    closes_at: datetime | None
    seats: int
    acceptance: str  # "auto" | "review" | "auto_until"
    auto_limit: int | None
    when_full: str  # "waitlist" | "closed"
    held: int  # seats (incl. companions) with a status in HOLDS_SEAT
    confirmed: int  # of which CONFIRMED


@dataclass(frozen=True)
class WaitEntry:
    registration_id: int
    quota_id: int
    size: int
    eligible: bool  # False: e-mail not yet verified


@dataclass(frozen=True)
class Decision:
    quota_id: int | None
    status: str | None  # None = rejected
    reason: str | None  # "no_open_quota" | "full_closed" | None


def is_open(q: QuotaState, now: datetime) -> bool:
    return (q.opens_at is None or q.opens_at <= now) and (q.closes_at is None or now < q.closes_at)


def choose_quota(
    quotas: list[QuotaState],
    now: datetime,
    code_quota_id: int | None,
    size: int = 1,
) -> QuotaState | None:
    if code_quota_id is not None:
        for q in quotas:
            if q.id == code_quota_id:
                return q if is_open(q, now) else None
        return None
    candidates = [q for q in quotas if q.access == "public" and is_open(q, now)]
    # stable sort: ties keep input order; closes_at None counts as infinity
    candidates.sort(key=lambda q: (q.closes_at is None, q.closes_at or now))
    for q in candidates:
        if q.seats - q.held >= size:
            return q
    for q in candidates:
        if q.when_full == "waitlist":
            return q
    return candidates[0] if candidates else None


def _status_for(q: QuotaState, size: int) -> str:
    if q.acceptance == "auto":
        return CONFIRMED
    if (
        q.acceptance == "auto_until"
        and q.auto_limit is not None
        and q.confirmed + size <= q.auto_limit
    ):
        return CONFIRMED
    return PENDING


def decide(q: QuotaState, size: int) -> Decision:
    if size <= q.seats - q.held:
        return Decision(q.id, _status_for(q, size), None)
    if q.when_full == "waitlist":
        return Decision(q.id, WAITLISTED, None)
    return Decision(None, None, "full_closed")


def _candidates(
    quota_id: int, is_public: bool, waitlist: list[WaitEntry], public_ids: set[int]
) -> list[WaitEntry]:
    """Waiters considered for ``quota_id``: its own first, then other public quotas'."""
    candidates = [w for w in waitlist if w.quota_id == quota_id]
    if is_public:
        candidates += [w for w in waitlist if w.quota_id != quota_id and w.quota_id in public_ids]
    return candidates


def waiting_order(quotas: list[tuple[int, str]], waitlist: list[WaitEntry]) -> list[int]:
    """Registration ids of the eligible waiters in the order ``promotions`` tries them.

    ``quotas`` is ``[(quota_id, access), ...]`` in quota order; ``waitlist`` is in
    (created_at, id) order. Each waiter appears once, at its first consideration.
    """
    public_ids = {qid for qid, access in quotas if access == "public"}
    order: list[int] = []
    seen: set[int] = set()
    for quota_id, access in quotas:
        for w in _candidates(quota_id, access == "public", waitlist, public_ids):
            if w.eligible and w.registration_id not in seen:
                seen.add(w.registration_id)
                order.append(w.registration_id)
    return order


def promotions(quotas: list[QuotaState], waitlist: list[WaitEntry]) -> list[tuple[int, int, str]]:
    """Return [(registration_id, quota_id, new_status), ...] for waiters moving up."""
    public_ids = {q.id for q in quotas if q.access == "public"}
    result: list[tuple[int, int, str]] = []
    promoted: set[int] = set()
    for q in quotas:
        for w in _candidates(q.id, q.access == "public", waitlist, public_ids):
            if not w.eligible or w.registration_id in promoted:
                continue
            if w.size > q.seats - q.held:
                break  # no overtaking
            status = _status_for(q, w.size)
            q = replace(
                q,
                held=q.held + w.size,
                confirmed=q.confirmed + (w.size if status == CONFIRMED else 0),
            )
            promoted.add(w.registration_id)
            result.append((w.registration_id, q.id, status))
    return result
