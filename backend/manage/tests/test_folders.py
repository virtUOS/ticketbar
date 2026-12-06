# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from manage.tests.test_organizers import OrganizerSetup
from organizers.models import OrganizerFolder

URL = "/api/manage/folders/"


def folder(name, parent=None, slug=None):
    return OrganizerFolder.objects.create(name=name, slug=slug or name.lower(), parent=parent)


class FolderTests(OrganizerSetup):
    def test_list_includes_empty_folders_with_counts(self):
        uni = folder("Uni")
        sub = folder("Fakultät", uni)
        empty = folder("Aaa")
        self.hoi.folder = uni
        self.hoi.save()
        self.km.folder = uni
        self.km.save()
        resp = self.as_user(self.hoi_admin).get(URL)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(
            resp.json(),
            [
                {"id": empty.pk, "name": "Aaa", "slug": "aaa", "parent": None,
                 "children_count": 0, "organizers_count": 0},
                {"id": sub.pk, "name": "Fakultät", "slug": "fakultät", "parent": uni.pk,
                 "children_count": 0, "organizers_count": 0},
                {"id": uni.pk, "name": "Uni", "slug": "uni", "parent": None,
                 "children_count": 1, "organizers_count": 2},
            ],
        )
        self.assertEqual(self.as_user(self.nobody).get(URL).status_code, 403)

    def test_create_requires_system_admin(self):
        resp = self.as_user(self.hoi_admin).post(URL, {"name": "Uni", "slug": "uni"}, format="json")
        self.assertEqual(resp.status_code, 403)
        resp = self.as_user(self.sysadmin).post(URL, {"name": "Uni", "slug": "uni"}, format="json")
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertEqual(resp.json()["parent"], None)
        self.assertEqual(resp.json()["children_count"], 0)

    def test_create_under_level_three_rejected(self):
        a = folder("A")
        b = folder("B", a)
        c = folder("C", b)
        resp = self.as_user(self.sysadmin).post(
            URL, {"name": "D", "slug": "d", "parent": c.pk}, format="json"
        )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(
            resp.json(), {"code": "invalid", "fields": {"parent": ["folder_too_deep"]}}
        )
        resp = self.as_user(self.sysadmin).post(
            URL, {"name": "D", "slug": "d", "parent": b.pk}, format="json"
        )
        self.assertEqual(resp.status_code, 201, resp.content)

    def test_move_into_own_subtree_rejected(self):
        a = folder("A")
        b = folder("B", a)
        client = self.as_user(self.sysadmin)
        resp = client.patch(f"{URL}{a.pk}/", {"parent": b.pk}, format="json")
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["fields"], {"parent": ["folder_cycle"]})
        resp = client.patch(f"{URL}{a.pk}/", {"parent": a.pk}, format="json")
        self.assertEqual(resp.json()["fields"], {"parent": ["folder_cycle"]})

    def test_slug_can_be_changed(self):
        a = folder("A")
        resp = self.as_user(self.sysadmin).patch(f"{URL}{a.pk}/", {"slug": "neu"}, format="json")
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.json()["slug"], "neu")
        a.refresh_from_db()
        self.assertEqual(a.slug, "neu")
        self.assertEqual(
            self.as_user(self.hoi_admin).patch(f"{URL}{a.pk}/", {"slug": "x"}, format="json").status_code,
            403,
        )

    def test_delete_non_empty_is_409(self):
        a = folder("A")
        folder("B", a)
        client = self.as_user(self.sysadmin)
        resp = client.delete(f"{URL}{a.pk}/")
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.json(), {"code": "folder_not_empty"})
        d = folder("D")
        self.hoi.folder = d
        self.hoi.save()
        resp = client.delete(f"{URL}{d.pk}/")
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.json()["code"], "folder_not_empty")
        self.assertTrue(OrganizerFolder.objects.filter(pk=d.pk).exists())

    def test_delete_empty(self):
        a = folder("A")
        self.assertEqual(self.as_user(self.hoi_admin).delete(f"{URL}{a.pk}/").status_code, 403)
        resp = self.as_user(self.sysadmin).delete(f"{URL}{a.pk}/")
        self.assertEqual(resp.status_code, 204)
        self.assertFalse(OrganizerFolder.objects.filter(pk=a.pk).exists())

    def test_unknown_pk_is_404(self):
        client = self.as_user(self.sysadmin)
        self.assertEqual(client.patch(f"{URL}99999/", {"name": "x"}, format="json").status_code, 404)
        self.assertEqual(client.delete(f"{URL}99999/").status_code, 404)

    def test_org_admin_cannot_change_or_delete(self):
        a = folder("A")
        client = self.as_user(self.hoi_admin)
        self.assertEqual(client.patch(f"{URL}{a.pk}/", {"name": "x"}, format="json").status_code, 403)
        self.assertEqual(client.delete(f"{URL}{a.pk}/").status_code, 403)
        self.assertTrue(OrganizerFolder.objects.filter(pk=a.pk).exists())

    def test_move_subtree_under_level_two_rejected(self):
        a = folder("A")
        b = folder("B", a)
        x = folder("X")
        folder("Y", x)
        client = self.as_user(self.sysadmin)
        resp = client.patch(f"{URL}{x.pk}/", {"parent": b.pk}, format="json")
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["fields"], {"parent": ["folder_too_deep"]})
        x.refresh_from_db()
        self.assertIsNone(x.parent)
