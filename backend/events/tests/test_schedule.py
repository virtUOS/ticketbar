# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from datetime import date, datetime, time, timedelta
from datetime import timezone as dt_tz
from importlib import import_module

from django.apps import apps
from django.db import transaction
from django.test import TestCase, override_settings
from django.utils.timezone import make_aware

from events import schedule
from events.models import Event, EventDay
from events.schedule import ScheduleError, set_days, validate_days
from events.testing import make_event, make_organizer
from venues.models import Venue


def day(d="2026-12-02", t="09:00", minutes=210):
    return {
        "date": date.fromisoformat(d),
        "start_time": time.fromisoformat(t),
        "duration_minutes": minutes,
    }


class ValidateTests(TestCase):
    def test_validate_accepts_grid(self):
        for t in ("09:00", "22:00", "06:00"):
            self.assertEqual(validate_days([day(t=t)]), [])

    def test_validate_rejects(self):
        cases = [
            ([], ["required"]),
            ([day(d=f"2026-12-{i:02d}") for i in range(1, 16)], ["too_many"]),
            ([day(), day()], ["duplicate_date"]),
            ([day(t="09:10")], ["start_grid"]),
            ([day(t="09:00:30")], ["start_grid"]),
            ([day(t="22:15")], ["start_hours"]),
            ([day(t="05:45")], ["start_hours"]),
            ([day(minutes=50)], ["duration_grid"]),
            ([day(minutes=0)], ["duration_range"]),
            ([day(minutes=735)], ["duration_range"]),
        ]
        for days, expected in cases:
            with self.subTest(expected=expected, days=len(days)):
                self.assertEqual(validate_days(days), expected)

    def test_codes_are_unique(self):
        codes = validate_days([day(t="09:10"), day(t="09:20")])
        self.assertEqual(codes, ["duplicate_date", "start_grid"])

    @override_settings(TICKETBAR_START_HOUR_MIN=7, TICKETBAR_START_HOUR_MAX=20)
    def test_limits_follow_settings(self):
        self.assertEqual(validate_days([day(t="06:00")]), ["start_hours"])
        self.assertEqual(schedule.limits()["start_hour_min"], 7)
        self.assertEqual(schedule.limits()["start_hour_max"], 20)


class BoundsTests(TestCase):
    def test_bounds_over_midnight(self):
        start, end = schedule.day_bounds(day(t="22:00", minutes=240))
        self.assertEqual(end, make_aware(datetime(2026, 12, 3, 2, 0)))
        self.assertEqual(end.hour, 2)
        self.assertEqual(end.day, 3)

    def test_duration_is_elapsed_time_across_dst(self):
        for d, end_h, offset in (("2026-10-24", 3, 1), ("2026-03-28", 5, 2)):
            start, end = schedule.day_bounds(day(d=d, t="22:00", minutes=360))
            self.assertEqual(
                end.astimezone(dt_tz.utc) - start.astimezone(dt_tz.utc),
                timedelta(hours=6),
            )
            self.assertEqual(end.hour, end_h)
            self.assertEqual(end.utcoffset(), timedelta(hours=offset))

    def test_bounds_across_dst(self):
        a, _ = schedule.day_bounds(day(d="2026-10-24"))
        b, _ = schedule.day_bounds(day(d="2026-10-25"))
        self.assertEqual(a.astimezone(dt_tz.utc).hour, 7)
        self.assertEqual(b.astimezone(dt_tz.utc).hour, 8)


