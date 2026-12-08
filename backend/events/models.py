# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Events with their quotas, registration questions and team."""
import secrets
import uuid
from datetime import timedelta

from basicbar_integrations.html_sanitize import clean_html
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.db.models import F, Q
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from events.validation import validate_quota
from organizers.models import Organizer
from organizers.rules import rule_matches
from venues.models import Venue


def default_reminder_days():
    return [7, 1]


PROGRAM_SNAP_CHOICES = (5, 10, 15)


class Event(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", gettext_lazy("Draft")
        PUBLISHED = "published", gettext_lazy("Published")
        PAUSED = "paused", gettext_lazy("Paused")
        ENDED = "ended", gettext_lazy("Ended")
        CANCELLED = "cancelled", gettext_lazy("Cancelled")

    # Changing any of these bumps ics_sequence so calendar entries update.
    ICS_FIELDS = ("starts_at", "ends_at", "venue_id", "location_text")

    uuid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    organizer = models.ForeignKey(
        Organizer, on_delete=models.PROTECT, related_name="events"
    )
    slug = models.SlugField(unique=True)
    title = models.CharField(max_length=200)
    summary = models.TextField(blank=True)
    # Rich-text HTML; sanitised in save().
    description = models.TextField(blank=True)
    # null = date still open (draft without days); derived from the days.
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    venue = models.ForeignKey(
        Venue, on_delete=models.PROTECT, null=True, blank=True, related_name="events"
    )
    location_text = models.TextField(max_length=2000, blank=True)
    online_url = models.URLField(blank=True)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.DRAFT
    )
    locked_by_admin = models.BooleanField(default=False)
    registration_opens_at = models.DateTimeField(null=True, blank=True)
    registration_closes_at = models.DateTimeField(null=True, blank=True)
    require_email_verification = models.BooleanField(default=True)
    verification_hours = models.PositiveIntegerField(default=24)
    max_companions = models.PositiveIntegerField(default=0)
    # null = promote until the event starts
    promote_until_hours_before = models.PositiveIntegerField(null=True, blank=True)
    # Reminder mails n days before the start (0-3 distinct values, 1-60).
    reminder_days = models.JSONField(default=default_reminder_days, blank=True)
    # Ask participants to confirm attendance; days before the start.
    attendance_enabled = models.BooleanField(default=False)
    attendance_request_days = models.PositiveSmallIntegerField(default=5)
    attendance_deadline_days = models.PositiveSmallIntegerField(default=2)
    contact_email = models.EmailField(blank=True)
    ics_sequence = models.PositiveIntegerField(default=0)
    # High-water mark of days ever saved: calendar UIDs are positional, so
    # removed days must be cancelled in the ICS (see mailing/ics.py).
    ics_day_count = models.PositiveIntegerField(default=0)
    # Set when the retention period purged the event's personal data.
    personal_data_deleted_at = models.DateTimeField(null=True, blank=True)
    # Contribution submissions (see program app).
    submissions_enabled = models.BooleanField(default=False)
    submissions_open_at = models.DateTimeField(null=True, blank=True)
    submissions_close_at = models.DateTimeField(null=True, blank=True)
    # Allowed durations in minutes (positive integers).
    submission_durations = models.JSONField(default=list, blank=True)
    # null = unlimited; withdrawn contributions do not count.
    submission_limit = models.PositiveIntegerField(null=True, blank=True)
    submission_hint = models.TextField(blank=True)
    program_snap_minutes = models.PositiveSmallIntegerField(
        choices=[(m, str(m)) for m in PROGRAM_SNAP_CHOICES], default=15
    )
    program_published = models.BooleanField(default=False)
    # False hides a published event from the public start page and folders.
    listed = models.BooleanField(default=True)

    def __str__(self):
        return self.title

    def is_open_for_registration(self, now):
        if self.status != self.Status.PUBLISHED or self.locked_by_admin:
            return False
        if self.registration_opens_at and now < self.registration_opens_at:
            return False
        if self.registration_closes_at and now >= self.registration_closes_at:
            return False
        return self.starts_at is not None and now < self.starts_at

    def clean(self):
        if (
            self.starts_at is not None
            and self.ends_at is not None
            and self.ends_at <= self.starts_at
        ):
            raise ValidationError(
                {
                    "ends_at": ValidationError(
                        _("The end must be after the start."),
                        code="ends_before_start",
                    )
                }
            )

    def effective_contact_email(self):
        return self.contact_email or self.organizer.contact_email

    def location_line(self):
        parts = []
        if self.venue_id:
            parts.append(self.venue.one_line())
        if self.location_text:
            parts.append(self.location_text)
        return "\n".join(parts)

    def _description_fields(self):
        langs = getattr(settings, "MODELTRANSLATION_LANGUAGES", ())
        names = [f"description_{lang}" for lang in langs]
        return [n for n in names if hasattr(self, n)] or ["description"]

    def save(self, *args, **kwargs):
        for name in self._description_fields():
            setattr(self, name, clean_html(getattr(self, name)))
        bump = False
        if self.pk is not None and not self._state.adding:
            if kwargs.get("update_fields") is None:
                # Never write the in-memory ics_sequence back: it may be stale.
                deferred = self.get_deferred_fields()
                kwargs["update_fields"] = [
                    f.attname
                    for f in self._meta.concrete_fields
                    if not f.primary_key
                    and f.name != "ics_sequence"
                    and f.attname not in deferred
                ]
            old = (
                type(self)
                .objects.filter(pk=self.pk)
                .values(*self.ICS_FIELDS)
                .first()
            )
            bump = bool(old) and any(old[f] != getattr(self, f) for f in self.ICS_FIELDS)
        with transaction.atomic():
            super().save(*args, **kwargs)
            if bump:
                # Increment in the database so concurrent saves cannot lose a bump.
                type(self).objects.filter(pk=self.pk).update(
                    ics_sequence=F("ics_sequence") + 1
                )
        if bump:
            self.refresh_from_db(fields=["ics_sequence"])


