# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils.timezone import now

from accounts.testing import make_user
from events.models import Event, Question, QuestionTemplate, Quota, TeamMember
from events.testing import make_event, make_quota
from venues.models import Venue


def codes(exc, field):
    return [e.code for e in exc.error_dict[field]]


class QuotaValidationTests(TestCase):
    def setUp(self):
        self.ev = make_event()

    def test_auto_until_requires_limit_within_seats(self):
        q = Quota(
            event=self.ev, name="A", seats=10, acceptance="auto_until", auto_limit=None
        )
        with self.assertRaises(ValidationError) as cm:
            q.full_clean()
        self.assertEqual(codes(cm.exception, "auto_limit"), ["auto_limit_required"])
        for bad in (11, 0):
            q.auto_limit = bad
            with self.assertRaises(ValidationError) as cm:
                q.full_clean()
            self.assertEqual(codes(cm.exception, "auto_limit"), ["auto_limit_range"])
        q.auto_limit = 10
        q.full_clean()

    def test_auto_limit_zero_only_with_zero_seats(self):
        # A released AUTO_UNTIL quota ends at seats=0, auto_limit=0.
        q = Quota(event=self.ev, name="A", seats=0, acceptance="auto_until", auto_limit=0)
        q.full_clean()
        q.seats = 5
        with self.assertRaises(ValidationError) as cm:
            q.full_clean()
        self.assertEqual(codes(cm.exception, "auto_limit"), ["auto_limit_range"])
        q.seats, q.auto_limit = 0, 1
        with self.assertRaises(ValidationError) as cm:
            q.full_clean()
        self.assertEqual(codes(cm.exception, "auto_limit"), ["auto_limit_range"])

    def test_release_target_must_be_same_event(self):
        other = make_event()
        target = Quota.objects.create(event=other, name="X", seats=1)
        q = Quota(event=self.ev, name="Early", seats=5, release_to=target, release_at=now())
        with self.assertRaises(ValidationError) as cm:
            q.full_clean()
        self.assertEqual(codes(cm.exception, "release_to"), ["release_target_invalid"])

    def test_release_target_not_self(self):
        q = make_quota(self.ev, name="S")
        q.release_to = q
        q.release_at = now()
        with self.assertRaises(ValidationError) as cm:
            q.full_clean()
        self.assertEqual(codes(cm.exception, "release_to"), ["release_target_invalid"])

    def test_release_at_required_with_target(self):
        target = make_quota(self.ev, name="T")
        q = Quota(event=self.ev, name="E", seats=5, release_to=target)
        with self.assertRaises(ValidationError) as cm:
            q.full_clean()
        self.assertEqual(codes(cm.exception, "release_at"), ["release_at_required"])
        q.release_at = now()
        q.full_clean()


class QuotaConstraintTests(TestCase):
    def test_auto_limit_check_constraint(self):
        ev = make_event()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Quota.objects.create(event=ev, name="X", seats=10, auto_limit=11)
        Quota.objects.create(event=ev, name="Y", seats=10, auto_limit=10)
        Quota.objects.create(event=ev, name="Z", seats=10, auto_limit=None)


