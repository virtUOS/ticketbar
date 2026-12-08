# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Registration write path.

Every seat decision runs inside ``transaction.atomic()`` while holding
``select_for_update()`` on the event row, so concurrent registrations for
the same event are serialised and overbooking is impossible.
"""
from datetime import timedelta
from functools import partial

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Exists, F, OuterRef, Q, Sum
from django.utils import timezone
from django.utils.text import slugify

from events import codes, schedule
from events.models import Event, EventDay, InviteCode, Question, Quota, TeamMember
from mailing import notify
from program.models import Page, Room, Track
from registrations import attendance
from registrations.engine.allocation import (
    QuotaState,
    WaitEntry,
    choose_quota,
    decide,
    promotions,
)
from registrations.engine.status import (
    ACTIVE,
    CANCELLED,
    CONFIRMED,
    HOLDS_SEAT,
    PENDING,
    REJECTED,
    WAITLISTED,
)
from registrations.models import (
    Inquiry,
    Registration,
    TimelineEntry,
    compose_name,
)

TEXT_MAX_LENGTH = 2000
OTHER_MAX_LENGTH = 200
NOTE_MAX_LENGTH = 2000
UNIQUE_EMAIL_CONSTRAINT = "registrations_one_active_per_email"


class RegistrationError(Exception):
    """A registration was refused; ``code`` is a stable machine-readable reason."""

    def __init__(self, code, fields=None):
        super().__init__(code)
        self.code = code
        # Optional per-field reasons, e.g. {"quotas": ["required"]}.
        self.fields = fields


def normalize_email(email):
    return (email or "").strip().lower()


def quota_states(event, *, lock):
    """Return a QuotaState per quota of ``event``, ordered by (position, id).

    ``held``/``confirmed`` count seats (1 + companions) of registrations in
    HOLDS_SEAT / CONFIRMED, computed in a single aggregate query.

    With ``lock=True`` the event row is locked (``select_for_update``) before
    reading, so the returned numbers stay valid until the surrounding
    transaction ends. This must be called inside ``transaction.atomic()``;
    re-locking a row the transaction already holds is a no-op, so callers that
    locked the event themselves may pass ``lock=True`` as well.
    """
    if lock:
        Event.objects.select_for_update().only("pk").get(pk=event.pk)
    seats = F("registrations__companions") + 1
    rows = (
        event.quotas.order_by("position", "id")
        .annotate(
            n_held=Sum(seats, filter=Q(registrations__status__in=HOLDS_SEAT), default=0),
            n_confirmed=Sum(seats, filter=Q(registrations__status=CONFIRMED), default=0),
        )
    )
    return [
        QuotaState(
            id=q.id,
            access=q.access,
            uni_only=q.uni_only,
            opens_at=q.opens_at,
            closes_at=q.closes_at,
            seats=q.seats,
            acceptance=q.acceptance,
            auto_limit=q.auto_limit,
            when_full=q.when_full,
            held=q.n_held,
            confirmed=q.n_confirmed,
        )
        for q in rows
    ]


def _valid_choice(question, value):
    if value in question.options:
        return True
    return question.allow_other and 1 <= len(value.strip()) <= OTHER_MAX_LENGTH


def _valid_answer(question, value):
    """Return True if ``value`` is acceptable for ``question`` (value present)."""
    kind = question.kind
    if kind == Question.Kind.CHOICE:
        return isinstance(value, str) and _valid_choice(question, value)
    if kind == Question.Kind.MULTI:
        if not isinstance(value, list) or len(set(map(str, value))) != len(value):
            return False
        if not all(isinstance(v, str) for v in value):
            return False
        others = [v for v in value if v not in question.options]
        return (
            len(others) <= 1
            and all(_valid_choice(question, v) for v in value)
            and (bool(value) or not question.required)
        )
    if kind == Question.Kind.BOOL:
        return isinstance(value, bool)
    if kind == Question.Kind.TEXT:
        return (
            isinstance(value, str)
            and len(value) <= TEXT_MAX_LENGTH
            and (bool(value.strip()) or not question.required)
        )
    return False


def _trim_answer(question, value):
    """Trim free texts (plain text answers and "other" values); options stay as they are."""
    if isinstance(value, str):
        return value if value in question.options else value.strip()
    if isinstance(value, list):
        return [v if v in question.options else v.strip() for v in value]
    return value


def _clean_value(question, value):
    """Stripped value of an already validated answer; None if stripping breaks it."""
    cleaned = _trim_answer(question, value)
    if isinstance(cleaned, list) and len(set(cleaned)) != len(cleaned):
        return None
    return cleaned


def validate_answers(event, answers):
    """Check answers against the event's questions; return a clean dict."""
    if not isinstance(answers, dict):
        raise RegistrationError("invalid_answers")
    questions = {str(q.id): q for q in event.questions.all() if q.in_form}
    if set(answers) - set(questions):
        raise RegistrationError("invalid_answers")
    clean = {}
    for key, question in questions.items():
        value = answers.get(key)
        if value is None:
            if question.required:
                raise RegistrationError("invalid_answers")
            continue
        if not _valid_answer(question, value):
            raise RegistrationError("invalid_answers")
        value = _clean_value(question, value)
        if value is None:
            raise RegistrationError("invalid_answers")
        if value == "" or value == []:
            continue  # optional answer left empty: not answered, key absent
        clean[key] = value
    return clean


def _matching_uni_quotas(event, proof):
    """Ids of the event's university-only quotas whose rule the proof meets."""
    if proof is None:
        return frozenset()
    return frozenset(
        q.pk for q in event.quotas.filter(uni_only=True) if q.uni_rule_matches(proof.claims)
    )


