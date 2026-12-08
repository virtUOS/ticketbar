# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

import json
import time
from datetime import timedelta

from django.core import mail
from django.core.cache import cache
from django.db import connection
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.utils.dateparse import parse_datetime
from django.utils.timezone import now
from rest_framework.test import APIClient

from events.codes import generate
from events.models import Event, EventDay, InviteCode, Question, Quota
from events.testing import make_event, make_organizer, make_quota
from organizers.models import OrganizerFolder
from participants.proofs import claim, store_login
from registrations.engine.status import CANCELLED, CONFIRMED, PENDING, WAITLISTED
from registrations.models import Message, Registration
from registrations.services import cancel, register, verify
from venues.models import Venue


def reg(ev, email="a@x.de", **kw):
    kw.setdefault("answers", {})
    kw.setdefault("language", "de")
    kw.setdefault("first_name", "A")
    kw.setdefault("last_name", "Test")
    return register(ev, email=email, **kw)


@override_settings(
    TICKETBAR_THROTTLE_WRITE="1000/hour", TICKETBAR_THROTTLE_READ="1000/hour"
)
class ApiTestCase(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient(enforce_csrf_checks=True)
        self.ev = make_event(slug="sommerfest")
        self.quota = self.ev.quotas.get()

    def post_registration(self, slug="sommerfest", **data):
        data.setdefault("first_name", "Anna")
        data.setdefault("last_name", "Muster")
        data.setdefault("email", "anna@x.de")
        return self.client.post(
            f"/api/public/events/{slug}/registrations/", data, format="json"
        )


class OrganizerListTests(ApiTestCase):
    def url(self, slug=None, lang=None):
        slug = slug or self.ev.organizer.slug
        return f"/api/public/organizers/{slug}/events/" + (f"?lang={lang}" if lang else "")

    def test_organizer_list_filters_and_orders(self):
        org = self.ev.organizer
        t = now()
        later = make_event(org, slug="spaet", starts_at=t + timedelta(days=30),
                           ends_at=t + timedelta(days=30, hours=1))
        make_event(org, slug="entwurf", status=Event.Status.DRAFT)
        make_event(org, slug="gesperrt", locked_by_admin=True)
        make_event(org, slug="vorbei", starts_at=t - timedelta(days=2),
                   ends_at=t - timedelta(days=1))
        paused = make_event(org, slug="pausiert", status=Event.Status.PAUSED,
                            starts_at=t + timedelta(days=1), ends_at=t + timedelta(days=1, hours=1))
        make_event(slug="fremd")
        body = self.client.get(self.url()).json()
        self.assertEqual(
            body["organizer"], {"slug": org.slug, "name": org.name, "folders": []}
        )
        self.assertEqual(
            [e["slug"] for e in body["events"]], ["pausiert", "sommerfest", "spaet"]
        )
        item = body["events"][0]
        self.assertEqual(
            set(item),
            {"slug", "title", "summary", "starts_at", "ends_at", "days", "location_line",
             "registration_open", "state", "uni_state", "opens_at"},
        )
        self.assertEqual((item["registration_open"], item["state"]), (False, "closed"))
        self.assertEqual(paused.slug, item["slug"])
        self.assertEqual(later.slug, body["events"][2]["slug"])

    def test_organizer_events_skip_unlisted(self):
        make_event(self.ev.organizer, slug="versteckt", listed=False)
        slugs = [e["slug"] for e in self.client.get(self.url()).json()["events"]]
        self.assertEqual(slugs, ["sommerfest"])

    def test_organizer_events_have_folder_path(self):
        uos = OrganizerFolder.objects.create(name="Uni", slug="uos")
        wiwi = OrganizerFolder.objects.create(name="WiWi", slug="wiwi", parent=uos)
        org = self.ev.organizer
        org.folder = wiwi
        org.save()
        body = self.client.get(self.url()).json()
        self.assertEqual(
            body["organizer"]["folders"],
            [{"slug": "uos", "name": "Uni"}, {"slug": "wiwi", "name": "WiWi"}],
        )

    def test_organizer_without_folder_has_empty_path(self):
        self.assertEqual(self.client.get(self.url()).json()["organizer"]["folders"], [])

    def test_organizer_without_events_is_200_empty(self):
        other = make_organizer(slug="leer")
        r = self.client.get(self.url(other.slug))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["events"], [])

    def test_unknown_organizer_is_404(self):
        self.assertEqual(self.client.get(self.url("gibt-es-nicht")).status_code, 404)

    def test_public_list_has_days(self):
        day = self.ev.days.get()
        EventDay.objects.create(
            event=self.ev, date=day.date + timedelta(days=1),
            start_time=day.start_time, duration_minutes=60,
        )
        (item,) = self.client.get(self.url()).json()["events"]
        self.assertEqual(len(item["days"]), 2)
        self.assertLess(item["days"][0]["starts_at"], item["days"][1]["starts_at"])

    def test_public_list_prefetches_days(self):
        def queries():
            with CaptureQueriesContext(connection) as ctx:
                self.client.get(self.url())
            return len([q for q in ctx.captured_queries if "events_eventday" in q["sql"]])

        before = queries()
        self.assertEqual(before, 1)
        for i in range(2):
            ev = make_event(self.ev.organizer, slug=f"extra-{i}")
            EventDay.objects.create(
                event=ev, date=ev.days.get().date + timedelta(days=1),
                start_time=ev.days.get().start_time, duration_minutes=60,
            )
        cache.clear()
        self.assertEqual(queries(), before)

    def test_organizer_list_uni_only_event(self):
        self.quota.delete()
        make_quota(self.ev, name="Uni", seats=3, uni_only=True)
        item = self.client.get(self.url()).json()["events"][0]
        self.assertEqual((item["state"], item["uni_state"]), ("closed", "open"))

    def test_organizer_list_uni_state_closed_without_uni_quotas(self):
        item = self.client.get(self.url()).json()["events"][0]
        self.assertEqual((item["state"], item["uni_state"]), ("open", "closed"))

    def test_organizer_list_is_capped_at_50(self):
        org = self.ev.organizer
        for i in range(52):
            make_event(org, slug=f"e{i}")
        self.assertEqual(len(self.client.get(self.url()).json()["events"]), 50)

    def test_organizer_list_state_values(self):
        org = self.ev.organizer
        t = now()

        def ev(slug, quotas=(), **kw):
            e = make_event(org, slug=slug, **kw)
            e.quotas.all().delete()
            for q in quotas:
                make_quota(e, **q)
            return e

        ev("offen", [{"seats": 2}])
        ev("warte", [{"seats": 0}])
        ev("voll", [{"seats": 0, "when_full": Quota.WhenFull.CLOSED}])
        ev("bald", [{"opens_at": t + timedelta(days=1)}])
        ev("ohne", [])
        ev("code", [{"access": Quota.Access.CODE}])
        ev("zu", [{}], registration_closes_at=t - timedelta(hours=1))
        ev("gemischt", [{"seats": 0, "when_full": Quota.WhenFull.CLOSED}, {"seats": 3}])
        self.ev.delete()
        states = {
            e["slug"]: e["state"] for e in self.client.get(self.url(org.slug)).json()["events"]
        }
        self.assertEqual(
            states,
            {"offen": "open", "warte": "waitlist", "voll": "full", "bald": "not_yet",
             "ohne": "closed", "code": "closed", "zu": "closed", "gemischt": "open"},
        )

    def test_not_yet_variants_expose_opens_at(self):
        org = self.ev.organizer
        t = now()
        window = t + timedelta(days=2)
        quota_open = t + timedelta(days=3)
        make_event(org, slug="fenster", registration_opens_at=window)
        q = make_event(org, slug="quote")
        q.quotas.all().delete()
        make_quota(q, opens_at=quota_open)
        make_quota(q, opens_at=quota_open + timedelta(days=1))
        items = {
            e["slug"]: e for e in self.client.get(self.url()).json()["events"]
        }
        self.assertEqual(items["fenster"]["state"], "not_yet")
        self.assertEqual(items["quote"]["state"], "not_yet")
        self.assertIsNone(items["sommerfest"]["opens_at"])
        for slug, expected in (("fenster", window), ("quote", quota_open)):
            self.assertEqual(
                parse_datetime(items[slug]["opens_at"]), expected, slug
            )
            detail = self.client.get(f"/api/public/events/{slug}/").json()
            self.assertEqual((detail["state"], detail["opens_at"]),
                             ("not_yet", items[slug]["opens_at"]))
        paused = make_event(
            org, slug="p", status=Event.Status.PAUSED, registration_opens_at=window
        )
        detail = self.client.get(f"/api/public/events/{paused.slug}/").json()
        self.assertEqual((detail["state"], detail["opens_at"]), ("closed", None))

    def test_unknown_organizer_404(self):
        resp = self.client.get(self.url("gibt-es-nicht"))
        self.assertEqual((resp.status_code, resp.json()), (404, {"code": "not_found"}))

    def test_lang_fallback_when_english_empty(self):
        Event.objects.filter(pk=self.ev.pk).update(
            title_de="Sommerfest", title_en="", summary_de="Kurz", summary_en="Short"
        )
        item = self.client.get(self.url(lang="en")).json()["events"][0]
        self.assertEqual((item["title"], item["summary"]), ("Sommerfest", "Short"))
        detail = self.client.get("/api/public/events/sommerfest/?lang=en").json()
        self.assertEqual(detail["title"], "Sommerfest")
        Event.objects.filter(pk=self.ev.pk).update(title_en="Summer party")
        item = self.client.get(self.url(lang="en")).json()["events"][0]
        self.assertEqual(item["title"], "Summer party")


