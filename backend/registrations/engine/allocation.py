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
    uni_only: bool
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


def is_public(q: QuotaState) -> bool:
    """Open to everybody without a code (university-only quotas are not)."""
    return q.access == "public" and not q.uni_only


def _by_closing(quotas: list[QuotaState], now: datetime) -> list[QuotaState]:
    # stable sort: ties keep input order; closes_at None counts as infinity
    return sorted(quotas, key=lambda q: (q.closes_at is None, q.closes_at or now))


def choose_quota(
    quotas: list[QuotaState],
    now: datetime,
    code_quota_id: int | None,
    size: int = 1,
    uni_quota_ids: frozenset[int] = frozenset(),
) -> QuotaState | None:
    if code_quota_id is not None:
        for q in quotas:
            if q.id == code_quota_id:
                return q if is_open(q, now) else None
        return None
    uni = _by_closing(
        [
            q
            for q in quotas
            if q.access == "public" and q.uni_only and q.id in uni_quota_ids and is_open(q, now)
        ],
        now,
    )
    pub = _by_closing([q for q in quotas if is_public(q) and is_open(q, now)], now)
    # free seat (uni first), then waitlist (uni first)
    for group in (uni, pub):
        for q in group:
            if q.seats - q.held >= size:
                return q
    for group in (uni, pub):
        for q in group:
            if q.when_full == "waitlist":
                return q
    both = uni + pub
    return both[0] if both else None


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
    quota_id: int, public: bool, waitlist: list[WaitEntry], public_ids: set[int]
) -> list[WaitEntry]:
    """Waiters considered for ``quota_id``: its own first, then other public quotas'."""
    candidates = [w for w in waitlist if w.quota_id == quota_id]
    if public:
        candidates += [w for w in waitlist if w.quota_id != quota_id and w.quota_id in public_ids]
    return candidates


def waiting_order(quotas: list[tuple[int, bool]], waitlist: list[WaitEntry]) -> list[int]:
    """Registration ids of the eligible waiters in the order ``promotions`` tries them.

    ``quotas`` is ``[(quota_id, is_public), ...]`` in quota order; ``waitlist`` is in
    (created_at, id) order. Each waiter appears once, at its first consideration.
    """
    public_ids = {qid for qid, public in quotas if public}
    order: list[int] = []
    seen: set[int] = set()
    for quota_id, public in quotas:
        for w in _candidates(quota_id, public, waitlist, public_ids):
            if w.eligible and w.registration_id not in seen:
                seen.add(w.registration_id)
                order.append(w.registration_id)
    return order


def promotions(quotas: list[QuotaState], waitlist: list[WaitEntry]) -> list[tuple[int, int, str]]:
    """Return [(registration_id, quota_id, new_status), ...] for waiters moving up."""
    public_ids = {q.id for q in quotas if is_public(q)}
    result: list[tuple[int, int, str]] = []
    promoted: set[int] = set()
    for q in quotas:
        for w in _candidates(q.id, is_public(q), waitlist, public_ids):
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