def _lookup_code(event, code, email, now):
    try:
        invite = codes.lookup(code, now, event_id=event.pk)
    except codes.CodeError as exc:
        raise RegistrationError(f"code_{exc.reason}") from None
    if invite.email and normalize_email(invite.email) != email:
        raise RegistrationError("code_email_mismatch")
    return invite


def register(
    event,
    *,
    title="",
    first_name,
    last_name,
    email,
    companions=0,
    companion_names="",
    answers,
    language,
    code=None,
    now=None,
    proof=None,
):
    """Create a registration, or raise RegistrationError(code).

    ``proof`` (a valid ``participants.models.UniProof``) replaces ``email`` with
    the address from the university login, counts as e-mail verification and
    opens the university-only quotas whose rule matches its claims.
    """
    now = now or timezone.now()
    if language not in Registration.Language.values:
        raise ValueError(f"unsupported language: {language!r}")
    title, first_name, last_name = (
        " ".join(part.split()) for part in (title, first_name, last_name)
    )
    email = normalize_email(proof.email if proof is not None else email)
    if companions < 0:
        raise RegistrationError("too_many_companions")
    answers = validate_answers(event, answers)
    size = 1 + companions

    with transaction.atomic():
        event = Event.objects.select_for_update().get(pk=event.pk)
        # Check against the locked row, not a possibly stale instance.
        if not event.is_open_for_registration(now):
            raise RegistrationError("closed")
        if companions > event.max_companions:
            raise RegistrationError("too_many_companions")
        uni_ids = _matching_uni_quotas(event, proof)
        invite = _lookup_code(event, code, email, now) if code else None
        if invite is not None and invite.quota.uni_only and invite.quota_id not in uni_ids:
            raise RegistrationError(
                "uni_login_required" if proof is None else "uni_rule_mismatch"
            )
        if Registration.objects.filter(
            event=event, email__iexact=email, status__in=ACTIVE
        ).exists():
            raise RegistrationError("already_registered")

        states = quota_states(event, lock=False)  # lock already held above
        quota = choose_quota(
            states, now, invite.quota_id if invite else None, size=size, uni_quota_ids=uni_ids
        )
        if quota is None:
            raise RegistrationError("no_open_quota")
        decision = decide(quota, size)
        if decision.status is None:
            raise RegistrationError(decision.reason)

        try:
            with transaction.atomic():
                registration = Registration.objects.create(
                    event=event,
                    quota_id=decision.quota_id,
                    invite_code=invite,
                    title=title,
                    first_name=first_name,
                    last_name=last_name,
                    name=compose_name(title, first_name, last_name),
                    email=email,
                    companions=companions,
                    companion_names=companion_names,
                    answers=answers,
                    language=language,
                    status=decision.status,
                    email_verified_at=(
                        now
                        if proof is not None or not event.require_email_verification
                        else None
                    ),
                    created_at=now,
                    status_changed_at=now,
                )
        except IntegrityError as exc:
            if UNIQUE_EMAIL_CONSTRAINT in str(exc):
                raise RegistrationError("already_registered") from None
            raise
        if invite is not None:
            codes.consume(invite)
        data = {"status": decision.status}
        if proof is not None:
            data["uni_login"] = True  # never the claims themselves
        _add_timeline(registration, TimelineEntry.Kind.REGISTERED, data, now)
        if decision.status == CONFIRMED and registration.email_verified_at is not None:
            _attendance_on_confirm(registration, event, now, by_participant=True)
    return registration


# --- Status transitions ----------------------------------------------------
#
# Each transition locks the event row first, then re-reads the registration
# under the lock before checking its status, so concurrent changes to the same
# event are serialised. Every status change writes exactly one TimelineEntry.

PROMOTABLE_EVENT_STATUSES = {Event.Status.PUBLISHED, Event.Status.PAUSED}
CANCELLABLE_EVENT_STATUSES = {
    Event.Status.DRAFT,
    Event.Status.PUBLISHED,
    Event.Status.PAUSED,
}
Kind = TimelineEntry.Kind


def _add_timeline(registration, kind, data, now, actor=None):
    """Write a TimelineEntry and mail the participant once the transaction commits."""
    entry = TimelineEntry.objects.create(
        registration=registration, kind=kind, actor=actor, data=data, created_at=now
    )
    transaction.on_commit(partial(notify.on_timeline_id, entry.id))
    return entry


def _lock_event(pk):
    return Event.objects.select_for_update().get(pk=pk)


def lock_event(pk):
    """Lock and return the event row; call inside ``transaction.atomic()``."""
    return _lock_event(pk)


def _lock_registration(pk):
    # No select_related: FOR UPDATE cannot lock the nullable invite_code join.
    return Registration.objects.select_for_update().get(pk=pk)


def _attendance_on_confirm(registration, event, now, *, by_participant):
    """Set the attendance state of a newly confirmed registration.

    The caller holds the event lock. Only inside the request window: a
    participant who confirmed by signing up counts as attending; one confirmed
    by promotion or the team gets a late deadline (none if it would not fall
    before the start).
    """
    if not attendance.request_window_open(event, now):
        return
    if by_participant:
        registration.attendance_confirmed_at = now
        registration.save(update_fields=["attendance_confirmed_at"])
        return
    due = attendance.late_due(event, now, 24)
    if due is None:
        return
    registration.attendance_requested_at = now
    registration.attendance_due_at = due
    registration.save(update_fields=["attendance_requested_at", "attendance_due_at"])


