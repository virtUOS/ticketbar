# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Demo data for local development (idempotent, DEBUG only)."""
from datetime import datetime, time, timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from events import codes
from events.models import Event, InviteCode, Question, Quota, TeamMember
from organizers.models import GroupGrant, Organizer, OrganizerAdmin
from registrations import services
from venues.models import Venue


class Command(BaseCommand):
    help = "Create demo organizer, venue, event, quotas, question, VIP codes, roles and registrations."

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

        self._memberships(organizer, event)
        self._registrations(event, vip)

    def _memberships(self, organizer, event):
        """Roles for the Keycloak demo users (they exist after their first login)."""
        users = get_user_model().objects
        admin = users.filter(username="admin-demo").first()
        if admin:
            OrganizerAdmin.objects.get_or_create(organizer=organizer, user=admin)
            self.stdout.write("admin-demo is organizer admin of House of Innovation.")
        demo = users.filter(username="demo").first()
        if demo:
            TeamMember.objects.get_or_create(event=event, user=demo)
            self.stdout.write(f"demo is team member of /{event.slug}.")
        self.stdout.write(
            "Note: demo and admin-demo must log in once before running this seed "
            "again to get their memberships."
        )

    def _registrations(self, event, vip):
        """Three registrations in different statuses, only for an event without any."""
        if event.registrations.exists():
            return
        # VIP: one seat with manual review, so the second code holder waits.
        Quota.objects.filter(pk=vip.pk).update(
            seats=1, acceptance=Quota.Acceptance.REVIEW
        )
        code = vip.invite_codes.first().code
        entries = [
            ("Anna Beispiel", "anna@example.org", None),  # open quota: confirmed
            ("Ben Prüfer", "ben@example.org", code),  # VIP review: pending
            ("Clara Warteliste", "clara@example.org", code),  # VIP full: waitlisted
        ]
        for name, email, entry_code in entries:
            registration = services.register(
                event,
                name=name,
                email=email,
                answers={str(q.id): q.options[0] for q in event.questions.all()},
                language="de",
                code=entry_code,
            )
            services.verify(registration)
            self.stdout.write(f"Demo registration: {email} ({registration.status})")