class EventDay(models.Model):
    """One day of an event: date, start time (15-minute grid) and duration.
    ``Event.starts_at``/``ends_at`` are derived from the days (see
    ``events.schedule.set_days``)."""

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="days")
    date = models.DateField()
    start_time = models.TimeField()
    duration_minutes = models.PositiveIntegerField()

    class Meta:
        ordering = ["date"]
        constraints = [
            models.UniqueConstraint(
                fields=["event", "date"], name="eventday_unique_date"
            )
        ]

    def __str__(self):
        return f"{self.event} {self.date} {self.start_time:%H:%M}"


class EventStats(models.Model):
    """Anonymous counts of an event, written right before its personal data is
    deleted (see ``registrations.retention``)."""

    event = models.OneToOneField(Event, on_delete=models.CASCADE, related_name="stats")
    created_at = models.DateTimeField(default=timezone.now)
    registrations_total = models.PositiveIntegerField(default=0)
    seats_total = models.PositiveIntegerField(default=0)
    confirmed = models.PositiveIntegerField(default=0)
    pending = models.PositiveIntegerField(default=0)
    waitlisted = models.PositiveIntegerField(default=0)
    cancelled = models.PositiveIntegerField(default=0)
    rejected = models.PositiveIntegerField(default=0)
    # Registrations that have an ``expired`` timeline entry.
    expired = models.PositiveIntegerField(default=0)
    companions_total = models.PositiveIntegerField(default=0)
    verified_total = models.PositiveIntegerField(default=0)

    def __str__(self):
        return f"Stats of {self.event}"


class Quota(models.Model):
    class Access(models.TextChoices):
        PUBLIC = "public", gettext_lazy("Public")
        CODE = "code", gettext_lazy("Code required")

    class Acceptance(models.TextChoices):
        AUTO = "auto", gettext_lazy("Automatic")
        REVIEW = "review", gettext_lazy("Manual review")
        AUTO_UNTIL = "auto_until", gettext_lazy("Automatic up to a limit")

    class WhenFull(models.TextChoices):
        WAITLIST = "waitlist", gettext_lazy("Waitlist")
        CLOSED = "closed", gettext_lazy("Closed")

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="quotas")
    name = models.CharField(max_length=200)
    position = models.IntegerField(default=0)
    seats = models.PositiveIntegerField(default=0)
    access = models.CharField(
        max_length=10, choices=Access.choices, default=Access.PUBLIC
    )
    opens_at = models.DateTimeField(null=True, blank=True)
    closes_at = models.DateTimeField(null=True, blank=True)
    acceptance = models.CharField(
        max_length=12, choices=Acceptance.choices, default=Acceptance.AUTO
    )
    auto_limit = models.PositiveIntegerField(null=True, blank=True)
    when_full = models.CharField(
        max_length=10, choices=WhenFull.choices, default=WhenFull.WAITLIST
    )
    release_to = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="released_from",
    )
    release_at = models.DateTimeField(null=True, blank=True)
    released_at = models.DateTimeField(null=True, blank=True)
    # University login rule: only accounts matching it may take these seats.
    uni_only = models.BooleanField(default=False)
    uni_all_accounts = models.BooleanField(default=True)
    uni_claim_key = models.CharField(max_length=255, blank=True)
    uni_claim_values = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["position", "id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(auto_limit__isnull=True) | Q(auto_limit__lte=F("seats")),
                name="events_quota_auto_limit_lte_seats",
            )
        ]

    def __str__(self):
        return f"{self.name} ({self.event})"

    def uni_rule_matches(self, claims: dict | None) -> bool:
        if not self.uni_only:
            return False
        return rule_matches(
            self.uni_all_accounts, self.uni_claim_key, self.uni_claim_values, claims
        )

    def clean(self):
        validate_quota(self)


class QuestionKind(models.TextChoices):
    CHOICE = "choice", gettext_lazy("Single choice")
    MULTI = "multi", gettext_lazy("Multiple choice")
    BOOL = "bool", gettext_lazy("Yes/No")
    TEXT = "text", gettext_lazy("Free text")


def _field_error(field, message, code):
    return ValidationError({field: ValidationError(message, code=code)})