def _set_status(registration, new, now, kind, data, actor=None, event=None):
    """Change the status; pass the locked ``event`` when ``new`` may be CONFIRMED."""
    registration.status = new
    registration.status_changed_at = now
    registration.save(update_fields=["status", "quota", "status_changed_at"])
    if new == CONFIRMED and event is not None:
        _attendance_on_confirm(registration, event, now, by_participant=False)
    _add_timeline(registration, kind, data, now, actor)


def _return_personal_code(registration, data):
    """Give a personal code's use back (never below 0); shared codes keep it.

    Call only inside the locked transaction of the status change. Marks
    ``data`` with ``code_returned`` when a use was returned.
    """
    if registration.invite_code_id is None:
        return
    returned = InviteCode.objects.filter(
        pk=registration.invite_code_id,
        kind=InviteCode.Kind.PERSONAL,
        uses__gt=0,
    ).update(uses=F("uses") - 1)
    if returned:
        data["code_returned"] = True


def _promotion_allowed(event, now):
    if event.status not in PROMOTABLE_EVENT_STATUSES or now >= event.starts_at:
        return False
    hours = event.promote_until_hours_before
    return hours is None or now <= event.starts_at - timedelta(hours=hours)


def _promote_locked(event, now):
    """Move waiters up; the caller must hold the lock on ``event``."""
    if not _promotion_allowed(event, now):
        return []
    waiting = list(
        Registration.objects.select_for_update()
        .filter(event=event, status=WAITLISTED)
        .order_by("created_at", "id")
    )
    if not waiting:
        return []
    needs_verification = event.require_email_verification
    waitlist = [
        WaitEntry(
            registration_id=r.id,
            quota_id=r.quota_id,
            size=r.size,
            eligible=r.email_verified_at is not None or not needs_verification,
        )
        for r in waiting
    ]
    by_id = {r.id: r for r in waiting}
    promoted = []
    for registration_id, quota_id, status in promotions(
        quota_states(event, lock=False), waitlist
    ):
        registration = by_id[registration_id]
        data = {"from": registration.status, "to": status}
        if quota_id != registration.quota_id:
            data["quota_id"] = quota_id
            registration.quota_id = quota_id
        _set_status(registration, status, now, Kind.STATUS_CHANGED, data, event=event)
        promoted.append(registration)
    return promoted


def promote_locked(event, now=None):
    """Move waiters up; the caller must hold the lock (see ``lock_event``)."""
    return _promote_locked(event, now or timezone.now())


def promote(event, now=None):
    """Move eligible waiters of ``event`` up into free seats."""
    now = now or timezone.now()
    with transaction.atomic():
        return _promote_locked(_lock_event(event.pk), now)


def verify(registration, now=None):
    """Record the e-mail verification once; then let waiters move up."""
    now = now or timezone.now()
    with transaction.atomic():
        event = _lock_event(registration.event_id)
        registration = _lock_registration(registration.pk)
        if registration.email_verified_at is not None:
            return registration
        if registration.status == CANCELLED and registration.timeline.filter(
            kind=Kind.EXPIRED
        ).exists():
            raise RegistrationError("expired")
        if registration.status not in ACTIVE:
            raise RegistrationError("not_verifiable")
        window = timedelta(hours=event.verification_hours)
        if event.require_email_verification and registration.created_at <= now - window:
            # Late click before the next expiry run: expire it now, exactly
            # like ``expire_unverified``. Raise only after the commit.
            _expire_locked(registration, now)
            _promote_locked(event, now)
        else:
            registration.email_verified_at = now
            registration.save(update_fields=["email_verified_at"])
            _add_timeline(registration, Kind.VERIFIED, {}, now)
            if registration.status == CONFIRMED:
                _attendance_on_confirm(registration, event, now, by_participant=True)
            _promote_locked(event, now)
            registration.refresh_from_db()
            return registration
    raise RegistrationError("expired")


def confirm_attendance(registration, *, actor=None, now=None):
    """Record "I am coming" (by the participant, or by the team via ``actor``)."""
    now = now or timezone.now()
    with transaction.atomic():
        event = _lock_event(registration.event_id)
        registration = _lock_registration(registration.pk)
        if (
            registration.status != CONFIRMED
            or (event.require_email_verification and registration.email_verified_at is None)
            or now >= event.starts_at
            or registration.attendance_confirmed_at is not None
        ):
            raise RegistrationError("not_confirmable")
        registration.attendance_confirmed_at = now
        registration.save(update_fields=["attendance_confirmed_at"])
        _add_timeline(registration, Kind.ATTENDANCE_CONFIRMED, {}, now, actor)
    return registration


def cancel(registration, *, by_participant=True, actor=None, now=None):
    """Cancel an active registration before the event starts."""
    now = now or timezone.now()
    with transaction.atomic():
        event = _lock_event(registration.event_id)
        registration = _lock_registration(registration.pk)
        old = registration.status
        if old not in ACTIVE or now >= event.starts_at:
            raise RegistrationError("not_cancellable")
        if by_participant:
            kind, data = Kind.CANCELLED_BY_PARTICIPANT, {"from": old}
        else:
            kind, data = Kind.STATUS_CHANGED, {"from": old, "to": CANCELLED}
        _return_personal_code(registration, data)
        _set_status(registration, CANCELLED, now, kind, data, actor)
        _promote_locked(event, now)
    return registration


