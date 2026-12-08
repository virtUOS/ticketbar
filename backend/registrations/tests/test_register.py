# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from datetime import timedelta
from unittest import mock

from django.db import IntegrityError, transaction
from django.test import TestCase, TransactionTestCase
from django.utils.timezone import now

from common.testing import run_in_threads
from events.codes import generate
from events.models import Event, Question, Quota
from events.testing import make_event, make_quota
from mailing import notify
from participants.models import UniProof
from registrations import services
from registrations.engine.status import CANCELLED, CONFIRMED, PENDING, WAITLISTED
from registrations.models import Registration, compose_name, split_name
from registrations.services import RegistrationError, quota_states, register


def reg(ev, email="a@x.de", **kw):
    kw.setdefault("answers", {})
    kw.setdefault("language", "de")
    kw.setdefault("first_name", "A")
    kw.setdefault("last_name", "Test")
    return register(ev, email=email, **kw)


class NameTests(TestCase):
    def test_compose_name(self):
        self.assertEqual(compose_name(" Dr. ", "Kim", "Muster"), "Dr. Kim Muster")
        self.assertEqual(compose_name("", "Kim", "Muster"), "Kim Muster")

    def test_split_name(self):
        self.assertEqual(split_name("Kim  Lou Muster"), ("Kim Lou", "Muster"))
        self.assertEqual(split_name("Muster"), ("", "Muster"))

    def test_register_stores_parts_and_composed_name(self):
        r = reg(self.ev, title=" Prof. Dr. ", first_name=" Kim ", last_name="Muster")
        r.refresh_from_db()
        self.assertEqual(
            (r.title, r.first_name, r.last_name, r.name),
            ("Prof. Dr.", "Kim", "Muster", "Prof. Dr. Kim Muster"),
        )

    def test_parts_collapse_inner_whitespace(self):
        r = reg(self.ev, title="Prof.  Dr.", first_name="Anna   Lena", last_name=" Muster ")
        self.assertEqual(
            (r.title, r.first_name, r.last_name, r.name),
            ("Prof. Dr.", "Anna Lena", "Muster", "Prof. Dr. Anna Lena Muster"),
        )

    def test_maximum_lengths_fit_name_column(self):
        r = reg(self.ev, title="t" * 50, first_name="f" * 70, last_name="l" * 70)
        r.refresh_from_db()
        self.assertEqual(len(r.name), 192)
        self.assertLessEqual(len(r.name), Registration._meta.get_field("name").max_length)

    def setUp(self):
        self.ev = make_event()


