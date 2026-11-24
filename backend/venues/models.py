# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Venues (Orte) where events take place."""
from django.db import models

from organizers.models import Organizer


class Venue(models.Model):
    organizer = models.ForeignKey(
        Organizer, on_delete=models.PROTECT, related_name="venues"
    )
    name = models.CharField(max_length=200)
    street = models.CharField(max_length=200)
    postal_code = models.CharField(max_length=20)
    city = models.CharField(max_length=200)
    room = models.CharField(max_length=200, blank=True)
    directions = models.TextField(blank=True)
    accessibility = models.TextField(blank=True)
    map_url = models.URLField(blank=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name

    def one_line(self):
        """Single-line address, e.g. for the ICS LOCATION field.

        Empty parts are skipped; postal code and city form one part.
        """
        locality = " ".join(p for p in (self.postal_code, self.city) if p)
        parts = (self.name, self.room, self.street, locality)
        return ", ".join(p for p in parts if p)