class SetDaysTests(TestCase):
    def setUp(self):
        self.ev = make_event()

    def _set(self, days):
        with transaction.atomic():
            ev = Event.objects.select_for_update().get(pk=self.ev.pk)
            changed = set_days(ev, days)
        return ev, changed

    def test_set_days_derives_event_bounds(self):
        days = [day("2026-12-03", "10:00", 60), day("2026-12-02", "09:00", 120)]
        ev, changed = self._set(days)
        self.assertTrue(changed)
        self.assertEqual(ev.starts_at, make_aware(datetime(2026, 12, 2, 9, 0)))
        self.assertEqual(ev.ends_at, make_aware(datetime(2026, 12, 3, 11, 0)))
        self.assertEqual(
            list(EventDay.objects.filter(event=ev).values_list("date", flat=True)),
            [date(2026, 12, 2), date(2026, 12, 3)],
        )

    def test_set_days_middle_change_bumps_sequence(self):
        days = [day("2026-12-01"), day("2026-12-02"), day("2026-12-03")]
        self._set(days)
        before = Event.objects.get(pk=self.ev.pk)
        days[1] = day("2026-12-02", "10:00")
        ev, changed = self._set(days)
        self.assertTrue(changed)
        self.assertEqual(ev.ics_sequence, before.ics_sequence + 1)
        after = Event.objects.get(pk=self.ev.pk)
        self.assertEqual(after.ics_sequence, before.ics_sequence + 1)
        self.assertEqual((after.starts_at, after.ends_at), (before.starts_at, before.ends_at))

    def test_set_days_unchanged_returns_false(self):
        days = [day("2026-12-01"), day("2026-12-02")]
        self._set(days)
        before = Event.objects.get(pk=self.ev.pk)
        _, changed = self._set(days)
        self.assertFalse(changed)
        self.assertEqual(Event.objects.get(pk=self.ev.pk).ics_sequence, before.ics_sequence)

    def test_set_days_invalid_raises(self):
        with self.assertRaises(ScheduleError) as cm:
            self._set([])
        self.assertEqual(cm.exception.codes, ["required"])


class LocationLineTests(TestCase):
    def test_location_line_combines_venue_and_text(self):
        venue = Venue.objects.create(
            organizer=make_organizer(),
            name="Haus",
            street="Weg 1",
            postal_code="49074",
            city="Osnabrück",
        )
        ev = make_event(venue=venue, location_text="Raum 2\nFoyer")
        self.assertEqual(ev.location_line(), f"{venue.one_line()}\nRaum 2\nFoyer")
        ev.venue = None
        self.assertEqual(ev.location_line(), "Raum 2\nFoyer")


class MigrationTests(TestCase):
    def test_migration_keeps_bounds(self):
        start = make_aware(datetime(2026, 12, 2, 14, 7))
        ev = make_event(starts_at=start, ends_at=start + timedelta(minutes=165))
        Event.objects.filter(pk=ev.pk).update(ics_sequence=3)
        ev.days.all().delete()
        mod = import_module("events.migrations.0007_eventday_location_text")
        mod.create_days(apps, None)
        ev.refresh_from_db()
        d = ev.days.get()
        self.assertEqual(
            (d.date, d.start_time, d.duration_minutes),
            (date(2026, 12, 2), time(14, 7), 165),
        )
        self.assertEqual((ev.starts_at, ev.ends_at, ev.ics_sequence), (start, start + timedelta(minutes=165), 3))


class LegacyResendTests(TestCase):
    def test_unchanged_legacy_day_is_not_validated(self):
        event = make_event()
        EventDay.objects.filter(event=event).update(
            start_time=time(14, 7), duration_minutes=165
        )
        d = event.days.get()
        legacy = {"date": d.date, "start_time": time(14, 7), "duration_minutes": 165}
        with transaction.atomic():
            self.assertFalse(set_days(event, [legacy]))
        with self.assertRaises(ScheduleError):
            set_days(event, [{**legacy, "duration_minutes": 170}])


class DayCountTests(TestCase):
    def test_high_water_mark_survives_removal(self):
        ev = make_event()
        days = [day("2026-12-01"), day("2026-12-02"), day("2026-12-03")]
        with transaction.atomic():
            ev = Event.objects.select_for_update().get(pk=ev.pk)
            set_days(ev, days)
            self.assertEqual(ev.ics_day_count, 3)
            set_days(ev, days[:2])
        self.assertEqual(Event.objects.get(pk=ev.pk).ics_day_count, 3)

    def test_date_range(self):
        self.assertEqual(validate_days([day("9999-12-31")]), ["date_range"])
        self.assertEqual(validate_days([day("1999-12-31")]), ["date_range"])
        self.assertEqual(validate_days([day("2100-12-31")]), [])

    def test_single_day_bounds_are_exact(self):
        ev = make_event()
        ev.starts_at = ev.starts_at.replace(second=30)
        self.assertEqual(
            schedule.event_day_bounds(ev), [(ev.starts_at, ev.ends_at)]
        )
