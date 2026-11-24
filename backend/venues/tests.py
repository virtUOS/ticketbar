# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from django.test import TestCase

from organizers.models import Organizer
from venues.models import Venue


class VenueOneLineTests(TestCase):
    def setUp(self):
        self.org = Organizer.objects.create(
            name="HOI", slug="hoi", contact_email="h@x.de", consent_label="HOI"
        )

    def _venue(self, **kwargs):
        return Venue.objects.create(
            organizer=self.org,
            name="Innovationswerkstatt",
            street="Seminarstraße 20",
            postal_code="49074",
            city="Osnabrück",
            **kwargs,
        )

    def test_one_line_skips_empty_parts(self):
        self.assertEqual(
            self._venue().one_line(),
            "Innovationswerkstatt, Seminarstraße 20, 49074 Osnabrück",
        )

    def test_one_line_includes_room_after_name(self):
        self.assertEqual(
            self._venue(room="Raum 1.04").one_line(),
            "Innovationswerkstatt, Raum 1.04, Seminarstraße 20, 49074 Osnabrück",
        )