def answer_question(registration, question_id, value, *, now=None):
    """Store (or, with ``value is None``, remove) one answer of an active registration.

    Checks in order: the question belongs to the event (``invalid_answers``);
    the registration is active, the event not started and the question visible
    to this person, i.e. in the form or asked by inquiry (``not_answerable``);
    the value itself (``invalid_answers``; empty text or list is never valid).
    """
    from registrations.inquiries import asked_question_ids

    now = now or timezone.now()
    with transaction.atomic():
        event = _lock_event(registration.event_id)
        registration = _lock_registration(registration.pk)
        if isinstance(question_id, bool) or not isinstance(question_id, int):
            raise RegistrationError("invalid_answers")
        question = next((q for q in event.questions.all() if q.id == question_id), None)
        if question is None:
            raise RegistrationError("invalid_answers")
        if (
            registration.status not in ACTIVE
            or now >= event.starts_at
            or not (question.in_form or question.id in asked_question_ids(registration))
        ):
            raise RegistrationError("not_answerable")
        answers = dict(registration.answers or {})
        key = str(question.id)
        if value is None:
            if question.required:
                raise RegistrationError("invalid_answers")
            answers.pop(key, None)
        else:
            if isinstance(value, list) and not value:
                raise RegistrationError("invalid_answers")
            if isinstance(value, str) and not value.strip():
                raise RegistrationError("invalid_answers")
            if not _valid_answer(question, value):
                raise RegistrationError("invalid_answers")
            value = _clean_value(question, value)
            if value is None:
                raise RegistrationError("invalid_answers")
            answers[key] = value
        registration.answers = answers
        registration.save(update_fields=["answers"])
        _add_timeline(registration, Kind.ANSWERED, {"question_id": question.id}, now)
    return registration


def decide_pending(registration, *, accept, actor, now=None):
    """Accept (CONFIRMED) or reject (REJECTED) a pending registration.

    Accepting needs a verified e-mail when the event requires verification:
    otherwise ``expire_unverified`` would later cancel a registration the
    participant was told is confirmed. Rejecting is always allowed.
    """
    now = now or timezone.now()
    with transaction.atomic():
        event = _lock_event(registration.event_id)
        registration = _lock_registration(registration.pk)
        if registration.status != PENDING:
            raise RegistrationError("not_pending")
        if (
            accept
            and event.require_email_verification
            and registration.email_verified_at is None
        ):
            raise RegistrationError("unverified")
        new = CONFIRMED if accept else REJECTED
        _set_status(
            registration, new, now, Kind.STATUS_CHANGED,
            {"from": PENDING, "to": new}, actor, event=event,
        )
        if not accept:
            _promote_locked(event, now)
    return registration


def promote_manually(registration, *, actor, now=None):
    """Offer a waiting registration a seat on the team's decision.

    Ignores ``promote_until_hours_before`` and the waiting order, but not the
    seats: the registration must fit into its own quota, whose acceptance
    rule decides the new status (confirmed or pending).
    """
    now = now or timezone.now()
    with transaction.atomic():
        event = _lock_event(registration.event_id)
        registration = _lock_registration(registration.pk)
        if registration.status != WAITLISTED:
            raise RegistrationError("not_waitlisted")
        if now >= event.starts_at:
            raise RegistrationError("event_started")
        if event.require_email_verification and registration.email_verified_at is None:
            raise RegistrationError("unverified")
        state = next(
            s for s in quota_states(event, lock=False) if s.id == registration.quota_id
        )
        decision = decide(state, registration.size)
        if decision.status not in (CONFIRMED, PENDING):
            raise RegistrationError("no_seat")
        _set_status(
            registration, decision.status, now, Kind.STATUS_CHANGED,
            {"from": WAITLISTED, "to": decision.status, "manual": True}, actor,
            event=event,
        )
    return registration


def add_note(registration, *, text, actor, now=None):
    """Add a team note to the registration's timeline (no mail)."""
    text = text.strip() if isinstance(text, str) else ""
    if not 1 <= len(text) <= NOTE_MAX_LENGTH:
        raise RegistrationError("invalid_note")
    with transaction.atomic():
        return _add_timeline(registration, Kind.NOTE, {"text": text}, now or timezone.now(), actor)


def release_quotas(now=None):
    """Move unused seats of due quotas to their ``release_to`` quota.

    Returns the total number of seats moved. Idempotent via ``released_at``,
    which is set even when no seat was free (the release happens once).
    """
    now = now or timezone.now()

    def due(qs):
        return qs.filter(
            release_to__isnull=False, release_at__lte=now, released_at__isnull=True
        )

    event_ids = set(due(Quota.objects.all()).values_list("event_id", flat=True))
    moved = 0
    for event_id in sorted(event_ids):
        with transaction.atomic():
            event = _lock_event(event_id)
            if event.status in (Event.Status.CANCELLED, Event.Status.ENDED):
                continue
            quotas = list(
                due(Quota.objects.select_for_update().filter(event=event))
                .filter(release_to__event=event)
                .order_by("position", "id")
            )
            for quota in quotas:
                held = {s.id: s.held for s in quota_states(event, lock=False)}
                quota.refresh_from_db(fields=["seats", "auto_limit"])
                free = max(quota.seats - held.get(quota.id, 0), 0)
                if free:
                    remaining = quota.seats - free
                    # Keep events_quota_auto_limit_lte_seats: the limit
                    # shrinks with the seats (the row is locked).
                    auto_limit = (
                        None
                        if quota.auto_limit is None
                        else min(quota.auto_limit, remaining)
                    )
                    Quota.objects.filter(pk=quota.pk).update(
                        seats=remaining, auto_limit=auto_limit
                    )
                    Quota.objects.filter(pk=quota.release_to_id).update(
                        seats=F("seats") + free
                    )
                Quota.objects.filter(pk=quota.pk).update(released_at=now)
                moved += free
            if quotas:
                _promote_locked(event, now)
    return moved


