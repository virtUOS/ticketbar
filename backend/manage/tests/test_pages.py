# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from events.models import Event
from manage.tests.test_events import EventSetup
from program.models import Page


class PageApiTests(EventSetup):
    def pages_url(self, suffix="", event=None):
        return self.url(event, f"pages/{suffix}")

    def make_page(self, slug, **kw):
        kw.setdefault("title_de", slug.title())
        return Page.objects.create(event=self.event, slug=slug, **kw)

    def post(self, data, user=None):
        return self.as_user(user or self.member).post(self.pages_url(), data, format="json")

    def test_member_lists_pages_in_order(self):
        self.make_page("b", position=1)
        self.make_page("a", position=0)
        resp = self.as_user(self.member).get(self.pages_url())
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual([p["slug"] for p in body], ["a", "b"])
        self.assertEqual(
            set(body[0]),
            {
                "id", "slug", "title_de", "title_en", "body_de", "body_en", "position",
                "visibility", "is_published", "updated_at",
            },
        )

    def test_create_appends_position(self):
        first = self.post({"slug": "anreise", "title_de": "Anreise"})
        second = self.post({"slug": "essen", "title_de": "Essen", "visibility": "registered"})
        self.assertEqual(first.status_code, 201, first.content)
        self.assertEqual((first.json()["position"], second.json()["position"]), (0, 1))
        self.assertEqual(second.json()["visibility"], "registered")
        self.assertFalse(first.json()["is_published"])

    def test_create_requires_title_de(self):
        resp = self.post({"slug": "x"})
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["code"], "invalid")
        self.assertIn("title_de", resp.json()["fields"])

    def test_reserved_slug_rejected(self):
        for slug in ("program", "register", "contributions"):
            resp = self.post({"slug": slug, "title_de": "P"})
            self.assertEqual(resp.status_code, 400, slug)
            self.assertEqual(
                resp.json(), {"code": "invalid", "fields": {"slug": ["slug_reserved"]}}
            )
        self.assertFalse(Page.objects.exists())

    def test_slug_must_be_lowercase_slug(self):
        for slug in ("Program", "My_Page", "a b", "ä"):
            resp = self.post({"slug": slug, "title_de": "T"})
            self.assertEqual(resp.status_code, 400, slug)
            self.assertEqual(
                resp.json(), {"code": "invalid", "fields": {"slug": ["invalid"]}}, slug
            )
        self.assertFalse(Page.objects.exists())

    def test_duplicate_slug_conflict(self):
        self.make_page("anreise")
        resp = self.post({"slug": "anreise", "title_de": "Nochmal"})
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.json(), {"code": "page_slug_taken", "fields": {"slug": ["page_slug_taken"]}})
        other = self.make_page("zwei")
        resp = self.as_user(self.member).patch(
            self.pages_url(f"{other.pk}/"), {"slug": "anreise"}, format="json"
        )
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.json()["code"], "page_slug_taken")

    def test_same_slug_allowed_in_other_event(self):
        self.make_page("anreise")
        Page.objects.create(event=self.km_event, slug="anreise", title_de="KM")
        self.assertEqual(Page.objects.filter(slug="anreise").count(), 2)

    def test_patch_sanitises_body(self):
        page = self.make_page("a")
        resp = self.as_user(self.member).patch(
            self.pages_url(f"{page.pk}/"),
            {"body_de": "<p>Hi</p><script>x()</script>", "is_published": True},
            format="json",
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertNotIn("script", resp.json()["body_de"])
        page.refresh_from_db()
        self.assertNotIn("script", page.body_de)
        self.assertIn("Hi", page.body_de)
        self.assertTrue(page.is_published)

    def test_delete(self):
        page = self.make_page("a")
        resp = self.as_user(self.member).delete(self.pages_url(f"{page.pk}/"))
        self.assertEqual(resp.status_code, 204)
        self.assertFalse(Page.objects.exists())

    def test_order_sets_positions(self):
        a, b, c = (self.make_page(s, position=i) for i, s in enumerate("abc"))
        resp = self.as_user(self.member).post(
            self.pages_url("order/"), {"ids": [c.pk, a.pk, b.pk]}, format="json"
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual([p["slug"] for p in resp.json()], ["c", "a", "b"])
        self.assertEqual(
            list(self.event.pages.values_list("slug", flat=True)), ["c", "a", "b"]
        )

    def test_order_rejects_incomplete_ids(self):
        a, b = self.make_page("a", position=0), self.make_page("b", position=1)
        foreign = Page.objects.create(event=self.km_event, slug="f", title_de="F")
        for ids in ([a.pk], [a.pk, a.pk], [a.pk, foreign.pk], [a.pk, b.pk, foreign.pk], "x", [True]):
            resp = self.as_user(self.member).post(
                self.pages_url("order/"), {"ids": ids}, format="json"
            )
            self.assertEqual(resp.status_code, 400, ids)
            self.assertEqual(resp.json()["code"], "invalid")
        self.assertEqual(list(self.event.pages.values_list("slug", flat=True)), ["a", "b"])

    def test_order_rejects_non_object_body(self):
        a = self.make_page("a", position=0)
        for body in ([a.pk], "x", 5):
            resp = self.as_user(self.member).post(
                self.pages_url("order/"), body, format="json"
            )
            self.assertEqual(resp.status_code, 400, body)
            # ManageAPIView.initial rejects non-object bodies before the view runs.
            self.assertEqual(resp.json(), {"code": "invalid_json"})

    def test_outsider_gets_404(self):
        page = self.make_page("a")
        for user in (self.nobody, self.km_admin):
            self.as_user(user)
            for method, suffix in (
                ("get", ""), ("post", ""), ("post", "order/"),
                ("patch", f"{page.pk}/"), ("delete", f"{page.pk}/"),
            ):
                resp = getattr(self.client, method)(self.pages_url(suffix), {}, format="json")
                self.assertEqual(resp.status_code, 404, (user, method, suffix))
                self.assertEqual(resp.json(), {"code": "not_found"})

    def test_foreign_page_id_is_404(self):
        foreign = Page.objects.create(event=self.km_event, slug="f", title_de="F")
        resp = self.as_user(self.member).patch(
            self.pages_url(f"{foreign.pk}/"), {"title_de": "X"}, format="json"
        )
        self.assertEqual(resp.status_code, 404)

    def test_read_only_member_cannot_write(self):
        page = self.make_page("a")
        Event.objects.filter(pk=self.event.pk).update(locked_by_admin=True)
        self.as_user(self.member)
        self.assertEqual(self.client.get(self.pages_url()).status_code, 200)
        for method, suffix, body in (
            ("post", "", {"slug": "n", "title_de": "N"}),
            ("patch", f"{page.pk}/", {"title_de": "N"}),
            ("delete", f"{page.pk}/", None),
            ("post", "order/", {"ids": [page.pk]}),
        ):
            resp = getattr(self.client, method)(self.pages_url(suffix), body, format="json")
            self.assertEqual(resp.status_code, 403, (method, suffix))
            self.assertEqual(resp.json(), {"code": "event_locked"})

    def test_copy_event_copies_pages_unpublished(self):
        self.make_page(
            "anreise", title_en="Arrival", body_de="<p>Hallo</p>", body_en="<p>Hi</p>",
            position=3, visibility="registered", is_published=True,
        )
        resp = self.as_user(self.hoi_admin).post(self.url(suffix="copy/"), format="json")
        self.assertEqual(resp.status_code, 201, resp.content)
        copied = Event.objects.get(pk=resp.json()["id"]).pages.get()
        self.assertEqual(
            (copied.slug, copied.title_de, copied.title_en, copied.body_de, copied.body_en),
            ("anreise", "Anreise", "Arrival", "<p>Hallo</p>", "<p>Hi</p>"),
        )
        self.assertEqual((copied.position, copied.visibility), (3, "registered"))
        self.assertFalse(copied.is_published)
        self.assertTrue(self.event.pages.get().is_published)