class EventTests(TestCase):
    def setUp(self):
        self.ev = make_event()

    def test_is_open_for_registration(self):
        ev = self.ev
        before = ev.starts_at - timedelta(days=1)
        self.assertTrue(ev.is_open_for_registration(before))
        ev.locked_by_admin = True
        self.assertFalse(ev.is_open_for_registration(before))
        ev.locked_by_admin = False
        ev.status = "paused"
        self.assertFalse(ev.is_open_for_registration(before))
        ev.status = "published"
        self.assertFalse(ev.is_open_for_registration(ev.starts_at))

    def test_registration_window(self):
        ev = self.ev
        ev.registration_opens_at = now() + timedelta(days=1)
        ev.registration_closes_at = now() + timedelta(days=3)
        self.assertFalse(ev.is_open_for_registration(now()))
        self.assertTrue(ev.is_open_for_registration(now() + timedelta(days=2)))
        self.assertFalse(ev.is_open_for_registration(now() + timedelta(days=4)))

    def test_contact_falls_back_to_organizer(self):
        self.assertEqual(
            self.ev.effective_contact_email(), self.ev.organizer.contact_email
        )
        self.ev.contact_email = "own@x.de"
        self.assertEqual(self.ev.effective_contact_email(), "own@x.de")

    def test_location_line(self):
        self.ev.location_text = "Hörsaal 1"
        self.assertEqual(self.ev.location_line(), "Hörsaal 1")
        venue = Venue.objects.create(
            organizer=self.ev.organizer,
            name="Werkstatt",
            street="Weg 1",
            postal_code="49074",
            city="Osnabrück",
        )
        self.ev.venue = venue
        self.assertEqual(self.ev.location_line(), venue.one_line() + "\nHörsaal 1")

    def test_time_change_bumps_ics_sequence(self):
        ev = self.ev
        ev.title = "Neu"
        ev.save()
        self.assertEqual(ev.ics_sequence, 0)
        ev.starts_at += timedelta(hours=1)
        ev.save()
        self.assertEqual(ev.ics_sequence, 1)
        ev.location_text = "Raum 2"
        ev.save()
        self.assertEqual(ev.ics_sequence, 2)

    def test_ics_sequence_reloaded_from_db(self):
        ev = self.ev
        Event.objects.filter(pk=ev.pk).update(ics_sequence=5)
        ev.starts_at += timedelta(hours=1)
        ev.save(update_fields=["starts_at"])
        self.assertEqual(ev.ics_sequence, 6)
        ev.refresh_from_db()
        self.assertEqual(ev.ics_sequence, 6)
        stale = Event.objects.get(pk=ev.pk)
        Event.objects.filter(pk=ev.pk).update(ics_sequence=9)
        stale.location_text = "Raum 3"
        stale.save()
        self.assertEqual(stale.ics_sequence, 10)
        self.assertEqual(Event.objects.get(pk=ev.pk).ics_sequence, 10)

    def test_ends_before_start(self):
        ev = self.ev
        for ends in (ev.starts_at, ev.starts_at - timedelta(minutes=1)):
            ev.ends_at = ends
            with self.assertRaises(ValidationError) as cm:
                ev.full_clean()
            self.assertEqual(codes(cm.exception, "ends_at"), ["ends_before_start"])
        ev.ends_at = ev.starts_at + timedelta(minutes=1)
        ev.full_clean()

    def test_description_is_sanitised(self):
        ev = self.ev
        ev.description = '<p>ok</p><script>alert(1)</script>'
        ev.save()
        ev.refresh_from_db()
        self.assertEqual(ev.description, "<p>ok</p>")
        self.assertNotIn("script", ev.description_de or "")
        self.assertNotIn("script", ev.description_en or "")
        Event.objects.filter(pk=ev.pk).update(description_en="")
        ev.description_en = "<p>x</p><iframe></iframe>"
        ev.save()
        self.assertEqual(Event.objects.get(pk=ev.pk).description_en, "<p>x</p>")

    def test_uuid_and_defaults(self):
        self.assertEqual(self.ev.status, "published")
        fresh = Event(organizer=self.ev.organizer, slug="x", title="t")
        self.assertEqual(fresh.status, "draft")
        self.assertTrue(fresh.require_email_verification)
        self.assertEqual(fresh.verification_hours, 24)
        self.assertNotEqual(fresh.uuid, self.ev.uuid)


