# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from datetime import timedelta
from unittest import mock

from django.db import IntegrityError
from django.test import TestCase
from django.utils.timezone import now

from events import codes
from events.codes import CodeError
from events.models import InviteCode
from events.testing import make_event, make_quota


class InviteCodeTests(TestCase):
    def setUp(self):
        self.quota = make_quota(make_event())

    def test_lookup_normalizes_input(self):
        InviteCode.objects.create(
            quota=self.quota, code="ABCDEFGH23", kind="shared", max_uses=5
        )
        found = codes.lookup("abcd-efgh 23", now())
        self.assertEqual(found.code, "ABCDEFGH23")

    def test_unknown_code(self):
        with self.assertRaises(CodeError) as cm:
            codes.lookup("NOPE", now())
        self.assertEqual(cm.exception.reason, "unknown")
        self.assertEqual(str(cm.exception), "unknown")

    def test_expired_code(self):
        (inv,) = codes.generate(
            self.quota, kind="shared", max_uses=3, expires_at=now() - timedelta(hours=1)
        )
        with self.assertRaises(CodeError) as cm:
            codes.lookup(inv.code, now())
        self.assertEqual(cm.exception.reason, "expired")

    def test_expiry_boundary_is_expired(self):
        t = now()
        (inv,) = codes.generate(self.quota, kind="shared", expires_at=t)
        with self.assertRaises(CodeError):
            codes.lookup(inv.code, t)

    def test_used_up_code(self):
        (inv,) = codes.generate(self.quota, kind="shared", max_uses=1)
        inv.uses = 1
        inv.save()
        with self.assertRaises(CodeError) as cm:
            codes.lookup(inv.code, now())
        self.assertEqual(cm.exception.reason, "used_up")

    def test_generate_personal_forces_single_use(self):
        (inv,) = codes.generate(self.quota, kind="personal", max_uses=5)
        inv.refresh_from_db()
        self.assertEqual(inv.max_uses, 1)

    def test_generate_count_and_email(self):
        made = codes.generate(
            self.quota, kind="personal", count=3, email="a@example.org"
        )
        self.assertEqual(len(made), 3)
        self.assertEqual(len({i.code for i in made}), 3)
        self.assertEqual(InviteCode.objects.filter(email="a@example.org").count(), 3)

    def test_codes_avoid_ambiguous_chars(self):
        made = codes.generate(self.quota, kind="shared", count=200, max_uses=2)
        for inv in made:
            self.assertEqual(len(inv.code), 10)
            self.assertFalse(set(inv.code) & set("0O1I"), inv.code)

    def test_consume_increments_uses(self):
        (inv,) = codes.generate(self.quota, kind="shared", max_uses=2)
        codes.consume(inv)
        self.assertEqual(inv.uses, 1)
        inv.refresh_from_db()
        self.assertEqual(inv.uses, 1)

    def test_generate_validates_count_and_kind(self):
        for kwargs in (
            {"kind": "bogus"},
            {"kind": "shared", "count": 0},
            {"kind": "shared", "count": 501},
            {"kind": "shared", "count": -1},
        ):
            with self.subTest(**kwargs), self.assertRaises(ValueError):
                codes.generate(self.quota, **kwargs)
        self.assertEqual(InviteCode.objects.count(), 0)
        self.assertEqual(len(codes.generate(self.quota, kind="shared", count=500)), 500)

    def test_create_one_retries_collisions_then_gives_up(self):
        InviteCode.objects.create(quota=self.quota, code="AAAAAAAAAA", kind="shared")
        with mock.patch("events.codes._random_code", return_value="AAAAAAAAAA") as rnd:
            with self.assertRaises(RuntimeError):
                codes.generate(self.quota, kind="shared")
        self.assertEqual(rnd.call_count, 10)
        seq = iter(["AAAAAAAAAA", "AAAAAAAAAA", "BBBBBBBBBB"])
        with mock.patch("events.codes._random_code", side_effect=lambda: next(seq)):
            (inv,) = codes.generate(self.quota, kind="shared")
        self.assertEqual(inv.code, "BBBBBBBBBB")

    def test_create_one_reraises_other_integrity_errors(self):
        with mock.patch("events.codes._random_code", wraps=codes._random_code) as rnd:
            with self.assertRaises(IntegrityError):
                codes.generate(self.quota, kind="shared", max_uses=-1)
        self.assertEqual(rnd.call_count, 1)
