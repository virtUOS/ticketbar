# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from basicbar_integrations.html_sanitize import clean_html
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _

RESERVED_PAGE_SLUGS = frozenset({"program", "register", "contributions"})


class Page(models.Model):
    """Info page ("Hinweisseite") of an event."""

    class Visibility(models.TextChoices):
        PUBLIC = "public", "Public"
        REGISTERED = "registered", "Registered"

    event = models.ForeignKey(
        "events.Event", on_delete=models.CASCADE, related_name="pages"
    )
    slug = models.SlugField(max_length=60)
    title = models.CharField(max_length=200)
    body = models.TextField(blank=True)
    position = models.IntegerField(default=0)
    visibility = models.CharField(
        max_length=20, choices=Visibility.choices, default=Visibility.PUBLIC
    )
    is_published = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["position", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["event", "slug"], name="program_page_unique_slug"
            )
        ]

    def __str__(self):
        return f"{self.event_id}/{self.slug}"

    def clean(self):
        if self.slug in RESERVED_PAGE_SLUGS:
            raise ValidationError(
                {
                    "slug": ValidationError(
                        _("This slug is reserved."), code="slug_reserved"
                    )
                }
            )

    def _body_fields(self):
        langs = getattr(settings, "MODELTRANSLATION_LANGUAGES", ())
        names = [f"body_{lang}" for lang in langs]
        return [n for n in names if hasattr(self, n)] or ["body"]

    def save(self, *args, **kwargs):
        for name in self._body_fields():
            setattr(self, name, clean_html(getattr(self, name)))
        super().save(*args, **kwargs)


TRACK_COLORS = ("red", "blue", "green", "amber", "violet", "teal", "slate", "pink")


class Track(models.Model):
    """Thematic track of an event's program."""

    event = models.ForeignKey(
        "events.Event", on_delete=models.CASCADE, related_name="tracks"
    )
    name = models.CharField(max_length=200)
    position = models.IntegerField(default=0)
    color = models.CharField(
        max_length=20, choices=[(c, c) for c in TRACK_COLORS], default="blue"
    )

    class Meta:
        ordering = ["position", "id"]

    def __str__(self):
        return self.name


class Room(models.Model):
    """Room of an event in which items are placed in the planner."""

    event = models.ForeignKey(
        "events.Event", on_delete=models.CASCADE, related_name="rooms"
    )
    name = models.CharField(max_length=200)
    position = models.IntegerField(default=0)

    class Meta:
        ordering = ["position", "id"]

    def __str__(self):
        return self.name


class Item(models.Model):
    """Program item: a session (submitted or created by the team) or a break."""

    class Kind(models.TextChoices):
        SESSION = "session", "Session"
        BREAK = "break", "Break"

    class Status(models.TextChoices):
        SUBMITTED = "submitted", "Submitted"
        ACCEPTED = "accepted", "Accepted"
        REJECTED = "rejected", "Rejected"
        WITHDRAWN = "withdrawn", "Withdrawn"

    event = models.ForeignKey(
        "events.Event", on_delete=models.CASCADE, related_name="items"
    )
    kind = models.CharField(
        max_length=20, choices=Kind.choices, default=Kind.SESSION
    )
    title = models.CharField(max_length=200)
    # Plain text, at most 3000 characters (checked in serializer/service).
    abstract = models.TextField(blank=True)
    duration_minutes = models.PositiveIntegerField()
    track = models.ForeignKey(
        Track, on_delete=models.SET_NULL, null=True, blank=True, related_name="items"
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.ACCEPTED
    )
    submitted_by = models.ForeignKey(
        "registrations.Registration",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="contributions",
    )
    consent_at = models.DateTimeField(null=True, blank=True)
    decided_at = models.DateTimeField(null=True, blank=True)
    decision_notified_at = models.DateTimeField(null=True, blank=True)
    internal_note = models.TextField(blank=True)
    # Placement in the planner (see program/placement.py).
    date = models.DateField(null=True, blank=True)
    start_time = models.TimeField(null=True, blank=True)
    room = models.ForeignKey(
        Room, on_delete=models.SET_NULL, null=True, blank=True, related_name="items"
    )
    plenary = models.BooleanField(default=False)
    # Last relevant change after publication; version counts placement edits.
    changed_at = models.DateTimeField(null=True, blank=True)
    version = models.PositiveIntegerField(default=1)
    notified_placement = models.JSONField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.title

    @property
    def is_placed(self):
        return bool(
            self.date and self.start_time and (self.room_id or self.plenary)
        )


class Contributor(models.Model):
    """Person contributing to an item."""

    item = models.ForeignKey(
        Item, on_delete=models.CASCADE, related_name="contributors"
    )
    position = models.IntegerField(default=0)
    name = models.CharField(max_length=200)
    affiliation = models.CharField(max_length=200, blank=True)
    registration = models.ForeignKey(
        "registrations.Registration",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )

    class Meta:
        ordering = ["position", "id"]

    def __str__(self):
        return self.name
