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