class RegisterTests(TestCase):
    def setUp(self):
        self.ev = make_event()
        self.quota = self.ev.quotas.get()

    def assertCode(self, code):
        return self.assertRaisesMessage(RegistrationError, code)

    def test_auto_quota_confirms(self):
        r = reg(self.ev)
        self.assertEqual(r.status, CONFIRMED)
        self.assertEqual(r.quota, self.quota)
        entry = r.timeline.get()
        self.assertEqual(entry.kind, "registered")
        self.assertEqual(entry.data, {"status": CONFIRMED})
        self.assertIsNone(entry.actor)

    def test_stores_normalised_fields_and_token(self):
        r = reg(self.ev, email="  Anna@X.DE ", first_name=" Anna ", last_name="Muster", language="en")
        r.refresh_from_db()
        self.assertEqual(r.email, "anna@x.de")
        self.assertEqual(r.language, "en")
        self.assertGreaterEqual(len(r.token), 40)
        self.assertEqual(r.size, 1)
        self.assertIsNotNone(r.created_at)
        self.assertIsNotNone(r.status_changed_at)

    def test_error_str_is_code(self):
        self.assertEqual(str(RegistrationError("closed")), "closed")
        self.assertEqual(RegistrationError("closed").code, "closed")

    def test_email_verified_only_without_verification(self):
        r = reg(self.ev)
        self.assertIsNone(r.email_verified_at)
        ev2 = make_event(require_email_verification=False)
        t = now()
        r2 = reg(ev2, now=t)
        self.assertEqual(r2.email_verified_at, t)

    def test_email_duplicate_case_insensitive(self):
        reg(self.ev, email="Anna@X.de")
        with self.assertCode("already_registered"):
            reg(self.ev, email=" anna@x.de ")

    def test_waitlisted_counts_as_duplicate(self):
        self.quota.seats = 0
        self.quota.save()
        self.assertEqual(reg(self.ev).status, WAITLISTED)
        with self.assertCode("already_registered"):
            reg(self.ev)

    def test_same_email_other_event_allowed(self):
        reg(self.ev)
        reg(make_event())

    def test_new_registration_allowed_after_cancel(self):
        r = reg(self.ev)
        Registration.objects.filter(pk=r.pk).update(status=CANCELLED)
        reg(self.ev)

    def test_db_constraint_backstop(self):
        r = reg(self.ev)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Registration.objects.create(
                event=self.ev,
                quota=self.quota,
                token="other",
                name="X",
                email=r.email.upper(),
                answers={},
                language="de",
                status=WAITLISTED,
            )

    def test_integrity_error_becomes_already_registered(self):
        reg(self.ev)
        # Blind the pre-check so only the DB constraint can catch the duplicate.
        with mock.patch.object(services, "ACTIVE", frozenset()), self.assertCode(
            "already_registered"
        ):
            reg(self.ev)
        self.assertEqual(Registration.objects.count(), 1)

    def test_companions_count_seats(self):
        self.ev.max_companions = 2
        self.ev.save()
        self.quota.seats = 3
        self.quota.save()
        r1 = reg(self.ev, companions=2, companion_names="B\nC")
        self.assertEqual(r1.size, 3)
        self.assertEqual(r1.status, CONFIRMED)
        r2 = reg(self.ev, email="b@x.de")
        self.assertEqual(r2.status, WAITLISTED)

    def test_too_many_companions(self):
        self.ev.max_companions = 1
        self.ev.save()
        with self.assertCode("too_many_companions"):
            reg(self.ev, companions=2)
        with self.assertCode("too_many_companions"):
            reg(self.ev, companions=-1)

    def test_paused_event_is_closed(self):
        self.ev.status = Event.Status.PAUSED
        self.ev.save()
        with self.assertCode("closed"):
            reg(self.ev)

    def test_closed_uses_db_state_not_stale_instance(self):
        Event.objects.filter(pk=self.ev.pk).update(status=Event.Status.PAUSED)
        with self.assertCode("closed"):
            reg(self.ev)  # self.ev still says published

    def test_registration_window_closed(self):
        self.ev.registration_closes_at = now() - timedelta(minutes=1)
        self.ev.save()
        with self.assertCode("closed"):
            reg(self.ev)

    def test_no_open_quota(self):
        self.quota.opens_at = now() + timedelta(days=1)
        self.quota.save()
        with self.assertCode("no_open_quota"):
            reg(self.ev)

    def test_full_closed(self):
        self.quota.seats = 0
        self.quota.when_full = Quota.WhenFull.CLOSED
        self.quota.save()
        with self.assertCode("full_closed"):
            reg(self.ev)
        self.assertFalse(Registration.objects.exists())

    def test_review_quota_pending(self):
        self.quota.acceptance = Quota.Acceptance.REVIEW
        self.quota.save()
        self.assertEqual(reg(self.ev).status, PENDING)

    def test_auto_until_limit(self):
        self.quota.acceptance = Quota.Acceptance.AUTO_UNTIL
        self.quota.auto_limit = 1
        self.quota.save()
        self.assertEqual(reg(self.ev).status, CONFIRMED)
        self.assertEqual(reg(self.ev, email="b@x.de").status, PENDING)

    def test_falls_over_to_next_public_quota(self):
        self.quota.seats = 1
        self.quota.save()
        second = make_quota(self.ev, name="Zweite", seats=5)
        reg(self.ev)
        r = reg(self.ev, email="b@x.de")
        self.assertEqual(r.quota, second)
        self.assertEqual(r.status, CONFIRMED)

    def test_cancelled_registrations_free_seats(self):
        self.quota.seats = 1
        self.quota.save()
        r = reg(self.ev)
        Registration.objects.filter(pk=r.pk).update(status=CANCELLED)
        self.assertEqual(reg(self.ev, email="b@x.de").status, CONFIRMED)

    def test_invalid_language(self):
        with self.assertRaises(ValueError):
            reg(self.ev, language="fr")

    # --- quota_states -------------------------------------------------

    def test_quota_states_aggregates(self):
        self.ev.max_companions = 3
        self.ev.save()
        self.quota.acceptance = Quota.Acceptance.REVIEW
        self.quota.save()
        other = make_quota(self.ev, name="Code", access="code", seats=4)
        reg(self.ev, companions=2)  # pending, size 3
        r = reg(self.ev, email="b@x.de")  # pending, size 1
        Registration.objects.filter(pk=r.pk).update(status=CONFIRMED)
        r3 = reg(self.ev, email="c@x.de", companions=1)
        Registration.objects.filter(pk=r3.pk).update(status=WAITLISTED)
        r4 = reg(self.ev, email="d@x.de")
        Registration.objects.filter(pk=r4.pk).update(status=CANCELLED)
        with self.assertNumQueries(1):
            states = quota_states(self.ev, lock=False)
        self.assertEqual([s.id for s in states], [self.quota.id, other.id])
        self.assertEqual((states[0].held, states[0].confirmed), (4, 1))
        self.assertEqual((states[1].held, states[1].confirmed), (0, 0))
        self.assertEqual(states[1].access, "code")
        self.assertEqual(states[0].acceptance, "review")

    def test_quota_states_lock_requires_transaction(self):
        with transaction.atomic():
            self.assertEqual(len(quota_states(self.ev, lock=True)), 1)

    # --- answers ------------------------------------------------------

    def _q(self, kind, required=False, options=None):
        return Question.objects.create(
            event=self.ev,
            label=kind,
            kind=kind,
            required=required,
            options=options or [],
        )

    def test_register_en_with_german_value(self):
        c = Question.objects.create(
            event=self.ev, label="Diet", kind="choice",
            options=["vegetarisch", "vegan"], options_en=["vegetarian", "vegan"],
        )
        r = reg(self.ev, language="en", answers={str(c.id): "vegetarisch"})
        r.refresh_from_db()
        self.assertEqual(r.answers, {str(c.id): "vegetarisch"})
        from manage.exports import rows

        _, body = rows(self.ev, "en")
        self.assertIn("vegetarisch", body[0])
        with self.assertCode("invalid_answers"):
            reg(self.ev, email="b@x.de", language="en", answers={str(c.id): "vegetarian"})

    def test_required_question_missing(self):
        self._q("text", required=True)
        with self.assertCode("invalid_answers"):
            reg(self.ev)

    def test_valid_answers_stored(self):
        c = self._q("choice", required=True, options=["a", "b"])
        m = self._q("multi", options=["x", "y", "z"])
        b = self._q("bool", required=True)
        t = self._q("text")
        answers = {str(c.id): "b", str(m.id): ["x", "z"], str(b.id): False, str(t.id): "Hi"}
        r = reg(self.ev, answers=answers)
        r.refresh_from_db()
        self.assertEqual(r.answers, answers)

    def test_empty_list_for_optional_multi_is_not_stored(self):
        m = self._q("multi", options=["x", "y"])
        r = reg(self.ev, answers={str(m.id): []})
        r.refresh_from_db()
        self.assertEqual(r.answers, {})

    def test_optional_questions_may_be_omitted(self):
        self._q("choice", options=["a", "b"])
        self._q("text")
        reg(self.ev)

    def test_invalid_answers(self):
        c = self._q("choice", options=["a", "b"])
        m = self._q("multi", required=True, options=["x", "y"])
        b = self._q("bool")
        t = self._q("text", required=True)
        ok = {str(m.id): ["x"], str(t.id): "ok"}
        bad = [
            {"999999": "x"},
            {str(c.id): "c"},
            {str(c.id): ["a"]},
            {str(m.id): []},
            {str(m.id): ["q"]},
            {str(m.id): "x"},
            {str(b.id): "yes"},
            {str(b.id): 1},
            {str(t.id): "   "},
            {str(t.id): "x" * 2001},
            {str(t.id): 5},
        ]
        for i, patch in enumerate(bad):
            with self.subTest(patch=patch), self.assertCode("invalid_answers"):
                reg(self.ev, email=f"u{i}@x.de", answers={**ok, **patch})
        reg(self.ev, answers=ok)

    def test_allow_other_choice(self):
        c = self._q("choice", options=["a", "b"])
        with self.assertCode("invalid_answers"):
            reg(self.ev, email="n@x.de", answers={str(c.id): "Laktosefrei"})
        Question.objects.filter(pk=c.pk).update(allow_other=True)
        r = reg(self.ev, email="o@x.de", answers={str(c.id): "Laktosefrei"})
        self.assertEqual(r.answers, {str(c.id): "Laktosefrei"})
        for i, bad in enumerate([" ", "x" * 201]):
            with self.subTest(bad=len(bad)), self.assertCode("invalid_answers"):
                reg(self.ev, email=f"p{i}@x.de", answers={str(c.id): bad})
        reg(self.ev, email="q@x.de", answers={str(c.id): "x" * 200})

    def test_other_text_is_stored_stripped(self):
        c = self._q("choice", options=["a", "b"])
        m = self._q("multi", options=["Vegan", "Halal"])
        Question.objects.filter(pk__in=[c.pk, m.pk]).update(allow_other=True)
        r = reg(
            self.ev,
            answers={str(c.id): "  Laktosefrei \n", str(m.id): ["Vegan", " Nüsse "]},
        )
        self.assertEqual(
            r.answers, {str(c.id): "Laktosefrei", str(m.id): ["Vegan", "Nüsse"]}
        )

    def test_blank_optional_text_is_omitted_and_text_trimmed(self):
        t = self._q("text")
        u = self._q("text")
        r = reg(self.ev, answers={str(t.id): "   ", str(u.id): "  hi "})
        self.assertEqual(r.answers, {str(u.id): "hi"})

    def test_allow_other_multi_at_most_one_other(self):
        m = self._q("multi", options=["Vegan", "Halal"])
        Question.objects.filter(pk=m.pk).update(allow_other=True)
        reg(self.ev, email="a@x.de", answers={str(m.id): ["Vegan", "Nüsse"]})
        with self.assertCode("invalid_answers"):
            reg(self.ev, email="b@x.de", answers={str(m.id): ["A-frei", "B-frei"]})

    def test_hidden_question_not_required_and_not_answerable(self):
        q = self._q("text", required=True)
        Question.objects.filter(pk=q.pk).update(in_form=False)
        reg(self.ev, email="a@x.de")
        with self.assertCode("invalid_answers"):
            reg(self.ev, email="b@x.de", answers={str(q.id): "x"})

    def test_answers_must_be_dict(self):
        with self.assertCode("invalid_answers"):
            reg(self.ev, answers=["x"])

    # --- codes --------------------------------------------------------

    def test_code_routes_to_code_quota_and_counts_use(self):
        vip = make_quota(self.ev, access="code", seats=2)
        [c] = generate(vip, kind="shared", max_uses=2)
        r = reg(self.ev, email="v@x.de", code=c.code)
        self.assertEqual(r.quota, vip)
        self.assertEqual(r.invite_code, c)
        c.refresh_from_db()
        self.assertEqual(c.uses, 1)

    def test_code_quota_not_used_without_code(self):
        self.quota.seats = 0
        self.quota.when_full = Quota.WhenFull.CLOSED
        self.quota.save()
        make_quota(self.ev, access="code", seats=5)
        with self.assertCode("full_closed"):
            reg(self.ev)

    def test_personal_code_requires_matching_email(self):
        vip = make_quota(self.ev, access="code", seats=2)
        [c] = generate(vip, kind="personal", email="Vip@X.de")
        with self.assertCode("code_email_mismatch"):
            reg(self.ev, email="other@x.de", code=c.code)
        c.refresh_from_db()
        self.assertEqual(c.uses, 0)
        r = reg(self.ev, email=" vip@x.DE ", code=c.code)
        self.assertEqual(r.quota, vip)

    def test_code_errors(self):
        vip = make_quota(self.ev, access="code", seats=2)
        [expired] = generate(vip, kind="shared", expires_at=now() - timedelta(hours=1))
        [used] = generate(vip, kind="shared")
        reg(self.ev, email="first@x.de", code=used.code)
        foreign = make_quota(make_event(), access="code")
        [other] = generate(foreign, kind="shared")
        cases = [
            ("NOPE", "code_unknown"),
            (expired.code, "code_expired"),
            (used.code, "code_used_up"),
            (other.code, "code_unknown"),
        ]
        for code, err in cases:
            with self.subTest(code=code), self.assertCode(err):
                reg(self.ev, code=code)

    def test_failed_registration_does_not_consume_code(self):
        vip = make_quota(self.ev, access="code", seats=0, when_full="closed")
        [c] = generate(vip, kind="shared", max_uses=3)
        with self.assertCode("full_closed"):
            reg(self.ev, code=c.code)
        c.refresh_from_db()
        self.assertEqual(c.uses, 0)

    def test_duplicate_does_not_consume_code(self):
        vip = make_quota(self.ev, access="code", seats=5)
        [c] = generate(vip, kind="shared", max_uses=3)
        reg(self.ev)
        with self.assertCode("already_registered"):
            reg(self.ev, code=c.code)
        c.refresh_from_db()
        self.assertEqual(c.uses, 0)