def _expire_locked(registration, now):
    """Cancel an unverified registration whose window passed (event lock held)."""
    data = {"from": registration.status}
    _return_personal_code(registration, data)
    _set_status(registration, CANCELLED, now, Kind.EXPIRED, data)


def expire_unverified(now=None):
    """Cancel active registrations whose verification window has passed.

    Returns the number of expired registrations.
    """
    now = now or timezone.now()

    def candidates(qs):
        return qs.filter(
            event__require_email_verification=True,
            email_verified_at__isnull=True,
            status__in=ACTIVE,
        )

    event_ids = set(
        candidates(Registration.objects.all()).values_list("event_id", flat=True)
    )
    count = 0
    for event_id in sorted(event_ids):
        with transaction.atomic():
            event = _lock_event(event_id)
            cutoff = now - timedelta(hours=event.verification_hours)
            expired = list(
                candidates(Registration.objects.select_for_update())
                .filter(event=event, created_at__lte=cutoff)
                .order_by("created_at", "id")
            )
            for registration in expired:
                _expire_locked(registration, now)
            count += len(expired)
            if expired:
                _promote_locked(event, now)
    return count


def _mail_ok(event):
    """Filter for registrations whose mail address counts as verified."""
    if event.require_email_verification:
        return Q(email_verified_at__isnull=False)
    return Q()


# The nudge goes out 24 hours before the deadline, only if the request was
# sent at least this many hours before it.
NUDGE_MIN_LEAD_HOURS = 48


def release_overdue_attendance(now=None):
    """Release the places of confirmed registrations that missed their deadline.

    The registration is cancelled (personal code returned) and waiters move up.
    Returns the number of released registrations. The conditions are checked
    again on the rows re-read under the event lock, so a confirmation that
    arrived in between keeps the place.

    A registration that should have been reminded (see ``nudge_attendance``)
    but was not (event paused, background run down) keeps its place: the
    deadline moves to 24 hours from now so the reminder can still go out, or,
    if that is not before the start, the confirmation is no longer required.
    """
    now = now or timezone.now()

    def candidates(qs):
        return qs.filter(
            status=CONFIRMED,
            attendance_due_at__lte=now,
            attendance_confirmed_at__isnull=True,
        )

    event_ids = set(
        candidates(Registration.objects.filter(event__starts_at__gt=now)).values_list(
            "event_id", flat=True
        )
    )
    count = 0
    for event_id in sorted(event_ids):
        with transaction.atomic():
            event = _lock_event(event_id)
            if event.status not in PROMOTABLE_EVENT_STATUSES or now >= event.starts_at:
                continue
            overdue = list(
                candidates(Registration.objects.select_for_update())
                .filter(event=event)
                .order_by("attendance_due_at", "id")
            )
            released = 0
            for registration in overdue:
                if _missed_nudge(registration):
                    _defer_deadline(registration, event, now)
                    continue
                data = {"from": registration.status}
                _return_personal_code(registration, data)
                _set_status(
                    registration, CANCELLED, now, Kind.ATTENDANCE_RELEASED, data
                )
                released += 1
            count += released
            if released:
                _promote_locked(event, now)
    return count


def _nudge_eligible(registration):
    """The request went out at least 48 hours before the deadline."""
    requested = registration.attendance_requested_at
    due = registration.attendance_due_at
    return (
        requested is not None
        and due is not None
        and requested <= due - timedelta(hours=NUDGE_MIN_LEAD_HOURS)
    )


def _missed_nudge(registration):
    """Eligible for the reminder before the deadline, but none was written."""
    return _nudge_eligible(registration) and not registration.timeline.filter(
        kind=Kind.ATTENDANCE_NUDGED,
        created_at__gte=registration.attendance_requested_at,
    ).exists()


def _defer_deadline(registration, event, now):
    """Give an unreminded registration 24 more hours (caller holds the event lock)."""
    due = now + timedelta(hours=24)
    if due < event.starts_at:
        registration.attendance_due_at = due
    else:
        registration.attendance_due_at = None
        registration.attendance_requested_at = None
    registration.save(update_fields=["attendance_due_at", "attendance_requested_at"])


def request_attendance(now=None, limit=500):
    """Send the attendance request to confirmed registrations once the window opens.

    Sets the deadline (the event deadline, at least 48 hours away); where it
    would not fall before the start nobody is asked. Returns the number of
    requests; ``limit`` caps one run.
    """
    now = now or timezone.now()

    def candidates(qs):
        return qs.filter(
            status=CONFIRMED,
            attendance_requested_at__isnull=True,
            attendance_due_at__isnull=True,
            attendance_confirmed_at__isnull=True,
        )

    event_ids = set(
        candidates(
            Registration.objects.filter(
                event__status=Event.Status.PUBLISHED, event__attendance_enabled=True
            )
        ).values_list("event_id", flat=True)
    )
    count = 0
    for event_id in sorted(event_ids):
        if count >= limit:
            break
        with transaction.atomic():
            event = _lock_event(event_id)
            if (
                event.status != Event.Status.PUBLISHED
                or not attendance.request_window_open(event, now)
            ):
                continue
            due = attendance.late_due(event, now, 48)
            if due is None:
                continue
            asked = list(
                candidates(Registration.objects.select_for_update())
                .filter(event=event)
                .filter(_mail_ok(event))
                .order_by("created_at", "id")[: limit - count]
            )
            for registration in asked:
                registration.attendance_requested_at = now
                registration.attendance_due_at = due
                registration.save(
                    update_fields=["attendance_requested_at", "attendance_due_at"]
                )
                _add_timeline(
                    registration,
                    Kind.ATTENDANCE_REQUESTED,
                    {"due_at": due.isoformat()},
                    now,
                )
            count += len(asked)
    return count


