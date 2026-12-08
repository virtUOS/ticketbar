# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Demo data for local development (idempotent, DEBUG only)."""
from datetime import time, timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone, translation

from events import codes, schedule
from events.models import Event, InviteCode, Question, QuestionTemplate, Quota, TeamMember
from organizers.models import LoginRule, Membership, Organizer, OrganizerFolder
from program.models import Item, Room, Track
from registrations import services
from venues.models import Venue


class Command(BaseCommand):
    help = "Create demo organizer, venue, event, quotas, question, VIP codes, roles and registrations."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("seed_demo only runs with DJANGO_DEBUG=1.")
        # Translated fields are written per column (``*_de``/``*_en``), so the
        # active language never decides where a text lands.
        with translation.override("de"):
            self._seed()

    def _seed(self):
        now = timezone.now()

        organizer, _ = Organizer.objects.get_or_create(
            slug="hoi",
            defaults={
                "name": "House of Innovation",
                "contact_email": "hoi@example.org",
                "consent_label": "Ich möchte über weitere Veranstaltungen informiert werden.",
                "retention_days": 180,
            },
        )
        LoginRule.objects.get_or_create(organizer=organizer, all_accounts=True)
        uos, _ = OrganizerFolder.objects.get_or_create(
            slug="uos", defaults={"name": "Universität Osnabrück"}
        )
        OrganizerFolder.objects.get_or_create(
            slug="wiwi",
            defaults={"name": "Fachbereich Wirtschaftswissenschaften", "parent": uos},
        )
        if organizer.folder_id is None:
            organizer.folder = uos
            organizer.save(update_fields=["folder"])
        venue = (
            Venue.objects.filter(organizer=organizer)
            .filter(Q(name_de="House of Innovation") | Q(name_en="House of Innovation"))
            .order_by("pk")
            .first()
        )
        if venue is None:
            venue = Venue.objects.create(
                organizer=organizer,
                name_de="House of Innovation",
                name_en="House of Innovation",
                street="Musterstraße 1",
                postal_code="49074",
                city="Osnabrück",
                room="Raum 1",
            )
        _repair_german(venue, "name")

        day = timezone.localdate() + timedelta(days=21)
        event = _demo_event(
            organizer,
            "design-thinking-basics",
            "Design Thinking Basics",
            "Einführung in Design Thinking.",
            "Introduction to design thinking.",
            venue,
            [{"date": day, "start_time": time(14, 0), "duration_minutes": 180}],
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
        # Uni-only quota: needs the participant university login to book.
        Quota.objects.get_or_create(
            event=event,
            name="Uni-Angehörige",
            defaults={
                "position": 3,
                "seats": 4,
                "uni_only": True,
                "uni_all_accounts": True,
            },
        )

        question = (
            Question.objects.filter(event=event)
            .filter(Q(label_de="Ernährung") | Q(label_en="Dietary requirements"))
            .order_by("pk")
            .first()
        )
        if question is None:
            question = Question.objects.create(
                event=event,
                label_de="Ernährung",
                label_en="Dietary requirements",
                kind=Question.Kind.CHOICE,
                options=["keine Einschränkung", "vegetarisch", "vegan", "Sonstiges"],
                required=True,
            )
        _repair_german(question, "label")

        if not vip.invite_codes.exists():
            codes.generate(vip, kind=InviteCode.Kind.SHARED, count=2, max_uses=3)
        for invite in vip.invite_codes.all():
            self.stdout.write(f"VIP code: {invite.code}")
        self.stdout.write(f"Demo event: /e/{event.slug}")
        self.stdout.write(f"Public page: /e/{event.slug}")
        self.stdout.write(f"Embed (organizer): /embed?organizer={organizer.slug}")

        sprint_start = _next_weekday(timezone.localdate() + timedelta(days=21))
        sprint = _demo_event(
            organizer,
            "design-sprint",
            "Design Sprint",
            "Zwei Tage vom Problem zum Prototyp.",
            "Two days from problem to prototype.",
            venue,
            [
                {"date": sprint_start + timedelta(days=i), "start_time": time(9, 0),
                 "duration_minutes": 450}
                for i in range(2)
            ],
        )
        Quota.objects.get_or_create(
            event=sprint,
            name="Allgemein",
            defaults={"position": 0, "seats": 12, "access": Quota.Access.PUBLIC},
        )
        self.stdout.write(f"Demo event (two days): /e/{sprint.slug}")
        self._program(sprint)

        self._templates()
        self._memberships(organizer, event)
        self._registrations(event, vip)

    def _program(self, event):
        """Rooms, tracks and a small plan on the first two days of the demo event.

        Skipped as soon as the event has items, so a rerun (or a plan the team
        has changed) is left alone. Existing rooms and tracks are reused (for
        example left behind by an earlier, interrupted run); missing ones are
        added. Works with any number of days >= 1 (one day: everything on it)."""
        days = [d.date for d in event.days.order_by("date")]
        if not days or event.items.exists():
            return
        first, second = days[0], days[min(1, len(days) - 1)]
        with transaction.atomic():
            rooms = list(event.rooms.order_by("position", "id"))
            for number in range(len(rooms) + 1, 3):
                rooms.append(
                    Room.objects.create(
                        event=event, name_de=f"Raum {number}", name_en=f"Room {number}",
                        position=number - 1,
                    )
                )
            tracks = list(event.tracks.order_by("position", "id"))
            for position, (name_de, name_en, color) in enumerate(
                [("Methoden", "Methods", "blue"), ("Praxis", "Practice", "green")]
            ):
                if position >= len(tracks):
                    tracks.append(
                        Track.objects.create(
                            event=event, name_de=name_de, name_en=name_en, color=color,
                            position=position,
                        )
                    )
            room_one, room_two = rooms[:2]
            methods, practice = tracks[:2]
            for day in sorted({first, second}):
                Item.objects.create(
                    event=event, kind=Item.Kind.BREAK, title_de="Mittagspause",
                    title_en="Lunch break", duration_minutes=60, date=day,
                    start_time=time(12, 0), plenary=True,
                )
            Item.objects.create(
                event=event, title_de="Interviews führen", title_en="Conducting interviews",
                duration_minutes=60, track=methods, date=first, start_time=time(10, 0),
                room=room_one,
            )
            Item.objects.create(
                event=event, title_de="Prototyp bauen", title_en="Building a prototype",
                duration_minutes=90, track=practice, date=second, start_time=time(9, 30),
                room=room_two,
            )
            Item.objects.create(
                event=event, title_de="Usability-Tests auswerten", title_en="Evaluating user tests",
                duration_minutes=45, track=practice,
            )
            # Published, so there is a public program to try out.
            event.program_published = True
            event.save(update_fields=["program_published"])
        self.stdout.write(
            f"Demo program: {event.rooms.count()} rooms, {event.tracks.count()} tracks, "
            f"{event.items.count()} items (1 not scheduled)."
        )

    def _templates(self):
        """Placeholder question library (real content comes from the university experts)."""
        for position, spec in enumerate(_TEMPLATES):
            if QuestionTemplate.objects.filter(label_de=spec["label_de"]).exists():
                continue
            QuestionTemplate.objects.create(position=position, **spec)
        self.stdout.write(f"Question templates: {QuestionTemplate.objects.count()}")

    def _memberships(self, organizer, event):
        """Roles for the Keycloak demo users (they exist after their first login)."""
        users = get_user_model().objects
        admin = users.filter(username="admin-demo").first()
        if admin:
            Membership.objects.get_or_create(
                organizer=organizer, user=admin, defaults={"role": Membership.Role.ADMIN}
            )
            self.stdout.write("admin-demo is organizer admin of House of Innovation.")
        demo = users.filter(username="demo").first()
        if demo:
            Membership.objects.get_or_create(
                organizer=organizer, user=demo, defaults={"role": Membership.Role.MEMBER}
            )
            TeamMember.objects.get_or_create(event=event, user=demo)
            self.stdout.write(f"demo is team member of /e/{event.slug}.")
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
            ("Dr.", "Anna", "Beispiel", "anna@example.org", None),  # open quota: confirmed
            ("", "Ben", "Prüfer", "ben@example.org", code),  # VIP review: pending
            ("", "Clara", "Warteliste", "clara@example.org", code),  # VIP full: waitlisted
        ]
        for title, first_name, last_name, email, entry_code in entries:
            registration = services.register(
                event,
                title=title,
                first_name=first_name,
                last_name=last_name,
                email=email,
                answers={str(q.id): q.options[0] for q in event.questions.all()},
                language="de",
                code=entry_code,
            )
            services.verify(registration)
            self.stdout.write(f"Demo registration: {email} ({registration.status})")


