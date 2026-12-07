# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Registrations for events and their timeline."""
import secrets

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower
from django.utils import timezone
from django.utils.translation import gettext_lazy

from events.models import Event, InviteCode, Quota
from registrations.engine import status as st


def new_token():
    return secrets.token_urlsafe(32)


def compose_name(title, first_name, last_name):
    """"Title First Last" with blank parts left out and blanks collapsed."""
    return " ".join(" ".join((title, first_name, last_name)).split())


def split_name(name):
    """Split a full name at the last blank: ``(first_name, last_name)``.

    One word becomes the last name. Used for legacy bodies with only ``name``.
    """
    first, _, last = " ".join(name.split()).rpartition(" ")
    return first, last


class Registration(models.Model):
    class Status(models.TextChoices):
        PENDING = st.PENDING, gettext_lazy("Pending")
        CONFIRMED = st.CONFIRMED, gettext_lazy("Confirmed")
        WAITLISTED = st.WAITLISTED, gettext_lazy("Waitlisted")
        REJECTED = st.REJECTED, gettext_lazy("Rejected")
        CANCELLED = st.CANCELLED, gettext_lazy("Cancelled")

    class Language(models.TextChoices):
        DE = "de", "Deutsch"
        EN = "en", "English"

    event = models.ForeignKey(
        Event, on_delete=models.CASCADE, related_name="registrations"
    )
    quota = models.ForeignKey(
        Quota, on_delete=models.PROTECT, related_name="registrations"
    )
    invite_code = models.ForeignKey(
        InviteCode,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="registrations",
    )
    # Stored raw: later mails need to embed it in links.
    token = models.CharField(max_length=64, unique=True, default=new_token)
    # Composed "title first last" (see compose_name); what mails and lists show.
    name = models.CharField(max_length=256)
    title = models.CharField(max_length=50, blank=True, default="")
    first_name = models.CharField(max_length=100, blank=True, default="")
    last_name = models.CharField(max_length=100, blank=True, default="")
    # Always stored as strip().lower().
    email = models.EmailField()
    companions = models.PositiveIntegerField(default=0)
    companion_names = models.TextField(blank=True)
    # {str(question_id): value}
    answers = models.JSONField(default=dict, blank=True)
    language = models.CharField(max_length=2, choices=Language.choices)
    status = models.CharField(max_length=12, choices=Status.choices)
    email_verified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    status_changed_at = models.DateTimeField(default=timezone.now)
    attendance_requested_at = models.DateTimeField(null=True, blank=True)
    attendance_due_at = models.DateTimeField(null=True, blank=True)
    attendance_confirmed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [
            models.UniqueConstraint(
                Lower("email"),
                "event",
                condition=Q(status__in=sorted(st.ACTIVE)),
                name="registrations_one_active_per_email",
            )
        ]

    def __str__(self):
        return f"{self.name} <{self.email}> @ {self.event}"

    @property
    def size(self):
        return 1 + self.companions


class TimelineEntry(models.Model):
    class Kind(models.TextChoices):
        REGISTERED = "registered", gettext_lazy("Registered")
        VERIFIED = "verified", gettext_lazy("E-mail verified")
        STATUS_CHANGED = "status_changed", gettext_lazy("Status changed")
        CANCELLED_BY_PARTICIPANT = (
            "cancelled_by_participant",
            gettext_lazy("Cancelled by participant"),
        )
        EVENT_CANCELLED = "event_cancelled", gettext_lazy("Event cancelled")
        EVENT_CHANGED = "event_changed", gettext_lazy("Event changed")
        EXPIRED = "expired", gettext_lazy("Expired")
        NOTE = "note", gettext_lazy("Note")
        MESSAGE = "message", gettext_lazy("Message")
        INQUIRY = "inquiry", gettext_lazy("Question sent")
        ANSWERED = "answered", gettext_lazy("Answer given")
        REMINDER = "reminder", gettext_lazy("Reminder")
        ATTENDANCE_REQUESTED = "attendance_requested", gettext_lazy("Attendance requested")
        ATTENDANCE_NUDGED = "attendance_nudged", gettext_lazy("Attendance reminder")
        ATTENDANCE_CONFIRMED = "attendance_confirmed", gettext_lazy("Attendance confirmed")
        ATTENDANCE_RELEASED = (
            "attendance_released",
            gettext_lazy("Place released (no confirmation)"),
        )
        CONTRIBUTION_SUBMITTED = (
            "contribution_submitted",
            gettext_lazy("Contribution submitted"),
        )
        CONTRIBUTION_ACCEPTED = (
            "contribution_accepted",
            gettext_lazy("Contribution accepted"),
        )
        CONTRIBUTION_REJECTED = (
            "contribution_rejected",
            gettext_lazy("Contribution rejected"),
        )
        CONTRIBUTION_SCHEDULED = (
            "contribution_scheduled",
            gettext_lazy("Contribution scheduled"),
        )

    registration = models.ForeignKey(
        Registration, on_delete=models.CASCADE, related_name="timeline"
    )
    kind = models.CharField(max_length=30, choices=Kind.choices)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    data = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self):
        return f"{self.kind} ({self.registration_id})"


class Message(models.Model):
    """A notice from the organisers to participants of one event."""

    class Audience(models.TextChoices):
        STATUSES = "statuses", gettext_lazy("By status")
        SELECTED = "selected", gettext_lazy("Selected registrations")

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="messages")
    subject = models.CharField(max_length=200)
    body = models.TextField()
    audience = models.CharField(max_length=10, choices=Audience.choices)
    statuses = models.JSONField(default=list, blank=True)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    recipient_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"{self.subject} ({self.event_id})"

    def text(self, lang):
        """(subject, body) in ``lang``; German when that translation is empty."""
        if lang != "de":
            subject = getattr(self, f"subject_{lang}", "") or ""
            if subject:
                return subject, getattr(self, f"body_{lang}", "") or ""
        return self.subject_de, self.body_de


class Inquiry(models.Model):
    """A follow-up ("Nachfrage"): an event question sent to registrations."""

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="inquiries")
    question = models.ForeignKey(
        "events.Question", on_delete=models.PROTECT, related_name="inquiries"
    )
    audience = models.CharField(max_length=10, choices=Message.Audience.choices)
    statuses = models.JSONField(default=list, blank=True)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    recipient_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"inquiry {self.question_id} ({self.event_id})"