def nudge_attendance(now=None, limit=500):
    """Remind once, 24 hours before the deadline, those who have not answered.

    Only when the request went out at least 48 hours before the deadline.
    Returns the number of reminders.
    """
    now = now or timezone.now()

    def candidates(qs):
        return qs.filter(
            status=CONFIRMED,
            attendance_confirmed_at__isnull=True,
            attendance_due_at__gt=now,
            attendance_due_at__lte=now + timedelta(hours=24),
            attendance_requested_at__lte=F("attendance_due_at")
            - timedelta(hours=NUDGE_MIN_LEAD_HOURS),
        ).exclude(
            Exists(
                TimelineEntry.objects.filter(
                    registration=OuterRef("pk"),
                    kind=Kind.ATTENDANCE_NUDGED,
                    created_at__gte=OuterRef("attendance_requested_at"),
                )
            )
        )

    event_ids = set(
        candidates(
            Registration.objects.filter(event__status=Event.Status.PUBLISHED)
        ).values_list("event_id", flat=True)
    )
    count = 0
    for event_id in sorted(event_ids):
        if count >= limit:
            break
        with transaction.atomic():
            event = _lock_event(event_id)
            if event.status != Event.Status.PUBLISHED:
                continue
            nudged = list(
                candidates(Registration.objects.select_for_update())
                .filter(event=event)
                .filter(_mail_ok(event))
                .order_by("attendance_due_at", "id")[: limit - count]
            )
            for registration in nudged:
                _add_timeline(
                    registration,
                    Kind.ATTENDANCE_NUDGED,
                    {"due_at": registration.attendance_due_at.isoformat()},
                    now,
                )
            count += len(nudged)
    return count


def cancel_event(event, *, actor, now=None):
    """Cancel ``event`` and all its active registrations; return their count.

    Only draft, published or paused events can be cancelled. Invite codes
    are not returned: the event is gone for everyone.
    """
    now = now or timezone.now()
    with transaction.atomic():
        locked = _lock_event(event.pk)
        if locked.status not in CANCELLABLE_EVENT_STATUSES:
            raise RegistrationError("not_cancellable")
        locked.status = Event.Status.CANCELLED
        locked.save(update_fields=["status"])
        active = list(
            Registration.objects.select_for_update()
            .filter(event=locked, status__in=ACTIVE)
            .order_by("created_at", "id")
        )
        for registration in active:
            old = registration.status
            _set_status(
                registration, CANCELLED, now, Kind.EVENT_CANCELLED, {"from": old}, actor
            )
    event.status = locked.status
    return len(active)


# --- Event management --------------------------------------------------------
#
# Writes from the management API. Status changes and seat changes lock the
# event row like the registration path above.

EVENT_TRANSITIONS = {
    "publish": ({Event.Status.DRAFT}, Event.Status.PUBLISHED),
    "pause": ({Event.Status.PUBLISHED}, Event.Status.PAUSED),
    "resume": ({Event.Status.PAUSED}, Event.Status.PUBLISHED),
    "end": ({Event.Status.PUBLISHED, Event.Status.PAUSED}, Event.Status.ENDED),
}
SLUG_MAX_LENGTH = Event._meta.get_field("slug").max_length
SLUG_FALLBACK = "event"


def _translated(*fields):
    langs = settings.MODELTRANSLATION_LANGUAGES
    return tuple(f"{field}_{lang}" for field in fields for lang in langs)


# What copy_event carries over (status, lock, ics_sequence, slug are fresh).
EVENT_COPY_FIELDS = (
    "listed",
    *_translated("title", "summary", "description"),
    "organizer_id",
    "starts_at",
    "ends_at",
    "venue_id",
    "location_text",
    "online_url",
    "registration_opens_at",
    "registration_closes_at",
    "require_email_verification",
    "verification_hours",
    "max_companions",
    "promote_until_hours_before",
    "reminder_days",
    "attendance_enabled",
    "attendance_request_days",
    "attendance_deadline_days",
    "contact_email",
    "submissions_enabled",
    "submissions_open_at",
    "submissions_close_at",
    "submission_durations",
    "submission_limit",
    *_translated("submission_hint"),
    "program_snap_minutes",
)
QUOTA_COPY_FIELDS = (
    "name", "position", "seats", "access", "opens_at", "closes_at",
    "acceptance", "auto_limit", "when_full", "release_at",
    "uni_only", "uni_all_accounts", "uni_claim_key", "uni_claim_values",
)
QUESTION_COPY_FIELDS = (
    *_translated("label", "hint"), "position", "kind", "options", "options_en", "required",
    "in_form", "allow_other",
)
TRACK_COPY_FIELDS = (*_translated("name"), "color", "position")
ROOM_COPY_FIELDS = (*_translated("name"), "position")
PAGE_COPY_FIELDS = (*_translated("title", "body"), "slug", "position", "visibility")


def _slug_candidates(title):
    base = slugify(title or "")[:SLUG_MAX_LENGTH].strip("-") or SLUG_FALLBACK
    yield base
    n = 2
    while True:
        suffix = f"-{n}"
        yield base[: SLUG_MAX_LENGTH - len(suffix)].rstrip("-") + suffix
        n += 1


def _unique_slug(title):
    for candidate in _slug_candidates(title):
        if not Event.objects.filter(slug=candidate).exists():
            return candidate
    raise AssertionError("unreachable")