class PublicEventTests(ApiTestCase):
    def test_public_detail_has_days(self):
        day = self.ev.days.get()
        EventDay.objects.create(
            event=self.ev, date=day.date + timedelta(days=1),
            start_time=day.start_time, duration_minutes=60,
        )
        days = self.client.get("/api/public/events/sommerfest/").json()["days"]
        self.assertEqual(len(days), 2)
        self.assertLess(days[0]["starts_at"], days[1]["starts_at"])
        self.assertEqual(
            parse_datetime(days[1]["ends_at"]) - parse_datetime(days[1]["starts_at"]),
            timedelta(hours=1),
        )

    def test_event_detail_has_description_and_organizer(self):
        Event.objects.filter(pk=self.ev.pk).update(
            description_de="<p>Hallo</p>", contact_email="x@example.org"
        )
        Question.objects.create(
            event=self.ev, label="Menü", kind="select", options=["a", "b"]
        )
        body = self.client.get("/api/public/events/sommerfest/").json()
        org = self.ev.organizer
        self.assertEqual(body["organizer"], {"slug": org.slug, "name": org.name})
        self.assertEqual(body["description"], "<p>Hallo</p>")
        self.assertEqual(body["contact_email"], "x@example.org")
        self.assertEqual(body["state"], "open")
        self.assertIn("require_email_verification", body)
        self.assertIn("max_companions", body)
        self.assertEqual(body["questions"][0]["options"], ["a", "b"])

    def test_public_event_hides_seat_numbers_and_code_quotas(self):
        make_quota(self.ev, name="Geheim", access=Quota.Access.CODE, seats=5)
        resp = self.client.get("/api/public/events/sommerfest/")
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["quotas"], [{"name": "Allgemein", "state": "open"}])
        self.assertTrue(body["registration_open"])
        text = resp.content.decode()
        for word in ("seats", "held", "confirmed", "Geheim", "auto_limit", "token"):
            self.assertNotIn(word, text)

    def test_public_state_ignores_uni_quotas(self):
        self.quota.seats = 0
        self.quota.when_full = Quota.WhenFull.CLOSED
        self.quota.save()
        make_quota(self.ev, name="Uni", seats=3, uni_only=True)
        body = self.client.get("/api/public/events/sommerfest/").json()
        self.assertEqual(body["state"], "full")
        self.assertEqual(body["uni_state"], "open")
        self.assertEqual(body["quotas"], [{"name": "Allgemein", "state": "full"}])

    def test_event_with_only_uni_quota(self):
        self.quota.delete()
        make_quota(self.ev, name="Uni", seats=3, uni_only=True)
        body = self.client.get("/api/public/events/sommerfest/").json()
        self.assertEqual((body["state"], body["uni_state"]), ("closed", "open"))
        self.assertEqual(body["quotas"], [])

    def test_uni_state_closed_without_uni_quotas(self):
        body = self.client.get("/api/public/events/sommerfest/").json()
        self.assertEqual(body["uni_state"], "closed")

    def test_uni_code_quota_not_in_uni_state(self):
        make_quota(self.ev, name="VIP", access=Quota.Access.CODE, uni_only=True, seats=3)
        body = self.client.get("/api/public/events/sommerfest/").json()
        self.assertEqual(body["uni_state"], "closed")

    def test_quota_states(self):
        t = now()
        self.quota.seats = 1
        self.quota.save()
        reg(self.ev)
        make_quota(self.ev, name="Voll", seats=0, when_full=Quota.WhenFull.CLOSED)
        make_quota(self.ev, name="Bald", opens_at=t + timedelta(days=1))
        make_quota(self.ev, name="Vorbei", closes_at=t - timedelta(days=1))
        make_quota(self.ev, name="Frei", seats=3)
        states = {
            q["name"]: q["state"]
            for q in self.client.get("/api/public/events/sommerfest/").json()["quotas"]
        }
        self.assertEqual(
            states,
            {
                "Allgemein": "waitlist",
                "Voll": "full",
                "Bald": "not_yet",
                "Vorbei": "over",
                "Frei": "open",
            },
        )

    def test_event_fields_and_questions(self):
        venue = Venue.objects.create(
            organizer=self.ev.organizer,
            name="Schloss",
            street="Neuer Graben 29",
            postal_code="49074",
            city="Osnabrück",
            directions="Haupteingang",
            accessibility="Rampe",
            map_url="https://map.example.org/x",
        )
        self.ev.venue = venue
        self.ev.max_companions = 2
        self.ev.title_en = "Summer party"
        self.ev.title_de = "Sommerfest"
        self.ev.save()
        q = Question.objects.create(
            event=self.ev, label_de="Essen?", label_en="Food?",
            kind=Question.Kind.CHOICE, options=["veg", "meat"], required=True,
        )
        body = self.client.get("/api/public/events/sommerfest/?lang=en").json()
        self.assertEqual(body["title"], "Summer party")
        self.assertEqual(body["location_line"], venue.one_line())
        self.assertEqual(body["directions"], "Haupteingang")
        self.assertEqual(body["accessibility"], "Rampe")
        self.assertEqual(body["map_url"], "https://map.example.org/x")
        self.assertEqual(body["max_companions"], 2)
        self.assertEqual(
            body["questions"],
            [{"id": q.id, "label": "Food?", "kind": "choice",
              "options": ["veg", "meat"], "option_labels": ["veg", "meat"],
              "hint": "", "required": True, "allow_other": False}],
        )
        body = self.client.get("/api/public/events/sommerfest/?lang=de").json()
        self.assertEqual(body["title"], "Sommerfest")
        self.assertEqual(body["questions"][0]["label"], "Essen?")

    def test_public_questions_hide_in_form_false_and_expose_allow_other(self):
        Question.objects.create(
            event=self.ev, label="Sichtbar", kind=Question.Kind.CHOICE,
            options=["a", "b"], allow_other=True,
        )
        Question.objects.create(event=self.ev, label="Versteckt", kind="text", in_form=False)
        qs = self.client.get("/api/public/events/sommerfest/").json()["questions"]
        self.assertEqual([q["label"] for q in qs], ["Sichtbar"])
        self.assertTrue(qs[0]["allow_other"])

    def test_public_question_option_labels_en(self):
        Question.objects.create(
            event=self.ev, label_de="Essen?", label_en="Food?",
            hint_de="Bitte wählen", hint_en="Please choose",
            kind=Question.Kind.CHOICE, options=["vegetarisch", "vegan"],
            options_en=["vegetarian", "vegan"],
        )
        q = self.client.get("/api/public/events/sommerfest/?lang=en").json()["questions"][0]
        self.assertEqual(q["options"], ["vegetarisch", "vegan"])
        self.assertEqual(q["option_labels"], ["vegetarian", "vegan"])
        self.assertEqual(q["hint"], "Please choose")
        q = self.client.get("/api/public/events/sommerfest/?lang=de").json()["questions"][0]
        self.assertEqual(q["option_labels"], ["vegetarisch", "vegan"])
        self.assertEqual(q["hint"], "Bitte wählen")

    def test_public_question_without_options_en(self):
        Question.objects.create(
            event=self.ev, label="Essen?", kind=Question.Kind.CHOICE,
            options=["vegetarisch", "vegan"],
        )
        q = self.client.get("/api/public/events/sommerfest/?lang=en").json()["questions"][0]
        self.assertEqual(q["option_labels"], q["options"])
        self.assertEqual(q["hint"], "")

    def test_unpublished_or_locked_event_404(self):
        for status in (Event.Status.DRAFT, Event.Status.ENDED, Event.Status.CANCELLED):
            self.ev.status = status
            self.ev.save()
            self.assertEqual(
                self.client.get("/api/public/events/sommerfest/").status_code, 404
            )
        self.ev.status = Event.Status.PAUSED
        self.ev.save()
        resp = self.client.get("/api/public/events/sommerfest/")
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(resp.json()["registration_open"])
        self.ev.status = Event.Status.PUBLISHED
        self.ev.locked_by_admin = True
        self.ev.save()
        self.assertEqual(
            self.client.get("/api/public/events/sommerfest/").status_code, 404
        )
        self.assertEqual(self.client.get("/api/public/events/nope/").status_code, 404)