_DIETARY = [
    ("vegetarisch", "vegetarian"), ("vegan", "vegan"), ("glutenfrei", "gluten-free"),
    ("laktosefrei", "lactose-free"), ("halal", "halal"), ("koscher", "kosher"),
]
_ACCESS = [
    ("Rollstuhlgerechter Zugang", "Wheelchair access"),
    ("Gebärdensprachdolmetschung", "Sign language interpreting"),
    ("Höranlage", "Hearing loop"),
    ("Unterlagen in großer Schrift", "Large-print materials"),
]
_FACULTY = [(f"Fachbereich {i}", f"School {i}") for i in range(1, 11)] + [
    ("Zentrale Einrichtung", "Central unit"), ("Extern", "External"),
]
_GROUPS = [
    ("Studierende", "Students"), ("Promovierende", "Doctoral candidates"),
    ("Wissenschaftliches Personal", "Academic staff"),
    ("Technik und Verwaltung", "Technical and administrative staff"),
    ("Extern", "External"),
]


def _template(label_de, label_en, kind, pairs, hint_de="", hint_en=""):
    return {
        "label_de": label_de, "label_en": label_en, "hint_de": hint_de, "hint_en": hint_en,
        "kind": kind, "options": [de for de, _ in pairs], "options_en": [en for _, en in pairs],
        "required": False,
    }