def _save_new_event(event):
    """Insert ``event`` with a unique slug from its German title.

    Retries when a concurrent insert took the same slug.
    """
    title = getattr(event, f"title_{settings.MODELTRANSLATION_DEFAULT_LANGUAGE}", None)
    for _attempt in range(5):
        event.slug = _unique_slug(title or event.title)
        try:
            with transaction.atomic():
                event.save()
            return event
        except IntegrityError as exc:
            if "slug" not in str(exc):
                raise
            event.pk = None
            event._state.adding = True
    raise RegistrationError("slug_conflict")


def _apply_days(event, days):
    """``set_days`` with its errors as ``RegistrationError("invalid", {"days": ...})``."""
    try:
        return schedule.set_days(event, days)
    except schedule.ScheduleError as exc:
        raise RegistrationError("invalid", {"days": exc.codes}) from exc


def create_event(organizer, data, *, actor):
    """Create a draft event of ``organizer``; ``actor`` joins its team.

    ``data["days"]`` defines the schedule; without days the draft has no date
    yet (``starts_at``/``ends_at`` are None)."""
    data = dict(data)
    days = data.pop("days", None) or []
    if days:
        errors = schedule.validate_days(days)
        if errors:
            raise RegistrationError("invalid", {"days": errors})
        data["starts_at"], data["ends_at"] = schedule.event_bounds(days)
    else:
        data["starts_at"] = data["ends_at"] = None
    with transaction.atomic():
        event = Event(organizer=organizer, status=Event.Status.DRAFT, **data)
        event.full_clean(exclude=["slug"])
        _save_new_event(event)
        if days:
            _apply_days(event, days)
        # A new event has no calendar history: set_days counted its first days.
        Event.objects.filter(pk=event.pk).update(ics_sequence=0)
        event.ics_sequence = 0
        TeamMember.objects.create(event=event, user=actor)
    return event


def update_event(event, data, *, actor):
    """Apply validated field changes to ``event`` (the one PATCH path).

    ``status``, ``slug`` and the admin lock never change here.
    """
    forbidden = {"status", "slug", "locked_by_admin", "organizer", "ics_sequence"}
    if forbidden & set(data):
        raise ValueError(f"not editable: {sorted(forbidden & set(data))}")
    data = dict(data)
    days = data.pop("days", None)
    with transaction.atomic():
        locked = _lock_event(event.pk)
        old_sequence = locked.ics_sequence
        old = {f: getattr(locked, f) for f in Event.ICS_FIELDS}
        was_enabled = locked.attendance_enabled
        for name, value in data.items():
            setattr(locked, name, value)
        locked.full_clean()
        locked.save()
        days_changed = _apply_days(locked, days) if days is not None else False
        _adjust_open_deadlines(
            locked, was_enabled=was_enabled, start_moved=old["starts_at"] != locked.starts_at
        )
        if locked.ics_sequence > old_sequence and locked.status in (
            Event.Status.PUBLISHED,
            Event.Status.PAUSED,
        ):
            changes = []
            if days_changed or any(
                old[f] != getattr(locked, f) for f in ("starts_at", "ends_at")
            ):
                changes.append("time")
            if any(old[f] != getattr(locked, f) for f in ("venue_id", "location_text")):
                changes.append("place")
            if changes:
                notify_event_changed(locked, actor=actor, changes=changes)
    return locked


def _adjust_open_deadlines(event, *, was_enabled, start_moved):
    """Switching attendance off drops open deadlines; moving the start recomputes them.

    The caller holds the event lock. Confirmed attendance is never touched."""
    open_ones = Registration.objects.filter(
        event=event,
        status=CONFIRMED,
        attendance_due_at__isnull=False,
        attendance_confirmed_at__isnull=True,
    )
    if was_enabled and not event.attendance_enabled:
        # Also forget the request: "requested, not confirmed" means "open".
        Registration.objects.filter(
            Q(attendance_requested_at__isnull=False) | Q(attendance_due_at__isnull=False),
            event=event,
            status=CONFIRMED,
            attendance_confirmed_at__isnull=True,
        ).update(attendance_due_at=None, attendance_requested_at=None)
    elif event.attendance_enabled and start_moved:
        due = attendance.late_due(event, timezone.now(), 24)
        if due is None:
            # No confirmation needed any more: also forget the request.
            open_ones.update(attendance_due_at=None, attendance_requested_at=None)
        else:
            open_ones.update(attendance_due_at=due)


def notify_event_changed(event, *, actor, changes):
    """Tell confirmed and provisional participants that time/place changed.

    One ``event_changed`` timeline entry (and mail) per registration; waiting
    list, cancelled and e-mail-unverified registrations (who never received
    details) are skipped. Returns the number of entries. Call inside the
    event lock's transaction.
    """
    now = timezone.now()
    count = 0
    registrations = Registration.objects.filter(
        event=event, status__in=(CONFIRMED, PENDING)
    ).order_by("pk")
    for registration in registrations:
        if event.require_email_verification and registration.email_verified_at is None:
            continue
        _add_timeline(
            registration,
            TimelineEntry.Kind.EVENT_CHANGED,
            {"changes": list(changes), "sequence": event.ics_sequence},
            now,
            actor,
        )
        count += 1
    return count


def change_event_status(event, action, *, actor, now=None):
    """Apply ``action`` (publish/pause/resume/end) or raise RegistrationError."""
    now = now or timezone.now()
    allowed_from, target = EVENT_TRANSITIONS[action]
    with transaction.atomic():
        locked = _lock_event(event.pk)
        if locked.status not in allowed_from:
            raise RegistrationError("invalid_transition")
        if action == "publish":
            fields = {}
            if not locked.quotas.exists():
                fields["quotas"] = ["required"]
            if locked.starts_at is None:
                fields["days"] = ["required"]
            elif locked.starts_at <= now:
                fields["starts_at"] = ["in_past"]
            if fields:
                raise RegistrationError("not_publishable", fields)
        locked.status = target
        locked.save(update_fields=["status"])
    return locked