class CodeTests(ApiTestCase):
    def test_valid_code(self):
        q = make_quota(self.ev, name="Geheim", access=Quota.Access.CODE)
        (invite,) = generate(q, kind=InviteCode.Kind.SHARED, max_uses=5)
        resp = self.client.get(f"/api/public/codes/{invite.code.lower()}/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(
            resp.json(),
            {
                "event_slug": "sommerfest",
                "event_title": self.ev.title,
                "quota_name": "Geheim",
                "registration_open": True,
                "uni_only": False,
            },
        )

    def test_code_view_reports_uni_only_quota(self):
        q = make_quota(self.ev, name="VIP", access=Quota.Access.CODE, uni_only=True)
        (invite,) = generate(q, kind=InviteCode.Kind.SHARED)
        resp = self.client.get(f"/api/public/codes/{invite.code}/")
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.json()["uni_only"])

    def test_code_view_reports_event_level_registration_open(self):
        q = make_quota(self.ev, name="Geheim", access=Quota.Access.CODE)
        (invite,) = generate(q, kind=InviteCode.Kind.SHARED)
        url = f"/api/public/codes/{invite.code}/"
        self.assertTrue(self.client.get(url).json()["registration_open"])
        self.ev.status = Event.Status.PAUSED
        self.ev.save()
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(resp.json()["registration_open"])

    def test_code_view_returns_event_title(self):
        q = make_quota(self.ev, name="Geheim", access=Quota.Access.CODE)
        (invite,) = generate(q, kind=InviteCode.Kind.SHARED)
        Event.objects.filter(pk=self.ev.pk).update(
            title_de="Sommerfest", title_en="Summer party"
        )
        for lang, title in (("en", "Summer party"), ("de", "Sommerfest")):
            resp = self.client.get(f"/api/public/codes/{invite.code}/?lang={lang}")
            self.assertEqual(resp.json()["event_title"], title)

    def test_foreign_expired_code_reports_unknown(self):
        other = make_event(slug="anderes")
        q = make_quota(other, name="Geheim", access=Quota.Access.CODE)
        (expired,) = generate(
            q, kind=InviteCode.Kind.SHARED, expires_at=now() - timedelta(minutes=1)
        )
        (used,) = generate(q, kind=InviteCode.Kind.PERSONAL)
        InviteCode.objects.filter(pk=used.pk).update(uses=1)
        for invite in (expired, used):
            resp = self.post_registration(code=invite.code)
            self.assertEqual(
                (resp.status_code, resp.json()), (400, {"code": "code_unknown"})
            )
        # CodeView: a code of a non-public event is unknown, even when expired.
        other.status = Event.Status.DRAFT
        other.save()
        for invite in (expired, used):
            resp = self.client.get(f"/api/public/codes/{invite.code}/")
            self.assertEqual(
                (resp.status_code, resp.json()), (404, {"code": "code_unknown"})
            )

    def test_code_errors(self):
        q = make_quota(self.ev, name="Geheim", access=Quota.Access.CODE)
        resp = self.client.get("/api/public/codes/XXXXXXXXXX/")
        self.assertEqual((resp.status_code, resp.json()), (404, {"code": "code_unknown"}))
        (expired,) = generate(
            q, kind=InviteCode.Kind.SHARED, expires_at=now() - timedelta(minutes=1)
        )
        resp = self.client.get(f"/api/public/codes/{expired.code}/")
        self.assertEqual((resp.status_code, resp.json()), (404, {"code": "code_expired"}))
        (used,) = generate(q, kind=InviteCode.Kind.PERSONAL)
        used.uses = 1
        used.save()
        resp = self.client.get(f"/api/public/codes/{used.code}/")
        self.assertEqual((resp.status_code, resp.json()), (404, {"code": "code_used_up"}))
        (ok,) = generate(q, kind=InviteCode.Kind.SHARED)
        self.ev.status = Event.Status.DRAFT
        self.ev.save()
        resp = self.client.get(f"/api/public/codes/{ok.code}/")
        self.assertEqual((resp.status_code, resp.json()), (404, {"code": "code_unknown"}))


class UniProofApiTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.uni = make_quota(self.ev, name="Uni", uni_only=True)

    def proof_key(self, at=None):
        store_login("p" * 32, {"email": "A@Uni.de"}, at or now())
        key, _ = claim("p" * 32, at or now())
        return key

    def test_register_with_proof_header(self):
        self.assertTrue(self.ev.require_email_verification)
        resp = self.client.post(
            "/api/public/events/sommerfest/registrations/",
            {"first_name": "Anna", "last_name": "Muster", "email": "x@x.de"},
            format="json", HTTP_X_TICKETBAR_PROOF=self.proof_key(),
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertEqual(resp.json(), {"status": CONFIRMED, "email_verification_required": False})
        r = Registration.objects.get()
        self.assertEqual((r.email, r.quota), ("a@uni.de", self.uni))

    def test_expired_proof_rejected(self):
        key = self.proof_key(now() - timedelta(minutes=31))
        for value in (key, "unknown"):
            resp = self.client.post(
                "/api/public/events/sommerfest/registrations/",
                {"first_name": "Anna", "last_name": "Muster", "email": "x@x.de"},
                format="json", HTTP_X_TICKETBAR_PROOF=value,
            )
            self.assertEqual((resp.status_code, resp.json()), (400, {"code": "proof_expired"}))
        self.assertFalse(Registration.objects.exists())

    def test_uni_code_errors_are_conflicts(self):
        vip = make_quota(self.ev, access="code", uni_only=True)
        [c] = generate(vip, kind="shared")
        resp = self.post_registration(code=c.code)
        self.assertEqual((resp.status_code, resp.json()), (409, {"code": "uni_login_required"}))

    @override_settings(CORS_ALLOWED_ORIGINS=["http://localhost:5181"])
    def test_cors_allows_proof_header(self):
        resp = self.client.options(
            "/api/public/events/sommerfest/registrations/",
            HTTP_ORIGIN="http://localhost:5181",
            HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST",
            HTTP_ACCESS_CONTROL_REQUEST_HEADERS="content-type, x-ticketbar-proof",
        )
        self.assertIn("x-ticketbar-proof", resp["Access-Control-Allow-Headers"])


class RegisterApiTests(ApiTestCase):
    def test_register_response_contains_no_token(self):
        resp = self.post_registration()
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(
            resp.json(), {"status": CONFIRMED, "email_verification_required": True}
        )
        r = Registration.objects.get()
        self.assertNotIn(r.token, resp.content.decode())
        self.assertNotIn("token", resp.json())

    def test_register_passes_fields(self):
        self.ev.max_companions = 2
        self.ev.save()
        q = Question.objects.create(
            event=self.ev, label="Essen?", kind=Question.Kind.BOOL, required=True
        )
        resp = self.post_registration(
            first_name="  Anna  ", last_name="Muster", companions=1, companion_names="Ben",
            answers={str(q.id): True}, language="en",
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        r = Registration.objects.get()
        self.assertEqual(
            (r.name, r.companions, r.companion_names, r.answers, r.language),
            ("Anna Muster", 1, "Ben", {str(q.id): True}, "en"),
        )

    def test_language_defaults_from_request(self):
        self.client.post(
            "/api/public/events/sommerfest/registrations/",
            {"first_name": "A", "last_name": "X", "email": "a@x.de"}, format="json",
            HTTP_ACCEPT_LANGUAGE="en",
        )
        self.client.post(
            "/api/public/events/sommerfest/registrations/",
            {"first_name": "B", "last_name": "X", "email": "b@x.de"}, format="json",
            HTTP_ACCEPT_LANGUAGE="fr",
        )
        langs = dict(Registration.objects.values_list("email", "language"))
        self.assertEqual(langs["a@x.de"], "en")
        # LocaleMiddleware falls back to LANGUAGE_CODE ("en") for unsupported
        # languages, so the "de" fallback only applies without any active language.
        self.assertEqual(langs["b@x.de"], "en")

    def test_duplicate_returns_409_with_code(self):
        self.assertEqual(self.post_registration().status_code, 201)
        resp = self.post_registration(email="ANNA@x.de")
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.json(), {"code": "already_registered"})

    def test_error_mapping(self):
        resp = self.post_registration(companions=3)
        self.assertEqual((resp.status_code, resp.json()), (400, {"code": "too_many_companions"}))
        resp = self.post_registration(code="XXXXXXXXXX")
        self.assertEqual((resp.status_code, resp.json()), (400, {"code": "code_unknown"}))
        self.ev.status = Event.Status.PAUSED
        self.ev.save()
        resp = self.post_registration()
        self.assertEqual((resp.status_code, resp.json()), (409, {"code": "closed"}))

    def test_validation_errors(self):
        resp = self.post_registration(first_name="   ", email="kaputt", language="fr")
        self.assertEqual(resp.status_code, 400)
        body = resp.json()
        self.assertEqual(body["code"], "invalid")
        self.assertEqual(set(body["fields"]), {"first_name", "email", "language"})
        self.assertEqual(body["fields"]["first_name"], ["required"])
        resp = self.post_registration(last_name="x" * 71, companions=-1, answers=[1])
        self.assertEqual(
            set(resp.json()["fields"]), {"last_name", "companions", "answers"}
        )
        self.assertEqual(resp.json()["fields"]["last_name"], ["max_length"])
        self.assertEqual(Registration.objects.count(), 0)

    def test_name_parts_are_stored_and_mailed(self):
        with self.captureOnCommitCallbacks(execute=True):
            resp = self.post_registration(
                title="Prof. Dr.", first_name="Kim", last_name="Muster", language="de"
            )
        self.assertEqual(resp.status_code, 201, resp.content)
        r = Registration.objects.get()
        self.assertEqual(
            (r.title, r.first_name, r.last_name, r.name),
            ("Prof. Dr.", "Kim", "Muster", "Prof. Dr. Kim Muster"),
        )
        self.assertIn("Hallo Prof. Dr. Kim Muster,", mail.outbox[0].body)

    def test_missing_names_are_required(self):
        resp = self.client.post(
            "/api/public/events/sommerfest/registrations/",
            {"email": "a@x.de"}, format="json",
        )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(
            resp.json()["fields"], {"first_name": ["required"], "last_name": ["required"]}
        )

    def test_title_too_long(self):
        resp = self.post_registration(title="x" * 51)
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["fields"], {"title": ["max_length"]})

    def test_legacy_name_only(self):
        resp = self.client.post(
            "/api/public/events/sommerfest/registrations/",
            {"name": "Kim Muster", "email": "a@x.de"}, format="json",
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        r = Registration.objects.get()
        self.assertEqual((r.first_name, r.last_name, r.name), ("Kim", "Muster", "Kim Muster"))

    def test_unknown_or_unpublished_event_404(self):
        self.assertEqual(self.post_registration(slug="nope").status_code, 404)
        self.ev.status = Event.Status.DRAFT
        self.ev.save()
        self.assertEqual(self.post_registration().status_code, 404)

    def test_honeypot_returns_201_and_saves_nothing(self):
        resp = self.post_registration(website="http://spam.example")
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(
            resp.json(), {"status": PENDING, "email_verification_required": True}
        )
        self.assertEqual(Registration.objects.count(), 0)

    def test_honeypot_reports_pending(self):
        Event.objects.filter(pk=self.ev.pk).update(require_email_verification=False)
        resp = self.post_registration(website="x")
        self.assertEqual(
            resp.json(), {"status": "pending", "email_verification_required": False}
        )

    def test_invalid_json_shape(self):
        resp = self.client.post(
            "/api/public/events/sommerfest/registrations/",
            "{not json",
            content_type="application/json",
        )
        self.assertEqual((resp.status_code, resp.json()), (400, {"code": "invalid_json"}))

    def test_post_without_csrf_token_works(self):
        # enforce_csrf_checks=True in setUp: the view must not require CSRF.
        self.assertEqual(self.post_registration().status_code, 201)


class MyRegistrationTests(ApiTestCase):
    def url(self, r, suffix=""):
        return f"/api/public/registrations/{r.token}/{suffix}"

    def test_unknown_token_404(self):
        for path in ("", "verify/", "cancel/", "attend/"):
            method = self.client.get if path == "" else self.client.post
            resp = method(f"/api/public/registrations/unknown-token/{path}")
            self.assertEqual(resp.status_code, 404)
        resp = self.client.get("/api/public/registrations/unknown-token/calendar.ics")
        self.assertEqual(resp.status_code, 404)

    def test_my_registration_has_days(self):
        day = self.ev.days.get()
        EventDay.objects.create(
            event=self.ev, date=day.date + timedelta(days=1),
            start_time=day.start_time, duration_minutes=60,
        )
        r = reg(self.ev)
        days = self.client.get(self.url(r)).json()["event"]["days"]
        self.assertEqual(len(days), 2)

    def test_my_registration_lists_messages(self):
        r = reg(self.ev, language="en")
        verify(r)
        old = Message.objects.create(
            event=self.ev, subject_de="Alt", body_de="Nur deutsch\nZeile 2",
            audience="statuses", statuses=["confirmed"],
            created_at=now() - timedelta(days=1),
        )
        new = Message.objects.create(
            event=self.ev, subject_de="Neu", body_de="Text",
            subject_en="New", body_en="English text",
            audience="statuses", statuses=["confirmed"],
        )
        messages = self.client.get(self.url(r)).json()["messages"]
        self.assertEqual([m["id"] for m in messages], [new.pk, old.pk])
        self.assertEqual(messages[0]["subject"], "New")
        self.assertEqual(messages[0]["body"], "English text")
        self.assertEqual(messages[1]["subject"], "Alt")
        self.assertEqual(messages[1]["body"], "Nur deutsch\nZeile 2")
        for m in messages:
            self.assertEqual(set(m), {"id", "subject", "body", "created_at"})

    def test_my_registration_without_messages(self):
        r = reg(self.ev)
        self.assertEqual(self.client.get(self.url(r)).json()["messages"], [])

    def test_get_does_not_change_state(self):
        r = reg(self.ev)
        resp = self.client.get(self.url(r) + "?verify=1")
        self.assertEqual(resp.status_code, 200)
        r.refresh_from_db()
        self.assertIsNone(r.email_verified_at)
        self.assertTrue(resp.json()["email_unverified"])

    def test_payload(self):
        self.ev.online_url = "https://meet.example.org/x"
        self.ev.save()
        r = reg(self.ev, email="anna@x.de", first_name="Anna", last_name="Muster", answers={})
        verify(r)
        body = self.client.get(self.url(r)).json()
        self.assertEqual(body["status"], CONFIRMED)
        self.assertEqual(body["name"], "Anna Muster")
        self.assertEqual(body["email"], "anna@x.de")
        self.assertEqual(body["companions"], 0)
        self.assertEqual(body["language"], "de")
        self.assertIsNone(body["waitlist_position"])
        self.assertTrue(body["can_cancel"])
        self.assertEqual(body["event"]["slug"], "sommerfest")
        self.assertEqual(body["event"]["online_url"], "https://meet.example.org/x")
        self.assertEqual(
            body["event"]["contact_email"], self.ev.effective_contact_email()
        )
        self.assertNotIn("token", body)
        body = self.client.get(self.url(r)).json()
        # The calendar links deliberately carry the participant's own page link.
        body.pop("calendar_links")
        self.assertNotIn(r.token, json.dumps(body))

    def test_online_url_only_when_confirmed_and_verified(self):
        self.ev.online_url = "https://meet.example.org/x"
        self.ev.save()
        r = reg(self.ev, email="o@x.de")
        body = self.client.get(self.url(r)).json()
        self.assertTrue(body["email_unverified"])
        self.assertEqual(body["event"]["online_url"], "")
        verify(r)
        self.assertEqual(
            self.client.get(self.url(r)).json()["event"]["online_url"],
            "https://meet.example.org/x",
        )
        cancel(r)
        self.assertEqual(self.client.get(self.url(r)).json()["event"]["online_url"], "")

    def test_answers_come_with_labels_in_question_order(self):
        q2 = Question.objects.create(
            event=self.ev, position=2, label="Vegetarisch?", kind="bool"
        )
        q1 = Question.objects.create(
            event=self.ev, position=1, label="Haus", kind="choice", options=["A", "B"]
        )
        Question.objects.create(event=self.ev, position=3, label="Frei", kind="text")
        r = reg(self.ev, email="q@x.de", answers={str(q2.id): True, str(q1.id): "B"})
        self.assertEqual(
            self.client.get(self.url(r)).json()["answers"],
            [
                {"question_id": q1.id, "label": "Haus", "value": "B"},
                {"question_id": q2.id, "label": "Vegetarisch?", "value": True},
            ],
        )

    def test_my_registration_translates_answer(self):
        q = Question.objects.create(
            event=self.ev, label="Essen", kind="choice",
            options=["vegetarisch", "vegan"], options_en=["vegetarian", "vegan"],
        )
        m = Question.objects.create(
            event=self.ev, position=2, label="Tage", kind="multi",
            options=["Montag", "Dienstag"], options_en=["Monday", "Tuesday"],
        )
        r = reg(self.ev, email="t@x.de", answers={str(q.id): "vegetarisch", str(m.id): ["Montag"]})
        body = self.client.get(self.url(r) + "?lang=en").json()
        self.assertEqual([a["value"] for a in body["answers"]], ["vegetarian", ["Monday"]])
        body = self.client.get(self.url(r) + "?lang=de").json()
        self.assertEqual([a["value"] for a in body["answers"]], ["vegetarisch", ["Montag"]])
        q.options = ["vegan", "andere"]
        q.options_en = ["vegan", "other"]
        q.save()
        body = self.client.get(self.url(r) + "?lang=en").json()
        self.assertEqual(body["answers"][0]["value"], "vegetarisch")

    def test_waitlist_position_counts_only_eligible_same_quota(self):
        self.quota.seats = 0
        self.quota.save()
        other = make_quota(self.ev, name="Andere", seats=0, access=Quota.Access.CODE)
        t = now()
        a = reg(self.ev, "a@x.de", now=t)  # verified waiter ahead
        b = reg(self.ev, "b@x.de", now=t + timedelta(seconds=1))  # unverified
        o = Registration.objects.create(  # other quota, verified, earlier
            event=self.ev, quota=other, name="O", email="o@x.de", language="de",
            status=WAITLISTED, email_verified_at=t, created_at=t - timedelta(hours=1),
        )
        c = reg(self.ev, "c@x.de", now=t + timedelta(seconds=2))
        for r in (a, c):
            verify(r, now=t + timedelta(seconds=3))
        self.assertEqual(a.quota_id, c.quota_id)
        self.assertNotEqual(o.quota_id, c.quota_id)
        self.assertEqual(b.quota_id, c.quota_id)
        body = self.client.get(self.url(c)).json()
        self.assertEqual(body["status"], WAITLISTED)
        self.assertEqual(body["waitlist_position"], 2)
        self.assertFalse(body["email_unverified"])

    def test_waitlist_position_across_public_quotas(self):
        self.quota.seats = 0
        self.quota.save()
        second = make_quota(self.ev, name="Zweite", seats=0)
        Event.objects.filter(pk=self.ev.pk).update(require_email_verification=False)
        t = now()
        a = reg(self.ev, "a@x.de", now=t)
        b = reg(self.ev, "b@x.de", now=t + timedelta(seconds=1))
        c = reg(self.ev, "c@x.de", now=t + timedelta(seconds=2))
        Registration.objects.filter(pk=b.pk).update(quota=second)
        # Promotion order: first quota's waiters (a, c), then the second's (b).
        positions = {
            r: self.client.get(self.url(r)).json()["waitlist_position"] for r in (a, b, c)
        }
        self.assertEqual(
            positions, {a: 1, c: 2, b: 3}
        )

    def test_unverified_has_no_position_and_no_ics(self):
        self.quota.seats = 1
        self.quota.save()
        confirmed = reg(self.ev, "c@x.de")
        waiting = reg(self.ev, "w@x.de")
        self.assertEqual((confirmed.status, waiting.status), (CONFIRMED, WAITLISTED))
        body = self.client.get(self.url(waiting)).json()
        self.assertTrue(body["email_unverified"])
        self.assertIsNone(body["waitlist_position"])
        self.assertEqual(
            self.client.get(self.url(confirmed, "calendar.ics")).status_code, 404
        )
        verify(confirmed)
        self.assertEqual(
            self.client.get(self.url(confirmed, "calendar.ics")).status_code, 200
        )

    def test_get_with_verify_param_changes_nothing(self):
        r = reg(self.ev)
        for suffix in ("", "verify/", "calendar.ics"):
            self.client.get(self.url(r, suffix) + "?verify=1&cancel=1")
        r.refresh_from_db()
        self.assertIsNone(r.email_verified_at)
        self.assertNotEqual(r.status, CANCELLED)

    def test_verify(self):
        r = reg(self.ev)
        resp = self.client.post(self.url(r, "verify/"))
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(resp.json()["email_unverified"])
        r.refresh_from_db()
        self.assertIsNotNone(r.email_verified_at)

    def test_verify_errors(self):
        r = reg(self.ev)
        cancel(r)
        resp = self.client.post(self.url(r, "verify/"))
        self.assertEqual((resp.status_code, resp.json()), (400, {"code": "not_verifiable"}))

    def test_cancel(self):
        r = reg(self.ev)
        resp = self.client.post(self.url(r, "cancel/"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["status"], CANCELLED)
        self.assertFalse(resp.json()["can_cancel"])
        resp = self.client.post(self.url(r, "cancel/"))
        self.assertEqual((resp.status_code, resp.json()), (400, {"code": "not_cancellable"}))

    def test_can_cancel_false_after_start(self):
        r = reg(self.ev)
        Event.objects.filter(pk=self.ev.pk).update(starts_at=now() - timedelta(hours=1))
        self.assertFalse(self.client.get(self.url(r)).json()["can_cancel"])

    def _confirmed_with_due(self):
        r = reg(self.ev)
        verify(r)
        due = now() + timedelta(days=1)
        Registration.objects.filter(pk=r.pk).update(attendance_due_at=due)
        return r

    def test_attendance_and_calendar_links(self):
        r = self._confirmed_with_due()
        body = self.client.get(self.url(r)).json()
        att = body["attendance"]
        self.assertTrue(att["can_confirm"])
        self.assertIsNotNone(att["due_at"])
        self.assertIsNone(att["confirmed_at"])
        self.assertEqual(len(body["calendar_links"]), 1)
        self.assertEqual(set(body["calendar_links"][0]), {"day", "google", "outlook"})

    def test_waitlisted_has_no_links_and_cannot_confirm(self):
        self.quota.seats = 1
        self.quota.when_full = Quota.WhenFull.WAITLIST
        self.quota.save()
        reg(self.ev, "first@x.de")
        r = reg(self.ev, "w@x.de")
        self.assertEqual(r.status, WAITLISTED)
        body = self.client.get(self.url(r)).json()
        self.assertEqual(body["calendar_links"], [])
        self.assertFalse(body["attendance"]["can_confirm"])

    def test_unverified_has_no_links_and_cannot_confirm(self):
        r = reg(self.ev)
        Registration.objects.filter(pk=r.pk).update(attendance_due_at=now() + timedelta(days=1))
        body = self.client.get(self.url(r)).json()
        self.assertEqual(body["calendar_links"], [])
        self.assertFalse(body["attendance"]["can_confirm"])

    def test_can_confirm_needs_due_date(self):
        r = reg(self.ev)
        verify(r)
        self.assertFalse(self.client.get(self.url(r)).json()["attendance"]["can_confirm"])

    def test_get_with_attend_param_changes_nothing(self):
        r = self._confirmed_with_due()
        self.client.get(self.url(r) + "?attend=1")
        self.client.get(self.url(r, "attend/") + "?attend=1")
        r.refresh_from_db()
        self.assertIsNone(r.attendance_confirmed_at)

    def test_attend(self):
        r = self._confirmed_with_due()
        resp = self.client.post(self.url(r, "attend/"))
        self.assertEqual(resp.status_code, 200)
        att = resp.json()["attendance"]
        self.assertIsNotNone(att["confirmed_at"])
        self.assertFalse(att["can_confirm"])
        r.refresh_from_db()
        self.assertIsNotNone(r.attendance_confirmed_at)
        resp = self.client.post(self.url(r, "attend/"))
        self.assertEqual((resp.status_code, resp.json()), (409, {"code": "not_confirmable"}))

    def test_attend_requires_confirmed(self):
        self.quota.seats = 1
        self.quota.when_full = Quota.WhenFull.WAITLIST
        self.quota.save()
        reg(self.ev, "first@x.de")
        r = reg(self.ev, "w@x.de")
        resp = self.client.post(self.url(r, "attend/"))
        self.assertEqual((resp.status_code, resp.json()), (409, {"code": "not_confirmable"}))

    def test_attend_view_shares_base_with_cancel(self):
        from registrations import api

        self.assertEqual(api.AttendView.__bases__, api.CancelView.__bases__)

    def test_ics_only_when_confirmed(self):
        self.quota.acceptance = Quota.Acceptance.REVIEW
        self.quota.save()
        pending = reg(self.ev, "p@x.de")
        self.assertEqual(pending.status, PENDING)
        self.assertEqual(self.client.get(self.url(pending, "calendar.ics")).status_code, 404)
        self.quota.acceptance = Quota.Acceptance.AUTO
        self.quota.save()
        r = reg(self.ev)
        verify(r)
        resp = self.client.get(self.url(r, "calendar.ics"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["Content-Type"], "text/calendar; charset=utf-8")
        self.assertEqual(
            resp["Content-Disposition"], 'attachment; filename="event.ics"'
        )
        self.assertIn(b"BEGIN:VCALENDAR", resp.content)
        cancel(r)
        self.assertEqual(self.client.get(self.url(r, "calendar.ics")).status_code, 404)


class ThrottleTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        make_event(slug="sommerfest")
        self.client = APIClient()

    @override_settings(TICKETBAR_THROTTLE_WRITE="2/hour")
    def test_write_throttle(self):
        codes = [
            self.client.post(
                "/api/public/events/sommerfest/registrations/",
                {"name": "A", "email": f"a{i}@x.de"}, format="json",
            ).status_code
            for i in range(3)
        ]
        self.assertEqual(codes, [201, 201, 429])

    @override_settings(TICKETBAR_THROTTLE_READ="2/hour")
    def test_read_throttle(self):
        codes = [
            self.client.get("/api/public/events/sommerfest/").status_code
            for _ in range(3)
        ]
        self.assertEqual(codes, [200, 200, 429])

    @override_settings(TICKETBAR_THROTTLE_WRITE="1/hour")
    def test_throttled_error_shape(self):
        url = "/api/public/events/sommerfest/registrations/"
        self.client.post(url, {"first_name": "A", "last_name": "X", "email": "a@x.de"}, format="json")
        resp = self.client.post(url, {"first_name": "B", "last_name": "X", "email": "b@x.de"}, format="json")
        self.assertEqual(resp.status_code, 429)
        body = resp.json()
        self.assertEqual(body["code"], "throttled")
        self.assertIsInstance(body["retry_after"], int)
        self.assertGreater(body["retry_after"], 0)
        self.assertEqual(set(body), {"code", "retry_after"})

    def test_cache_key_hashes_ip(self):
        import hashlib

        from rest_framework.test import APIRequestFactory

        from common.throttling import PublicReadThrottle, PublicWriteThrottle

        request = APIRequestFactory().get("/", REMOTE_ADDR="10.1.2.3")
        digest = hashlib.sha256(b"10.1.2.3").hexdigest()
        for throttle in (PublicReadThrottle(), PublicWriteThrottle()):
            key = throttle.get_cache_key(request, None)
            self.assertNotIn("10.1.2.3", key)
            self.assertIn(digest, key)
            self.assertIn(throttle.scope, key)


class AnswerApiTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.r = reg(self.ev)
        self.opt = Question.objects.create(
            event=self.ev, label="Diet", kind="choice", options=["a", "b"]
        )
        self.req = Question.objects.create(
            event=self.ev, label="Name tag", kind="text", required=True
        )
        self.req_answer = {str(self.req.id): "x"}
        Registration.objects.filter(pk=self.r.pk).update(answers=self.req_answer)

    def post(self, qid, value, r=None):
        r = r or self.r
        return self.client.post(
            f"/api/public/registrations/{r.token}/answers/",
            {"question_id": qid, "value": value},
            format="json",
        )

    def answers(self):
        return Registration.objects.get(pk=self.r.pk).answers

    def test_save_overwrite_and_clear(self):
        from mailing.models import SentMail
        from registrations.models import TimelineEntry

        with self.captureOnCommitCallbacks(execute=True):
            resp = self.post(self.opt.id, "a")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(self.answers()[str(self.opt.id)], "a")
        q = next(x for x in resp.json()["questions"] if x["id"] == self.opt.id)
        self.assertEqual(q["answer"], "a")
        self.assertEqual(
            TimelineEntry.objects.filter(kind=TimelineEntry.Kind.ANSWERED).count(), 1
        )
        with self.captureOnCommitCallbacks(execute=True):
            self.post(self.opt.id, "b")
        self.assertEqual(self.answers()[str(self.opt.id)], "b")
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(self.post(self.opt.id, None).status_code, 200)
        self.assertNotIn(str(self.opt.id), self.answers())
        self.assertEqual(SentMail.objects.count(), 0)

    def test_null_on_required_question_400(self):
        resp = self.post(self.req.id, None)
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json(), {"code": "invalid_answers"})
        self.assertEqual(self.answers(), self.req_answer)

    def test_invalid_values_400(self):
        other_ev = make_event(slug="andere")
        foreign = Question.objects.create(event=other_ev, label="F", kind="text")
        multi = Question.objects.create(
            event=self.ev, label="M", kind="multi", options=["x", "y"], allow_other=True
        )
        opt_text = Question.objects.create(event=self.ev, label="T", kind="text")
        other_choice = Question.objects.create(
            event=self.ev, label="C", kind="choice", options=["a"], allow_other=True
        )
        cases = [
            (opt_text.id, ""),
            (opt_text.id, "  "),
            (other_choice.id, "  "),
            (foreign.id, "x"),
            (999999, "x"),
            (self.opt.id, "zzz"),
            (self.opt.id, ""),
            (self.opt.id, "   "),
            (self.opt.id, 5),
            (self.req.id, ""),
            (self.req.id, "  "),
            (multi.id, []),
            (multi.id, ["A-frei", "B-frei"]),
            (multi.id, ["x", "x"]),
            (multi.id, ["Nuss", "Nuss "]),
            ("abc", "x"),
            (True, "x"),
            (1.5, "x"),
            ([1], "x"),
            (2**40, "x"),
            (-1, "x"),
        ]
        for qid, value in cases:
            with self.subTest(qid=qid, value=value):
                resp = self.post(qid, value)
                self.assertEqual(resp.status_code, 400)
                self.assertEqual(resp.json(), {"code": "invalid_answers"})
        self.assertEqual(self.answers(), self.req_answer)

    def test_malformed_bodies_400(self):
        url = f"/api/public/registrations/{self.r.token}/answers/"
        for body in ({}, {"question_id": self.opt.id}, {"value": "a"}, [], "x", [1, 2]):
            with self.subTest(body=body):
                resp = self.client.post(url, body, format="json")
                self.assertEqual(resp.status_code, 400)
                self.assertEqual(resp.json(), {"code": "invalid_answers"})
        resp = self.client.post(url, "{nope", content_type="application/json")
        self.assertEqual(resp.status_code, 400)

    def test_other_text_stored_stripped_and_multi_other_once(self):
        multi = Question.objects.create(
            event=self.ev, label="M", kind="multi", options=["x", "y"], allow_other=True
        )
        self.assertEqual(self.post(multi.id, ["x", "  Nüsse "]).status_code, 200)
        self.assertEqual(self.answers()[str(multi.id)], ["x", "Nüsse"])

    def test_cancelled_409(self):
        cancel(self.r)
        resp = self.post(self.opt.id, "a")
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.json(), {"code": "not_answerable"})

    def test_after_start_409(self):
        Event.objects.filter(pk=self.ev.pk).update(
            starts_at=now() - timedelta(hours=1), ends_at=now() + timedelta(hours=1)
        )
        resp = self.post(self.opt.id, "a")
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.json(), {"code": "not_answerable"})
        self.assertFalse(self.client.get(f"/api/public/registrations/{self.r.token}/").json()["can_answer"])

    def test_hidden_question_only_answerable_when_asked(self):
        from registrations.inquiries import send_inquiry

        hidden = Question.objects.create(
            event=self.ev, label="H", kind="text", in_form=False
        )
        verify(self.r)
        resp = self.post(hidden.id, "x")
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.json(), {"code": "not_answerable"})
        send_inquiry(self.ev, hidden, author=None, audience="selected", ids=[self.r.pk])
        resp = self.post(hidden.id, "x")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(self.answers()[str(hidden.id)], "x")

    def test_unknown_token_404(self):
        resp = self.client.post(
            "/api/public/registrations/unknown/answers/",
            {"question_id": 1, "value": "a"},
            format="json",
        )
        self.assertEqual(resp.status_code, 404)

    def test_get_with_inquiry_params_changes_nothing(self):
        from registrations.models import TimelineEntry

        before = self.answers()
        n = TimelineEntry.objects.count()
        resp = self.client.get(
            f"/api/public/registrations/{self.r.token}/?q={self.opt.id}&a=0"
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(self.answers(), before)
        self.assertEqual(TimelineEntry.objects.count(), n)

    def test_questions_open_flag(self):
        from registrations.inquiries import send_inquiry

        hidden = Question.objects.create(
            event=self.ev, label="H", kind="text", in_form=False
        )
        verify(self.r)
        data = self.client.get(f"/api/public/registrations/{self.r.token}/").json()
        self.assertEqual([q["id"] for q in data["questions"]], [self.opt.id, self.req.id])
        self.assertTrue(data["can_answer"])
        send_inquiry(self.ev, hidden, author=None, audience="selected", ids=[self.r.pk])
        data = self.client.get(f"/api/public/registrations/{self.r.token}/").json()
        qs = {q["id"]: q for q in data["questions"]}
        self.assertEqual(list(qs), [self.opt.id, self.req.id, hidden.id])
        self.assertTrue(qs[hidden.id]["open"])
        self.assertFalse(qs[self.opt.id]["open"])
        self.assertEqual(
            set(qs[hidden.id]),
            {"id", "label", "kind", "options", "option_labels", "hint", "required",
             "allow_other", "answer", "open"},
        )
        self.post(hidden.id, "ok")
        data = self.client.get(f"/api/public/registrations/{self.r.token}/").json()
        qs = {q["id"]: q for q in data["questions"]}
        self.assertFalse(qs[hidden.id]["open"])
        self.assertEqual(qs[hidden.id]["answer"], "ok")


@override_settings(
    TICKETBAR_THROTTLE_WRITE="1000/hour", TICKETBAR_THROTTLE_READ="1000/hour"
)
class PreviewApiTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.ev = make_event(slug="entwurf", status=Event.Status.DRAFT, title="Entwurf")
        Question.objects.create(event=self.ev, label="Frage", kind="text", position=0)

    def get(self, token):
        return self.client.get(f"/api/public/preview/{token}/")

    def test_draft_preview(self):
        from registrations.preview import make_preview_token

        resp = self.get(make_preview_token(self.ev.pk))
        self.assertEqual(resp.status_code, 200, resp.content)
        body = resp.json()
        self.assertEqual(body["title"], "Entwurf")
        self.assertTrue(body["preview"])
        self.assertEqual(resp["Cache-Control"], "no-store")
        self.assertEqual(len(body["questions"]), 1)

    def test_expired(self):
        from unittest import mock

        from registrations.preview import make_preview_token

        token = make_preview_token(self.ev.pk)
        with mock.patch("django.core.signing.time.time", return_value=time.time() + 10**6):
            resp = self.get(token)
        self.assertEqual(resp.status_code, 404)
        self.assertEqual(resp.json(), {"code": "preview_expired"})

    def test_tampered_and_deleted(self):
        from registrations.preview import make_preview_token

        token = make_preview_token(self.ev.pk)
        last = token[-1]
        tampered = token[:-1] + ("A" if last != "A" else "B")
        resp = self.get(tampered)
        self.assertEqual(resp.status_code, 404)
        self.assertEqual(resp.json(), {"code": "not_found"})
        self.assertEqual(self.get("müll").status_code, 404)
        self.ev.delete()
        resp = self.get(token)
        self.assertEqual(resp.status_code, 404)
        self.assertEqual(resp.json(), {"code": "not_found"})

    def test_side_effect_free(self):
        from registrations.preview import make_preview_token

        before = Event.objects.filter(pk=self.ev.pk).values().get()
        self.get(make_preview_token(self.ev.pk))
        self.assertEqual(Registration.objects.count(), 0)
        self.assertEqual(Event.objects.filter(pk=self.ev.pk).values().get(), before)
