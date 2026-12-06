# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Organizers (event hosts), their memberships and OIDC group grants."""
import secrets
from datetime import timedelta

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone


class OrganizerFolder(models.Model):
    """A folder grouping organizers on the public start page (max. 3 levels)."""

    name = models.CharField(max_length=200)
    slug = models.SlugField(unique=True)
    parent = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="children",
    )

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Organizer(models.Model):
    name = models.CharField(max_length=200)
    slug = models.SlugField(unique=True)
    contact_email = models.EmailField()
    # Name used in consent texts, e.g. "HOI".
    consent_label = models.CharField(max_length=200)
    # Personal data of an event is deleted this many days after it ends.
    retention_days = models.PositiveIntegerField(
        default=180, validators=[MinValueValidator(30), MaxValueValidator(3650)]
    )

    folder = models.ForeignKey(
        OrganizerFolder,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="organizers",
    )

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Membership(models.Model):
    """A user's level in an organizer: admin, editor or member."""

    class Role(models.TextChoices):
        ADMIN = "admin", "Admin"
        EDITOR = "editor", "Editor"
        MEMBER = "member", "Member"

    RANK = {"member": 0, "editor": 1, "admin": 2}

    organizer = models.ForeignKey(
        Organizer, on_delete=models.CASCADE, related_name="memberships"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="organizer_memberships",
    )
    role = models.CharField(max_length=10, choices=Role.choices)
    added_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    added_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organizer", "user"], name="unique_membership"
            )
        ]

    def __str__(self):
        return f"{self.user} @ {self.organizer} ({self.role})"


def _invitation_token():
    return secrets.token_urlsafe(32)


class OrganizerInvitation(models.Model):
    """Invitation by mail to join an organizer; same life cycle as
    ``events.TeamInvitation``. Admins are never invited (editor/member only)."""

    VALID_DAYS = 14

    class Role(models.TextChoices):
        EDITOR = "editor", "Editor"
        MEMBER = "member", "Member"

    organizer = models.ForeignKey(
        Organizer, on_delete=models.CASCADE, related_name="invitations"
    )
    # Normalised (stripped, lower case).
    email = models.EmailField()
    role = models.CharField(max_length=10, choices=Role.choices)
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
        return f"{self.email} @ {self.organizer} ({self.role})"


class GroupGrant(models.Model):
    """Lets members of an OIDC group create events for an organizer.

    group == "*" grants every OIDC account.
    """

    organizer = models.ForeignKey(
        Organizer, on_delete=models.CASCADE, related_name="group_grants"
    )
    group = models.CharField(max_length=255)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organizer", "group"], name="unique_group_grant"
            )
        ]

    def __str__(self):
        return f"{self.group} -> {self.organizer}"

    def save(self, *args, **kwargs):
        # Same normalisation as accounts.roles.groups_of applies to claims.
        self.group = (self.group or "").strip().strip("/")
        super().save(*args, **kwargs)