def set_admin_lock(event, locked_by_admin, *, actor):
    with transaction.atomic():
        locked = _lock_event(event.pk)
        locked.locked_by_admin = locked_by_admin
        locked.save(update_fields=["locked_by_admin"])
    return locked


def delete_confirmation(event):
    """Text to type before deleting: German title, else English title, else slug."""
    return event.title_de or event.title_en or event.slug


def delete_event(event, *, actor, confirm_title=None):
    """Delete ``event`` with everything attached, registrations included.

    With registrations, ``confirm_title`` must equal ``delete_confirmation``
    (checked under the lock, so a registration arriving meanwhile counts).
    """
    with transaction.atomic():
        locked = _lock_event(event.pk)
        if (
            Registration.objects.filter(event=locked).exists()
            and confirm_title != delete_confirmation(locked)
        ):
            raise RegistrationError("confirmation_required")
        # Registration.quota is PROTECT: remove registrations before quotas.
        Registration.objects.filter(event=locked).delete()
        # Inquiry.question is PROTECT: remove inquiries before questions.
        Inquiry.objects.filter(event=locked).delete()
        locked.delete()


def copy_event(event, *, actor):
    """Copy ``event`` as a new draft: base data, quotas, questions and team.

    Info pages are copied unpublished; tracks and submission settings are copied, contributions are not. Registrations and invite codes stay behind; quotas start unreleased and
    ``release_to`` points at the copied counterpart. Title and times are kept.
    """
    with transaction.atomic():
        copy = Event(
            status=Event.Status.DRAFT,
            **{name: getattr(event, name) for name in EVENT_COPY_FIELDS},
        )
        if copy.venue_id is not None and not event.venue.is_active:
            copy.venue = None  # location_text stays; the organizer picks a venue
        _save_new_event(copy)
        EventDay.objects.bulk_create(
            EventDay(
                event=copy,
                date=d.date,
                start_time=d.start_time,
                duration_minutes=d.duration_minutes,
            )
            for d in event.days.all()
        )
        originals = list(event.quotas.order_by("position", "id"))
        mapping = {}
        for quota in originals:
            mapping[quota.pk] = Quota.objects.create(
                event=copy, **{name: getattr(quota, name) for name in QUOTA_COPY_FIELDS}
            )
        for quota in originals:
            if quota.release_to_id in mapping:
                Quota.objects.filter(pk=mapping[quota.pk].pk).update(
                    release_to=mapping[quota.release_to_id]
                )
        Question.objects.bulk_create(
            Question(event=copy, **{name: getattr(q, name) for name in QUESTION_COPY_FIELDS})
            for q in event.questions.order_by("position", "id")
        )
        Page.objects.bulk_create(
            Page(event=copy, is_published=False, **{n: getattr(p, n) for n in PAGE_COPY_FIELDS})
            for p in event.pages.order_by("position", "id")
        )
        Track.objects.bulk_create(
            Track(event=copy, **{n: getattr(t, n) for n in TRACK_COPY_FIELDS})
            for t in event.tracks.order_by("position", "id")
        )
        Room.objects.bulk_create(
            Room(event=copy, **{n: getattr(r, n) for n in ROOM_COPY_FIELDS})
            for r in event.rooms.order_by("position", "id")
        )
        members = set(event.team.values_list("user_id", flat=True)) | {actor.pk}
        TeamMember.objects.bulk_create(
            TeamMember(event=copy, user_id=user_id) for user_id in sorted(members)
        )
    return copy


def _held_by_quota(event):
    return {state.id: state.held for state in quota_states(event, lock=False)}


def create_quota(event, data, *, actor, now=None):
    now = now or timezone.now()
    with transaction.atomic():
        locked = _lock_event(event.pk)
        quota = Quota(event=locked, **data)
        quota.full_clean()
        quota.save()
        if quota.seats:
            _promote_locked(locked, now)
    return quota


def _uni_rule_of(quota):
    return (
        quota.uni_only,
        quota.uni_all_accounts,
        quota.uni_claim_key,
        list(quota.uni_claim_values or []),
    )


def update_quota(quota, data, *, actor, now=None):
    """Change a quota; refuses seats below the held seats, then promotes."""
    now = now or timezone.now()
    with transaction.atomic():
        locked = _lock_event(quota.event_id)
        quota = Quota.objects.select_for_update().get(pk=quota.pk)
        old_seats = quota.seats
        old_rule = _uni_rule_of(quota)
        for name, value in data.items():
            setattr(quota, name, value)
        new_rule = _uni_rule_of(quota)
        if (
            quota.uni_only
            and (not old_rule[0] or new_rule != old_rule)
            and Registration.objects.filter(
                quota_id=quota.pk, status=WAITLISTED
            ).exists()
        ):
            raise RegistrationError("quota_has_waitlist")
        if quota.seats < old_seats and quota.seats < _held_by_quota(locked).get(quota.pk, 0):
            raise RegistrationError("seats_below_held")
        quota.full_clean()
        quota.save()
        # Any change (seats, acceptance, times ...) may free a place; idempotent.
        _promote_locked(locked, now)
    return quota


def delete_quota(quota, *, actor):
    with transaction.atomic():
        _lock_event(quota.event_id)
        if Registration.objects.filter(quota_id=quota.pk).exists():
            raise RegistrationError("quota_in_use")
        Quota.objects.filter(pk=quota.pk).delete()
