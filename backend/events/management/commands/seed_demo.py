# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Demo data for local development (idempotent, DEBUG only)."""
from datetime import datetime, time, timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from events import codes
from events.models import Event, InviteCode, Question, Quota
from organizers.models import GroupGrant, Organizer
from venues.models import Venue


class Command(BaseCommand):
    help = "Create demo organizer, venue, event, quotas, question and VIP codes."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("seed_demo only runs with DJANGO_DEBUG=1.")
        now = timezone.now()

        organizer, _ = Organizer.objects.get_or_create(
            slug="hoi",
            defaults={
                "name": "House of Innovation",
                "contact_email": "hoi@example.org",
                "consent_label": "Ich möchte über weitere Veranstaltungen informiert werden.",
            },
        )
        GroupGrant.objects.get_or_create(organizer=organizer, group="*")
        venue, _ = Venue.objects.get_or_create(
            organizer=organizer,
            name="House of Innovation",
            defaults={
                "street": "Musterstraße 1",
                "postal_code": "49074",
                "city": "Osnabrück",
                "room": "Raum 1",
            },
        )

        day = timezone.localdate() + timedelta(days=21)
        starts = timezone.make_aware(datetime.combine(day, time(14, 0)))
        event, _ = Event.objects.get_or_create(
            slug="design-thinking-basics",
            defaults={
                "organizer": organizer,
                "title": "Design Thinking Basics",
                "summary": "Einführung in Design Thinking.",
                "starts_at": starts,
                "ends_at": starts + timedelta(hours=3),
                "venue": venue,
                "status": Event.Status.PUBLISHED,
            },
        )

        general, _ = Quota.objects.get_or_create(
            event=event,
            name="Allgemein",
            defaults={
                "position": 1,
                "seats": 15,
                "acceptance": Quota.Acceptance.AUTO_UNTIL,
                "auto_limit": 10,
                "when_full": Quota.WhenFull.WAITLIST,
            },
        )
        closes = now + timedelta(days=3)
        Quota.objects.get_or_create(
            event=event,
            name="Frühbucher",
            defaults={
                "position": 0,
                "seats": 5,
                "acceptance": Quota.Acceptance.AUTO,
                "closes_at": closes,
                "release_to": general,
                "release_at": closes,
            },
        )
        vip, _ = Quota.objects.get_or_create(
            event=event,
            name="VIP",
            defaults={
                "position": 2,
                "seats": 3,
                "access": Quota.Access.CODE,
            },
        )

        question, created = Question.objects.get_or_create(
            event=event,
            label_de="Ernährung",
            defaults={
                "label_en": "Dietary requirements",
                "kind": Question.Kind.CHOICE,
                "options": [
                    "keine Einschränkung",
                    "vegetarisch",
                    "vegan",
                    "Sonstiges",
                ],
                "required": True,
            },
        )

        if not vip.invite_codes.exists():
            codes.generate(vip, kind=InviteCode.Kind.SHARED, count=2, max_uses=3)
        for invite in vip.invite_codes.all():
            self.stdout.write(f"VIP code: {invite.code}")
        self.stdout.write(f"Demo event: /{event.slug}")
