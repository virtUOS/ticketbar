# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Registration write path.

Every seat decision runs inside ``transaction.atomic()`` while holding
``select_for_update()`` on the event row, so concurrent registrations for
the same event are serialised and overbooking is impossible.
"""
from django.db import IntegrityError, transaction
from django.db.models import F, Q, Sum
from django.utils import timezone

from events import codes
from events.models import Event, Question
from registrations.engine.allocation import QuotaState, choose_quota, decide
from registrations.engine.status import ACTIVE, CONFIRMED, HOLDS_SEAT
from registrations.models import Registration, TimelineEntry

TEXT_MAX_LENGTH = 2000
UNIQUE_EMAIL_CONSTRAINT = "registrations_one_active_per_email"


class RegistrationError(Exception):
    """A registration was refused; ``code`` is a stable machine-readable reason."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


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


def _valid_answer(question, value):
    """Return True if ``value`` is acceptable for ``question`` (value present)."""
    kind = question.kind
    if kind == Question.Kind.CHOICE:
        return isinstance(value, str) and value in question.options
    if kind == Question.Kind.MULTI:
        return (
            isinstance(value, list)
            and all(isinstance(v, str) and v in question.options for v in value)
            and len(set(value)) == len(value)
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


def validate_answers(event, answers):
    """Check answers against the event's questions; return a clean dict."""
    if not isinstance(answers, dict):
        raise RegistrationError("invalid_answers")
    questions = {str(q.id): q for q in event.questions.all()}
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
        clean[key] = value
    return clean


def _lookup_code(event, code, email, now):
    try:
        invite = codes.lookup(code, now)
    except codes.CodeError as exc:
        raise RegistrationError(f"code_{exc.reason}") from None
    if invite.quota.event_id != event.pk:
        raise RegistrationError("code_unknown")
    if invite.email and normalize_email(invite.email) != email:
        raise RegistrationError("code_email_mismatch")
    return invite


def register(
    event,
    *,
    name,
    email,
    companions=0,
    companion_names="",
    answers,
    language,
    code=None,
    now=None,
):
    """Create a registration, or raise RegistrationError(code)."""
    now = now or timezone.now()
    if language not in Registration.Language.values:
        raise ValueError(f"unsupported language: {language!r}")
    email = normalize_email(email)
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
        invite = _lookup_code(event, code, email, now) if code else None
        if Registration.objects.filter(
            event=event, email__iexact=email, status__in=ACTIVE
        ).exists():
            raise RegistrationError("already_registered")

        states = quota_states(event, lock=False)  # lock already held above
        quota = choose_quota(states, now, invite.quota_id if invite else None, size=size)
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
                    name=name.strip(),
                    email=email,
                    companions=companions,
                    companion_names=companion_names,
                    answers=answers,
                    language=language,
                    status=decision.status,
                    email_verified_at=None if event.require_email_verification else now,
                    created_at=now,
                    status_changed_at=now,
                )
        except IntegrityError as exc:
            if UNIQUE_EMAIL_CONSTRAINT in str(exc):
                raise RegistrationError("already_registered") from None
            raise
        if invite is not None:
            codes.consume(invite)
        TimelineEntry.objects.create(
            registration=registration,
            kind=TimelineEntry.Kind.REGISTERED,
            data={"status": decision.status},
            created_at=now,
        )
    return registration