_TEMPLATES = [
    _template(
        "Ernährung", "Dietary requirements", QuestionTemplate.Kind.MULTI, _DIETARY,
        "Wir fragen das nur für die Verpflegung dieser Veranstaltung. Die Angabe wird nach der Veranstaltung gelöscht.",
        "We only ask this for the catering of this event. Your answer is deleted after the event.",
    ),
    _template(
        "Barrierefreiheit", "Accessibility", QuestionTemplate.Kind.MULTI, _ACCESS,
        "Damit wir die Veranstaltung für Sie zugänglich machen können. Die Angabe wird nach der Veranstaltung gelöscht.",
        "So that we can make the event accessible for you. Your answer is deleted after the event.",
    ),
    _template("Fachbereich", "Faculty", QuestionTemplate.Kind.CHOICE, _FACULTY),
    _template("Berufsgruppe", "Professional group", QuestionTemplate.Kind.CHOICE, _GROUPS),
]


def _next_weekday(day):
    """``day`` itself, or the following Monday when it falls on a weekend."""
    while day.weekday() >= 5:
        day += timedelta(days=1)
    return day


def _demo_event(organizer, slug, title, summary_de, summary_en, venue, days):
    """Create the demo event once (days via ``set_days``); later runs keep it."""
    event = Event.objects.filter(slug=slug).first()
    if event is None:
        starts_at, ends_at = schedule.event_bounds(days)
        event = Event.objects.create(
            slug=slug,
            organizer=organizer,
            title_de=title,
            title_en=title,
            summary_de=summary_de,
            summary_en=summary_en,
            starts_at=starts_at,
            ends_at=ends_at,
            venue=venue,
            status=Event.Status.PUBLISHED,
        )
        schedule.set_days(event, days)
        Event.objects.filter(pk=event.pk).update(ics_sequence=0)  # nothing to update yet
    elif not event.days.exists():
        schedule.set_days(event, days)
    _repair_german(event, "title", "summary")
    return event


def _repair_german(obj, *fields):
    """Fill empty ``*_de`` columns from ``*_en`` (rows an earlier seed wrote
    in English only). Column-wise update: no ``save()`` side effects."""
    updates = {
        f"{field}_de": getattr(obj, f"{field}_en")
        for field in fields
        if not getattr(obj, f"{field}_de") and getattr(obj, f"{field}_en")
    }
    if updates:
        type(obj).objects.filter(pk=obj.pk).update(**updates)
        for name, value in updates.items():
            setattr(obj, name, value)
