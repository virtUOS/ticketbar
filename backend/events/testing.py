# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Test factories for events."""
import itertools
from datetime import timedelta

from django.utils.timezone import now

from events.models import Event, Quota
from organizers.models import Organizer

_counter = itertools.count(1)


def make_organizer(**overrides):
    n = next(_counter)
    defaults = {
        "name": f"Veranstalter {n}",
        "slug": f"veranstalter-{n}",
        "contact_email": f"kontakt{n}@example.org",
        "consent_label": f"V{n}",
    }
    defaults.update(overrides)
    return Organizer.objects.create(**defaults)


def make_event(organizer=None, **overrides):
    n = next(_counter)
    start = now() + timedelta(days=14)
    defaults = {
        "organizer": organizer or make_organizer(),
        "slug": f"veranstaltung-{n}",
        "title": f"Veranstaltung {n}",
        "status": Event.Status.PUBLISHED,
        "starts_at": start,
        "ends_at": start + timedelta(hours=3),
    }
    defaults.update(overrides)
    event = Event.objects.create(**defaults)
    make_quota(event)
    return event


def make_quota(event, **overrides):
    last = event.quotas.order_by("-position").first()
    defaults = {
        "event": event,
        "name": "Allgemein",
        "seats": 10,
        "access": Quota.Access.PUBLIC,
        "acceptance": Quota.Acceptance.AUTO,
        "when_full": Quota.WhenFull.WAITLIST,
        "position": last.position + 1 if last else 0,
    }
    defaults.update(overrides)
    return Quota.objects.create(**defaults)
