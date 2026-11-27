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