class QuestionFieldsTests(TestCase):
    """Rules shared by Question and QuestionTemplate."""

    def setUp(self):
        self.ev = make_event()

    def build(self, model, **kwargs):
        extra = {"event": self.ev} if model is Question else {}
        return model(label_de="Essen", kind="choice", **extra, **kwargs)

    def check_options_en(self, model):
        for bad in (["x"], ["x", ""]):
            q = self.build(model, options=["a", "b"], options_en=bad)
            with self.assertRaises(ValidationError) as cm:
                q.full_clean()
            self.assertEqual(codes(cm.exception, "options_en"), ["options_en_mismatch"])
        for good in ([], ["x", "y"]):
            self.build(model, options=["a", "b"], options_en=good).full_clean()

    def check_options_en_duplicates(self, model):
        q = self.build(model, options=["a", "b"], options_en=["x", "x"])
        with self.assertRaises(ValidationError) as cm:
            q.full_clean()
        self.assertEqual(codes(cm.exception, "options_en"), ["options_en_duplicate"])

    def check_duplicates(self, model):
        q = self.build(model, options=["a", "a"])
        with self.assertRaises(ValidationError) as cm:
            q.full_clean()
        self.assertEqual(codes(cm.exception, "options"), ["options_duplicate"])

    def check_labels(self, model):
        q = self.build(
            model, options=["vegetarisch", "vegan"], options_en=["vegetarian", "vegan"]
        )
        self.assertEqual(q.option_label("vegetarisch", "en"), "vegetarian")
        self.assertEqual(q.option_label("vegetarisch", "de"), "vegetarisch")
        self.assertEqual(q.option_label("koscher", "en"), "koscher")
        self.assertEqual(q.option_labels("en"), ["vegetarian", "vegan"])
        q.options_en = []
        self.assertEqual(q.option_label("vegetarisch", "en"), "vegetarisch")

    def test_options_en_must_match_length(self):
        self.check_options_en(Question)

    def test_duplicate_options_rejected(self):
        self.check_duplicates(Question)
        self.check_options_en_duplicates(Question)

    def test_option_label(self):
        self.check_labels(Question)

    def test_template_same_rules(self):
        self.check_options_en(QuestionTemplate)
        self.check_duplicates(QuestionTemplate)
        self.check_options_en_duplicates(QuestionTemplate)
        self.check_labels(QuestionTemplate)

    def test_kind_without_options_clears_them(self):
        q = self.build(Question, options=["a", "b"], options_en=["x", "y"])
        q.kind = "text"
        q.full_clean()
        self.assertEqual((q.options, q.options_en), ([], []))

    def test_kind_alias_and_template_fields(self):
        self.assertIs(Question.Kind, QuestionTemplate.Kind)
        t = QuestionTemplate(
            label_de="A", label_en="B", hint_de="h", hint_en="i", kind="choice",
            options=["a", "b"], options_en=["x", "y"], required=True,
        )
        self.assertEqual(
            t.question_fields(),
            {
                "label_de": "A", "label_en": "B", "hint_de": "h", "hint_en": "i",
                "kind": "choice", "options": ["a", "b"], "options_en": ["x", "y"],
                "required": True, "in_form": True, "allow_other": False,
            },
        )


class QuestionAndTeamTests(TestCase):
    def setUp(self):
        self.ev = make_event()

    def test_choice_needs_two_options(self):
        q = Question(event=self.ev, label="Essen", kind="choice", options=["a"])
        with self.assertRaises(ValidationError) as cm:
            q.full_clean()
        self.assertEqual(codes(cm.exception, "options"), ["options_required"])
        q.options = ["a", "b"]
        q.full_clean()

    def test_text_needs_no_options(self):
        Question(event=self.ev, label="Hinweis", kind="text").full_clean()

    def test_team_member_unique(self):
        user = make_user()
        TeamMember.objects.create(event=self.ev, user=user)
        with self.assertRaises(IntegrityError), transaction.atomic():
            TeamMember.objects.create(event=self.ev, user=user)
        self.assertEqual(self.ev.team.count(), 1)
        self.assertEqual(self.ev.quotas.count(), 1)
        self.assertEqual(self.ev.organizer.events.count(), 1)
