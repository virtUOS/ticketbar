# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from io import StringIO

from django.core.management import call_command
from django.test import TestCase, override_settings

from events.models import QuestionTemplate


class SeedDemoTemplatesTests(TestCase):
    @override_settings(DEBUG=True)
    def test_seed_demo_creates_templates(self):
        call_command("seed_demo", stdout=StringIO())
        call_command("seed_demo", stdout=StringIO())
        templates = QuestionTemplate.objects.all()
        self.assertEqual(
            [t.label_de for t in templates],
            ["Ernährung", "Barrierefreiheit", "Fachbereich", "Berufsgruppe"],
        )
        for template in templates:
            self.assertTrue(template.label_en)
            self.assertTrue(template.options)
            self.assertEqual(len(template.options_en), len(template.options))
        self.assertTrue(all(t.is_active and not t.required for t in templates))


class SeedDemoProgramTests(TestCase):
    @override_settings(DEBUG=True)
    def test_seed_demo_idempotent_program(self):
        from events.models import Event
        from program.models import Item, Room, Track

        def counts():
            event = Event.objects.get(slug="design-sprint")
            return (
                Room.objects.filter(event=event).count(),
                Track.objects.filter(event=event).count(),
                Item.objects.filter(event=event).count(),
            )

        call_command("seed_demo", stdout=StringIO())
        first = counts()
        call_command("seed_demo", stdout=StringIO())
        self.assertEqual(first, counts())

        event = Event.objects.get(slug="design-sprint")
        self.assertEqual(first[:2], (2, 2))
        self.assertEqual(len(event.days.all()), 2)
        breaks = Item.objects.filter(event=event, kind=Item.Kind.BREAK)
        self.assertEqual(breaks.count(), 2)
        self.assertTrue(all(b.is_placed and b.plenary for b in breaks))
        self.assertEqual(len({b.date for b in breaks}), 2)
        sessions = Item.objects.filter(
            event=event, kind=Item.Kind.SESSION, status=Item.Status.ACCEPTED
        )
        self.assertEqual(sessions.count(), 3)
        self.assertEqual(sum(1 for s in sessions if s.is_placed), 2)
        # The seeded plan has no conflicts.
        from program import planning

        self.assertEqual(planning.plan_payload(event)["warnings"], [])

    @override_settings(DEBUG=True)
    def test_seed_demo_publishes_program(self):
        from events.models import Event
        from program.visibility import has_public_program

        call_command("seed_demo", stdout=StringIO())
        event = Event.objects.get(slug="design-sprint")
        self.assertTrue(event.program_published)
        self.assertTrue(has_public_program(event))

    @override_settings(DEBUG=True)
    def test_three_days_and_rooms_left_from_crashed_run(self):
        """An older dev DB: three days and two rooms, but no items yet."""
        from datetime import time, timedelta

        from events import schedule
        from events.models import Event
        from program import planning
        from program.models import Item, Room, Track

        call_command("seed_demo", stdout=StringIO())
        event = Event.objects.get(slug="design-sprint")
        start = event.days.order_by("date").first().date
        Item.objects.filter(event=event).delete()
        Track.objects.filter(event=event).delete()
        schedule.set_days(
            event,
            [
                {"date": start + timedelta(days=i), "start_time": time(9, 0),
                 "duration_minutes": 450}
                for i in range(3)
            ],
        )
        rooms = list(Room.objects.filter(event=event).values_list("pk", flat=True))
        self.assertEqual(len(rooms), 2)

        call_command("seed_demo", stdout=StringIO())
        self.assertEqual(
            sorted(Room.objects.filter(event=event).values_list("pk", flat=True)), sorted(rooms)
        )
        self.assertEqual(Track.objects.filter(event=event).count(), 2)
        items = Item.objects.filter(event=event)
        self.assertEqual(items.count(), 5)
        dates = sorted(d.date for d in event.days.all())
        self.assertEqual(len(dates), 3)
        self.assertEqual({i.date for i in items if i.is_placed}, set(dates[:2]))
        self.assertEqual(planning.plan_payload(event)["warnings"], [])

        call_command("seed_demo", stdout=StringIO())
        self.assertEqual(items.count(), 5)

    @override_settings(DEBUG=True)
    def test_single_day_event_gets_program(self):
        from datetime import time

        from events import schedule
        from events.models import Event
        from program import planning
        from program.models import Item, Room

        call_command("seed_demo", stdout=StringIO())
        event = Event.objects.get(slug="design-sprint")
        start = event.days.order_by("date").first().date
        Item.objects.filter(event=event).delete()
        Room.objects.filter(event=event).delete()
        schedule.set_days(
            event, [{"date": start, "start_time": time(9, 0), "duration_minutes": 450}]
        )
        call_command("seed_demo", stdout=StringIO())
        items = Item.objects.filter(event=event)
        self.assertEqual(items.count(), 4)  # one break, three sessions
        self.assertEqual(Room.objects.filter(event=event).count(), 2)
        self.assertEqual(planning.plan_payload(event)["warnings"], [])


class SeedDemoFoldersTests(TestCase):
    @override_settings(DEBUG=True)
    def test_folders_seeded_idempotent(self):
        from organizers.models import Organizer, OrganizerFolder

        call_command("seed_demo", stdout=StringIO())
        call_command("seed_demo", stdout=StringIO())

        self.assertEqual(OrganizerFolder.objects.count(), 2)
        uos = OrganizerFolder.objects.get(slug="uos")
        wiwi = OrganizerFolder.objects.get(slug="wiwi")
        self.assertEqual(uos.name, "Universität Osnabrück")
        self.assertIsNone(uos.parent)
        self.assertEqual(wiwi.name, "Fachbereich Wirtschaftswissenschaften")
        self.assertEqual(wiwi.parent, uos)
        self.assertEqual(Organizer.objects.get(slug="hoi").folder, uos)

    @override_settings(DEBUG=True)
    def test_existing_folder_of_hoi_is_kept(self):
        from organizers.models import Organizer, OrganizerFolder

        call_command("seed_demo", stdout=StringIO())
        wiwi = OrganizerFolder.objects.get(slug="wiwi")
        Organizer.objects.filter(slug="hoi").update(folder=wiwi)
        call_command("seed_demo", stdout=StringIO())
        self.assertEqual(Organizer.objects.get(slug="hoi").folder, wiwi)
