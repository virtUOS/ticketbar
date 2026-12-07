# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from datetime import timedelta
from itertools import count

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.utils.timezone import now

from events.testing import make_event
from program import services
from program.models import Item, Track
from registrations.engine.status import (
    CANCELLED,
    CONFIRMED,
    PENDING,
    REJECTED,
    WAITLISTED,
)
from registrations.models import Registration, TimelineEntry
from registrations.services import RegistrationError
from registrations.services import register as services_register

_emails = count()


def make_registration(event, status=CONFIRMED, verified=True, language="de"):
    return Registration.objects.create(
        event=event,
        quota=event.quotas.get(),
        name="Ada Lovelace",
        email=f"ada{next(_emails)}@x.de",
        language=language,
        status=status,
        email_verified_at=now() if verified else None,
    )


class ProgramSubmitTests(TestCase):
    def setUp(self):
        self.event = make_event(
            submissions_enabled=True,
            submission_durations=[20, 45],
        )
        self.track = Track.objects.create(event=self.event, name_de="KI")
        self.reg = make_registration(self.event)

    def data(self, **kw):
        base = {
            "title": "Mein Vortrag",
            "abstract": "Worum es geht.",
            "duration_minutes": 20,
            "track": self.track.id,
            "contributors": [{"name": "Grace Hopper", "affiliation": "Navy"}],
            "consent": True,
            "affiliation": "Uni OS",
        }
        base.update(kw)
        return base

    def test_contributor_with_maximum_length_name(self):
        reg = services_register(
            self.event, title="t" * 50, first_name="f" * 70, last_name="l" * 70,
            email="max@x.de", answers={}, language="de",
        )
        self.assertLessEqual(len(reg.name), 200)
        Registration.objects.filter(pk=reg.pk).update(
            status=CONFIRMED, email_verified_at=now()
        )
        reg.refresh_from_db()
        item = services.submit(reg, self.data())
        own = item.contributors.get(registration=reg)
        self.assertEqual(own.name, reg.name)

    def assertCode(self, ctx, code):
        self.assertEqual(ctx.exception.code, code)

    def assertLockOrder(self, queries, tables):
        """The rows are locked (FOR UPDATE) in the global order of ``tables``."""
        locked = []
        for q in queries.captured_queries:
            if "FOR UPDATE" not in q["sql"]:
                continue
            table = q["sql"].split(" FROM ", 1)[1].split()[0].strip('"')
            if table in tables and table not in locked:
                locked.append(table)
        self.assertEqual(locked, tables)

    def assertField(self, field, code, **kw):
        with self.assertRaises(RegistrationError) as ctx:
            services.submit(self.reg, self.data(**kw))
        self.assertEqual(ctx.exception.code, "invalid")
        self.assertEqual(ctx.exception.fields, {field: [code]})

    # Submitting

    def test_confirmed_can_submit_and_timeline_entry_written(self):
        self.assertIsNone(services.may_submit(self.reg))
        when = now()
        item = services.submit(self.reg, self.data(), now=when)
        item.refresh_from_db()
        self.assertEqual(item.status, Item.Status.SUBMITTED)
        self.assertEqual(item.kind, Item.Kind.SESSION)
        self.assertEqual(item.event, self.event)
        self.assertEqual(item.submitted_by, self.reg)
        self.assertEqual(item.consent_at, when)
        self.assertEqual(item.title_de, "Mein Vortrag")
        self.assertFalse(item.title_en)
        self.assertEqual(item.abstract_de, "Worum es geht.")
        self.assertFalse(item.abstract_en)
        self.assertEqual(item.duration_minutes, 20)
        self.assertEqual(item.track, self.track)
        people = list(item.contributors.all())
        self.assertEqual(len(people), 2)
        self.assertEqual(people[0].position, 0)
        self.assertEqual(people[0].name, "Ada Lovelace")
        self.assertEqual(people[0].affiliation, "Uni OS")
        self.assertEqual(people[0].registration, self.reg)
        self.assertEqual(people[1].name, "Grace Hopper")
        self.assertEqual(people[1].affiliation, "Navy")
        self.assertIsNone(people[1].registration)
        entry = TimelineEntry.objects.get(
            registration=self.reg, kind=TimelineEntry.Kind.CONTRIBUTION_SUBMITTED
        )
        self.assertEqual(entry.data, {"item": item.id, "title": "Mein Vortrag"})
        self.assertEqual(entry.created_at, when)

    def test_english_registration_stores_english_columns(self):
        reg = make_registration(self.event, language="en")
        item = services.submit(reg, self.data(title="My talk", abstract="About"))
        item.refresh_from_db()
        self.assertEqual(item.title_en, "My talk")
        self.assertFalse(item.title_de)
        self.assertEqual(item.abstract_en, "About")
        self.assertFalse(item.abstract_de)

    def test_waitlisted_can_submit(self):
        reg = make_registration(self.event, status=WAITLISTED)
        self.assertIsNone(services.may_submit(reg))
        services.submit(reg, self.data())
        self.assertEqual(reg.contributions.count(), 1)

    def test_cancelled_rejected_pending_cannot_submit(self):
        for status in (CANCELLED, REJECTED, PENDING):
            reg = make_registration(self.event, status=status)
            self.assertEqual(services.may_submit(reg), "not_eligible")
            with self.assertRaises(RegistrationError) as ctx:
                services.submit(reg, self.data())
            self.assertCode(ctx, "not_eligible")
        self.assertFalse(Item.objects.exists())

    def test_unverified_cannot_submit_when_required(self):
        reg = make_registration(self.event, verified=False)
        self.assertEqual(services.may_submit(reg), "not_eligible")
        self.event.require_email_verification = False
        self.event.save()
        reg.refresh_from_db()
        self.assertIsNone(services.may_submit(reg))

    # Window

    def test_closed_when_disabled_before_open_after_close(self):
        t = now()
        self.event.submissions_enabled = False
        self.event.save()
        self.assertEqual(services.may_submit(self.reg, now=t), "submissions_closed")
        self.event.submissions_enabled = True
        self.event.submissions_open_at = t + timedelta(hours=1)
        self.event.save()
        self.assertEqual(services.may_submit(self.reg, now=t), "submissions_closed")
        self.event.submissions_open_at = t - timedelta(hours=2)
        self.event.submissions_close_at = t - timedelta(hours=1)
        self.event.save()
        self.assertEqual(services.may_submit(self.reg, now=t), "submissions_closed")
        with self.assertRaises(RegistrationError) as ctx:
            services.submit(self.reg, self.data(), now=t)
        self.assertCode(ctx, "submissions_closed")
        self.event.submissions_close_at = t + timedelta(hours=1)
        self.event.save()
        self.assertIsNone(services.may_submit(self.reg, now=t))

    def test_closed_when_event_locked(self):
        self.event.locked_by_admin = True
        self.event.save()
        self.assertEqual(services.may_submit(self.reg), "submissions_closed")
        self.event.locked_by_admin = False
        self.event.status = self.event.Status.DRAFT
        self.event.save()
        self.assertEqual(services.may_submit(self.reg), "submissions_closed")

    def test_closed_precedes_not_eligible(self):
        self.event.submissions_enabled = False
        self.event.save()
        reg = make_registration(self.event, status=CANCELLED)
        self.assertEqual(services.may_submit(reg), "submissions_closed")

    # Limit

    def test_limit_counts_all_but_withdrawn(self):
        self.event.submission_limit = 2
        self.event.save()
        a = services.submit(self.reg, self.data())
        b = services.submit(self.reg, self.data())
        Item.objects.filter(pk=a.pk).update(status=Item.Status.REJECTED)
        Item.objects.filter(pk=b.pk).update(status=Item.Status.ACCEPTED)
        self.assertEqual(services.may_submit(self.reg), "submission_limit")
        Item.objects.filter(pk=b.pk).update(status=Item.Status.WITHDRAWN)
        self.assertIsNone(services.may_submit(self.reg))
        # Other people's contributions do not count.
        other = make_registration(self.event)
        services.submit(other, self.data())
        services.submit(other, self.data())
        self.assertIsNone(services.may_submit(self.reg))

    def test_limit_holds_under_lock(self):
        self.event.submission_limit = 1
        self.event.save()
        with CaptureQueriesContext(connection) as queries:
            services.submit(self.reg, self.data())
        self.assertLockOrder(queries, ["events_event", "registrations_registration"])
        with self.assertRaises(RegistrationError) as ctx:
            services.submit(self.reg, self.data())
        self.assertCode(ctx, "submission_limit")
        self.assertEqual(self.reg.contributions.count(), 1)

    # Input

    def test_duration_must_be_in_event_durations(self):
        self.assertField("duration_minutes", "invalid", duration_minutes=30)
        self.assertField("duration_minutes", "required", duration_minutes=None)
        self.assertField("duration_minutes", "invalid", duration_minutes="20")
        self.assertField("duration_minutes", "invalid", duration_minutes=True)

    def test_foreign_track_rejected(self):
        foreign = Track.objects.create(event=make_event(), name_de="X")
        self.assertField("track", "invalid", track=foreign.id)
        self.assertField("track", "invalid", track=999999)
        self.assertField("track", "invalid", track="abc")
        item = services.submit(self.reg, self.data(track=None))
        self.assertIsNone(item.track)

    def test_consent_required(self):
        self.assertField("consent", "consent_required", consent=False)
        self.assertField("consent", "consent_required", consent="yes")
        data = self.data()
        del data["consent"]
        with self.assertRaises(RegistrationError) as ctx:
            services.submit(self.reg, data)
        self.assertEqual(ctx.exception.fields, {"consent": ["consent_required"]})

    def test_too_many_contributors(self):
        many = [{"name": f"P{i}", "affiliation": ""} for i in range(11)]
        self.assertField("contributors", "too_many", contributors=many)
        item = services.submit(self.reg, self.data(contributors=many[:10]))
        self.assertEqual(item.contributors.count(), 11)
        self.assertField("contributors", "invalid", contributors="x")
        self.assertField(
            "contributors", "required", contributors=[{"name": " ", "affiliation": ""}]
        )
        self.assertField(
            "contributors",
            "max_length",
            contributors=[{"name": "x" * 201, "affiliation": ""}],
        )
        self.assertField(
            "contributors",
            "max_length",
            contributors=[{"name": "x", "affiliation": "y" * 201}],
        )
        self.assertField("affiliation", "max_length", affiliation="y" * 201)

    def test_title_and_abstract_limits(self):
        self.assertField("title", "required", title="   ")
        self.assertField("title", "required", title=None)
        self.assertField("title", "max_length", title="x" * 201)
        self.assertField("abstract", "max_length", abstract="x" * 3001)
        item = services.submit(
            self.reg, self.data(title="x" * 200, abstract="y" * 3000)
        )
        self.assertEqual(len(item.title_de), 200)
        item = services.submit(self.reg, self.data(abstract=""))
        self.assertEqual(item.abstract_de, "")

    def test_multiple_field_errors_collected(self):
        with self.assertRaises(RegistrationError) as ctx:
            services.submit(
                self.reg, self.data(title="", duration_minutes=1, consent=False)
            )
        self.assertEqual(
            ctx.exception.fields,
            {
                "title": ["required"],
                "duration_minutes": ["invalid"],
                "consent": ["consent_required"],
            },
        )

    # Update and withdraw

    def test_update_only_own_submitted(self):
        item = services.submit(self.reg, self.data())
        other = make_registration(self.event)
        with self.assertRaises(RegistrationError) as ctx:
            services.update_submission(other, item.id, self.data())
        self.assertCode(ctx, "not_found")
        with self.assertRaises(RegistrationError) as ctx:
            services.update_submission(self.reg, 999999, self.data())
        self.assertCode(ctx, "not_found")

        updated = services.update_submission(
            self.reg,
            item.id,
            self.data(
                title="Neu",
                abstract="Anders",
                duration_minutes=45,
                track=None,
                affiliation="HOI",
                contributors=[{"name": "Alan Turing", "affiliation": ""}],
            ),
        )
        updated.refresh_from_db()
        self.assertEqual(updated.title_de, "Neu")
        self.assertEqual(updated.abstract_de, "Anders")
        self.assertEqual(updated.duration_minutes, 45)
        self.assertIsNone(updated.track)
        names = [(c.name, c.affiliation) for c in updated.contributors.all()]
        self.assertEqual(names, [("Ada Lovelace", "HOI"), ("Alan Turing", "")])
        self.assertEqual(updated.contributors.first().registration, self.reg)

        with self.assertRaises(RegistrationError) as ctx:
            services.update_submission(self.reg, item.id, self.data(title=""))
        self.assertCode(ctx, "invalid")

        Item.objects.filter(pk=item.pk).update(status=Item.Status.ACCEPTED)
        with self.assertRaises(RegistrationError) as ctx:
            services.update_submission(self.reg, item.id, self.data())
        self.assertCode(ctx, "not_editable")

    def test_update_ignores_limit_but_needs_open_window(self):
        self.event.submission_limit = 1
        self.event.save()
        item = services.submit(self.reg, self.data())
        services.update_submission(self.reg, item.id, self.data(title="Neu"))
        self.event.submissions_close_at = now() - timedelta(minutes=1)
        self.event.save()
        with self.assertRaises(RegistrationError) as ctx:
            services.update_submission(self.reg, item.id, self.data())
        self.assertCode(ctx, "submissions_closed")

    def test_withdraw_sets_withdrawn_and_frees_limit(self):
        self.event.submission_limit = 1
        self.event.save()
        item = services.submit(self.reg, self.data())
        self.assertEqual(services.may_submit(self.reg), "submission_limit")
        # Withdrawing still works after the window closed.
        self.event.submissions_close_at = now() - timedelta(minutes=1)
        self.event.save()
        withdrawn = services.withdraw(self.reg, item.id)
        self.assertEqual(withdrawn.status, Item.Status.WITHDRAWN)
        item.refresh_from_db()
        self.assertEqual(item.status, Item.Status.WITHDRAWN)
        self.event.submissions_close_at = None
        self.event.save()
        self.assertIsNone(services.may_submit(self.reg))
        with self.assertRaises(RegistrationError) as ctx:
            services.withdraw(self.reg, item.id)
        self.assertCode(ctx, "not_editable")
        other = make_registration(self.event)
        with self.assertRaises(RegistrationError) as ctx:
            services.withdraw(other, item.id)
        self.assertCode(ctx, "not_found")

    def test_withdraw_needs_active_registration(self):
        item = services.submit(self.reg, self.data())
        Registration.objects.filter(pk=self.reg.pk).update(status=CANCELLED)
        self.reg.refresh_from_db()
        with self.assertRaises(RegistrationError) as ctx:
            services.withdraw(self.reg, item.id)
        self.assertCode(ctx, "not_eligible")

    def test_update_and_withdraw_lock_event_registration_item(self):
        item = services.submit(self.reg, self.data())
        order = ["events_event", "registrations_registration", "program_item"]
        with CaptureQueriesContext(connection) as queries:
            services.update_submission(self.reg, item.id, self.data(title="Neu"))
        self.assertLockOrder(queries, order)
        with CaptureQueriesContext(connection) as queries:
            services.withdraw(self.reg, item.id)
        self.assertLockOrder(queries, order)

    def test_decide_and_notify_lock_event_first(self):
        item = services.submit(self.reg, self.data())
        with CaptureQueriesContext(connection) as queries:
            services.decide(item, "accepted", actor=None)
        self.assertLockOrder(queries, ["events_event", "program_item"])
        with CaptureQueriesContext(connection) as queries:
            services.notify_decisions(self.event, note_by_lang={}, actor=None)
        self.assertLockOrder(queries, ["events_event", "program_item"])

    def test_notify_note_falls_back_to_other_language(self):
        reg = make_registration(self.event, language="en")
        item = services.submit(reg, self.data(title="My talk"))
        services.decide(item, "accepted", actor=None)
        services.notify_decisions(
            self.event, note_by_lang={"de": "Danke", "en": ""}, actor=None
        )
        entry = TimelineEntry.objects.get(
            registration=reg, kind=TimelineEntry.Kind.CONTRIBUTION_ACCEPTED
        )
        self.assertEqual(entry.data["note"], "Danke")