def make_proof(email="a@uni.de", claims=None):
    claims = {"email": email} if claims is None else claims
    return UniProof.objects.create(
        claims=claims, email=email, created_at=now(), expires_at=now() + timedelta(minutes=30)
    )


class UniProofRegisterTests(TestCase):
    def setUp(self):
        self.ev = make_event(require_email_verification=True)
        self.public = self.ev.quotas.get()
        self.uni = make_quota(self.ev, name="Uni", uni_only=True)

    def assertCode(self, code):
        return self.assertRaisesMessage(RegistrationError, code)

    def test_uni_proof_takes_uni_quota_and_verifies(self):
        r = reg(self.ev, email="other@x.de", proof=make_proof())
        self.assertEqual((r.quota, r.email), (self.uni, "a@uni.de"))
        self.assertIsNotNone(r.email_verified_at)
        entry = r.timeline.get()
        self.assertEqual(entry.data, {"status": CONFIRMED, "uni_login": True})
        self.assertEqual(notify.choose_template(entry), notify.STATUS_TEMPLATES[CONFIRMED])

    def test_without_proof_still_needs_verification(self):
        r = reg(self.ev)
        self.assertEqual(r.quota, self.public)
        self.assertIsNone(r.email_verified_at)
        self.assertEqual(r.timeline.get().data, {"status": CONFIRMED})

    def test_uni_proof_attendance_like_without_verification(self):
        Event.objects.filter(pk=self.ev.pk).update(attendance_enabled=True)
        inside = self.ev.starts_at - timedelta(days=3)
        r = reg(self.ev, proof=make_proof(), now=inside)
        self.assertEqual(r.attendance_confirmed_at, inside)
        unverified = reg(self.ev, email="b@x.de", now=inside)
        self.assertIsNone(unverified.attendance_confirmed_at)

    def test_uni_rule_mismatch_falls_back_to_public(self):
        Quota.objects.filter(pk=self.uni.pk).update(
            uni_all_accounts=False, uni_claim_key="eduPersonAffiliation",
            uni_claim_values=["employee"],
        )
        proof = make_proof(claims={"email": "a@uni.de", "eduPersonAffiliation": "student"})
        self.assertEqual(reg(self.ev, proof=proof).quota, self.public)

    def test_claim_shapes_for_quota_rule(self):
        Quota.objects.filter(pk=self.uni.pk).update(
            uni_all_accounts=False, uni_claim_key="eduPersonAffiliation",
            uni_claim_values=["employee"],
        )
        cases = [("employee", True), (["employee"], True), (None, False), ({"x": 1}, False)]
        for i, (value, match) in enumerate(cases):
            claims = {"email": f"p{i}@uni.de"}
            if value is not None:
                claims["eduPersonAffiliation"] = value
            r = reg(self.ev, proof=make_proof(f"p{i}@uni.de", claims))
            self.assertEqual(r.quota == self.uni, match, value)

    def test_code_quota_with_uni_requires_proof(self):
        vip = make_quota(
            self.ev, access="code", uni_only=True, uni_all_accounts=False,
            uni_claim_key="eduPersonAffiliation", uni_claim_values=["employee"],
        )
        [c] = generate(vip, kind="shared", max_uses=5)
        with self.assertCode("uni_login_required"):
            reg(self.ev, code=c.code)
        student = make_proof(claims={"email": "a@uni.de", "eduPersonAffiliation": "student"})
        with self.assertCode("uni_rule_mismatch"):
            reg(self.ev, code=c.code, proof=student)
        c.refresh_from_db()
        self.assertEqual(c.uses, 0)
        staff = make_proof("s@uni.de", {"email": "s@uni.de", "eduPersonAffiliation": "employee"})
        r = reg(self.ev, code=c.code, proof=staff)
        self.assertEqual(r.quota, vip)

    def test_personal_code_checked_against_proof_email(self):
        vip = make_quota(self.ev, access="code", seats=2)
        [c] = generate(vip, kind="personal", email="privat@x.de")
        with self.assertCode("code_email_mismatch"):
            reg(self.ev, email="privat@x.de", code=c.code, proof=make_proof())

    def test_already_registered_uses_proof_email(self):
        reg(self.ev, email="a@uni.de")
        with self.assertCode("already_registered"):
            reg(self.ev, email="new@x.de", proof=make_proof())

    def test_only_uni_quota_without_proof(self):
        self.public.delete()
        with self.assertCode("no_open_quota"):
            reg(self.ev)


class ConcurrentRegisterTests(TransactionTestCase):
    def test_concurrent_last_seat(self):
        ev = make_event()
        quota = ev.quotas.get()
        quota.seats = 1
        quota.save()
        results = run_in_threads(
            2,
            lambda i: register(
                ev, first_name=f"P{i}", last_name="Test", email=f"p{i}@x.de", answers={}, language="de"
            ),
        )
        self.assertEqual(sorted(r.status for r in results), [CONFIRMED, WAITLISTED])

    def test_concurrent_same_email(self):
        ev = make_event()

        def attempt(i):
            try:
                return register(ev, first_name="P", last_name="Test", email="same@x.de", answers={}, language="de")
            except RegistrationError as exc:
                return str(exc)

        results = run_in_threads(3, attempt)
        self.assertEqual(sum(isinstance(r, Registration) for r in results), 1)
        self.assertEqual(results.count("already_registered"), 2)