class QuestionFields(models.Model):
    """Fields and rules shared by event questions and organizer templates."""

    Kind = QuestionKind

    position = models.IntegerField(default=0)
    label = models.CharField(max_length=300)
    kind = models.CharField(max_length=10, choices=QuestionKind.choices)
    options = models.JSONField(default=list, blank=True)
    # English option labels, parallel to ``options`` (answers store ``options``).
    options_en = models.JSONField(default=list, blank=True)
    required = models.BooleanField(default=False)
    hint = models.TextField(blank=True, max_length=500)
    # Shown in the registration form; hidden questions are only asked by inquiry.
    in_form = models.BooleanField(default=True)
    # Choice/multi: also accept one free-text "other" value.
    allow_other = models.BooleanField(default=False)

    class Meta:
        abstract = True

    def __str__(self):
        return self.label

    def clean(self):
        if self.kind not in (QuestionKind.CHOICE, QuestionKind.MULTI):
            if self.allow_other:
                raise _field_error(
                    "allow_other",
                    _("Other is only possible for choice questions."),
                    "allow_other_kind",
                )
            self.options = []
            self.options_en = []
            return
        opts = self.options
        if (
            not isinstance(opts, list)
            or len(opts) < 2
            or not all(isinstance(o, str) and o.strip() for o in opts)
        ):
            raise _field_error(
                "options", _("At least two options are required."), "options_required"
            )
        if len(set(opts)) != len(opts):
            raise _field_error(
                "options", _("Options must be distinct."), "options_duplicate"
            )
        en = self.options_en
        if en and (
            not isinstance(en, list)
            or len(en) != len(opts)
            or not all(isinstance(o, str) and o.strip() for o in en)
        ):
            raise _field_error(
                "options_en",
                _("English options must match the options one to one."),
                "options_en_mismatch",
            )
        if en and len(set(en)) != len(en):
            raise _field_error(
                "options_en",
                _("English options must be distinct."),
                "options_en_duplicate",
            )

    def option_label(self, value, lang):
        """Label of the stored option ``value`` in ``lang`` (falls back to ``value``)."""
        if lang == "en" and self.options_en and value in self.options:
            idx = self.options.index(value)
            if idx < len(self.options_en):
                return self.options_en[idx]
        return value

    def option_labels(self, lang):
        return [self.option_label(o, lang) for o in self.options]


class Question(QuestionFields):
    event = models.ForeignKey(
        Event, on_delete=models.CASCADE, related_name="questions"
    )

    class Meta:
        ordering = ["position", "id"]


class QuestionTemplate(QuestionFields):
    """Reusable question of an organizer's question library; copied into events."""

    is_active = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )

    class Meta:
        ordering = ["position", "id"]

    def question_fields(self):
        """Everything a copy into an event carries over."""
        names = (
            "label_de", "label_en", "hint_de", "hint_en",
            "kind", "options", "options_en", "required", "in_form", "allow_other",
        )
        return {name: getattr(self, name) for name in names}


class TeamMember(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="team")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="event_teams",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["event", "user"], name="unique_event_team_member"
            )
        ]

    def __str__(self):
        return f"{self.user} @ {self.event}"


def _invitation_token():
    return secrets.token_urlsafe(32)


class TeamInvitation(models.Model):
    """Invitation by mail to join an event's team; accepted via
    ``<PUBLIC_BASE_URL>/einladung/<token>`` after an OIDC login."""

    VALID_DAYS = 14

    event = models.ForeignKey(
        Event, on_delete=models.CASCADE, related_name="team_invitations"
    )
    # Normalised (stripped, lower case).
    email = models.EmailField()
    token = models.CharField(max_length=64, unique=True, default=_invitation_token)
    invited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    created_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField()
    # How often the mail was sent again for this open invitation.
    resent_count = models.PositiveIntegerField(default=0)
    accepted_at = models.DateTimeField(null=True, blank=True)
    accepted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    # The accepting account's address, which may differ from ``email``.
    accepted_email = models.EmailField(blank=True)

    def save(self, *args, **kwargs):
        if self.expires_at is None:
            self.expires_at = self.created_at + timedelta(days=self.VALID_DAYS)
        super().save(*args, **kwargs)

    def is_expired(self, at=None):
        return self.expires_at <= (at or timezone.now())

    def __str__(self):
        return f"{self.email} @ {self.event}"


class InviteCode(models.Model):
    class Kind(models.TextChoices):
        PERSONAL = "personal", gettext_lazy("Personal")
        SHARED = "shared", gettext_lazy("Shared")

    quota = models.ForeignKey(
        Quota, on_delete=models.CASCADE, related_name="invite_codes"
    )
    code = models.CharField(max_length=10, unique=True)
    kind = models.CharField(max_length=10, choices=Kind.choices)
    # Personal codes with an email can only be redeemed with that address.
    email = models.EmailField(blank=True)
    max_uses = models.PositiveIntegerField(default=1)
    uses = models.PositiveIntegerField(default=0)
    expires_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    # Last time the code was mailed to ``email`` and how often so far.
    sent_at = models.DateTimeField(null=True, blank=True)
    sent_count = models.PositiveIntegerField(default=0)

    def __str__(self):
        return self.code
