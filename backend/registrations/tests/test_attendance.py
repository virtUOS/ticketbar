# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest import TestCase

from registrations import attendance

START = datetime(2026, 12, 10, 10, 0, tzinfo=UTC)


def stub(**kw):
    values = dict(
        starts_at=START,
        attendance_enabled=True,
        attendance_request_days=5,
        attendance_deadline_days=2,
        promote_until_hours_before=None,
    )
    values.update(kw)
    return SimpleNamespace(**values)


def at(day, hour=10):
    return datetime(2026, 12, day, hour, 0, tzinfo=UTC)


class TimeHelperTests(TestCase):
    def test_request_and_deadline(self):
        e = stub()
        self.assertEqual(attendance.request_time(e), at(5))
        self.assertEqual(attendance.event_deadline(e), at(8))

    def test_late_due(self):
        e = stub()
        self.assertEqual(attendance.late_due(e, at(7), 48), at(9))
        self.assertIsNone(attendance.late_due(e, at(8, 11), 48))
        self.assertEqual(attendance.late_due(e, at(4, 0), 24), at(8))

    def test_disabled(self):
        e = stub(attendance_enabled=False)
        self.assertIsNone(attendance.request_time(e))
        self.assertIsNone(attendance.event_deadline(e))
        self.assertIsNone(attendance.late_due(e, at(4), 24))
        self.assertFalse(attendance.request_window_open(e, at(6)))

    def test_reminder_time(self):
        self.assertEqual(attendance.reminder_time(stub(), 7), at(3))

    def test_request_window_open(self):
        e = stub()
        self.assertFalse(attendance.request_window_open(e, at(5, 9)))
        self.assertTrue(attendance.request_window_open(e, at(5, 10)))
        self.assertTrue(attendance.request_window_open(e, at(10, 9)))
        self.assertFalse(attendance.request_window_open(e, at(10, 10)))

    def test_deadline_after_promote_cutoff(self):
        self.assertTrue(attendance.deadline_after_promote_cutoff(stub(promote_until_hours_before=72)))
        self.assertFalse(attendance.deadline_after_promote_cutoff(stub(promote_until_hours_before=24)))
        self.assertFalse(attendance.deadline_after_promote_cutoff(stub(promote_until_hours_before=None)))
