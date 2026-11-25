# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Organizers (event hosts), their admins and OIDC group grants."""
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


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

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class OrganizerAdmin(models.Model):
    organizer = models.ForeignKey(
        Organizer, on_delete=models.CASCADE, related_name="admins"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="organizer_admins",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organizer", "user"], name="unique_organizer_admin"
            )
        ]

    def __str__(self):
        return f"{self.user} @ {self.organizer}"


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
