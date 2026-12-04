# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from events.testing import make_event
from program.models import Page


class PageModelTests(TestCase):
    def test_body_is_sanitised_in_both_languages(self):
        page = Page.objects.create(
            event=make_event(),
            slug="anfahrt",
            title_de="Anfahrt",
            body_de='<p onclick="x()">Hi</p><script>bad()</script>',
            body_en="<script>bad()</script><p>Hi</p>",
        )
        page.refresh_from_db()
        self.assertNotIn("script", page.body_de)
        self.assertNotIn("onclick", page.body_de)
        self.assertNotIn("script", page.body_en)
        self.assertIn("<p>Hi</p>", page.body_en)

    def test_reserved_slug_rejected(self):
        for slug in ("program", "register"):
            with self.assertRaises(ValidationError) as ctx:
                Page(event=make_event(), slug=slug, title_de="x").full_clean()
            self.assertEqual(ctx.exception.error_dict["slug"][0].code, "slug_reserved")

    def test_slug_unique_per_event_only(self):
        a, b = make_event(), make_event()
        Page.objects.create(event=a, slug="hotels", title_de="Hotels")
        Page.objects.create(event=b, slug="hotels", title_de="Hotels")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Page.objects.create(event=a, slug="hotels", title_de="Hotels 2")

    def test_defaults(self):
        page = Page.objects.create(event=make_event(), slug="x", title_de="X")
        self.assertEqual(page.visibility, Page.Visibility.PUBLIC)
        self.assertFalse(page.is_published)
