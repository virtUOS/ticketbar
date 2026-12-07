# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

import csv
import io
from datetime import datetime
from zoneinfo import ZoneInfo

from django.utils import timezone
from openpyxl import load_workbook

from events.models import Event, Question, TeamMember
from events.testing import make_event, make_organizer, make_quota
from manage import exports
from manage.tests.base import ManageTestCase
from manage.tests.test_registrations import add_registration
from registrations.engine.status import (
    CANCELLED,
    CONFIRMED,
    PENDING,
    REJECTED,
    WAITLISTED,
)

BASE = "/api/manage/events/"
BERLIN = ZoneInfo("Europe/Berlin")


class ExportTests(ManageTestCase):
    def setUp(self):
        self.org = make_organizer()
        self.event = make_event(
            self.org, title="Sommerfest", slug="sommerfest", require_email_verification=True
        )
        self.quota = self.event.quotas.get()
        self.user = self.make_user(username="mia", language="de")
        TeamMember.objects.create(event=self.event, user=self.user)
        self.q_food = Question.objects.create(
            event=self.event, label_de="Essen", label_en="Food",
            kind=Question.Kind.MULTI, options=["Veggie", "Fleisch"],
        )
        self.q_bus = Question.objects.create(
            event=self.event, label_de="Bus", label_en="Bus", kind=Question.Kind.BOOL,
            position=1,
        )
        self.url = f"{BASE}{self.event.pk}/export"

    def at(self, hour):
        return datetime(2026, 11, 20, hour, 5, tzinfo=BERLIN)

    def test_rows_order_columns_and_labels(self):
        vip = make_quota(self.event, name="VIP")
        add_registration(self.event, self.quota, CANCELLED, name="Zoe", created_at=self.at(8))
        add_registration(self.event, vip, WAITLISTED, name="Wolf", created_at=self.at(9))
        add_registration(
            self.event, self.quota, CONFIRMED, title="Dr.", name="Jörg Übel", companions=1,
            created_at=self.at(12),
            answers={str(self.q_food.pk): ["Veggie", "Fleisch"], str(self.q_bus.pk): True},
        )
        add_registration(self.event, self.quota, PENDING, name="Pia", created_at=self.at(10),
                         verified=False)
        add_registration(self.event, self.quota, REJECTED, name="Rita", created_at=self.at(7))
        add_registration(self.event, self.quota, CONFIRMED, name="Anna", created_at=self.at(11),
                         answers={str(self.q_bus.pk): False})
        header, rows = exports.rows(self.event, "de")
        self.assertEqual(
            header,
            ["Titel", "Vorname", "Nachname", "E-Mail", "Status", "Zusage", "Kontingent",
             "Begleitungen",
             "Namen der Begleitungen", "Essen", "Bus", "Angemeldet am", "Mail bestätigt"],
        )
        self.assertEqual(
            [r[2] for r in rows], ["Anna", "Übel", "Pia", "Wolf", "Rita", "Zoe"]
        )
        joerg = rows[1]
        self.assertEqual(joerg[:3], ["Dr.", "Jörg", "Übel"])
        self.assertEqual(joerg[4:8], ["Bestätigt", "", "Allgemein", "1"])
        self.assertEqual(joerg[9:], ["Veggie, Fleisch", "Ja", "2026-11-20 12:05", "Ja"])
        self.assertEqual(rows[0][9:11], ["", "Nein"])
        self.assertEqual(rows[2][4], "Mail unbestätigt")
        self.assertEqual(rows[2][-1], "Nein")
        self.assertEqual(rows[3][4:7], ["Nachrückerliste (Platz 1)", "", "VIP"])
        self.assertEqual([r[4] for r in rows[4:]], ["Abgelehnt", "Abgesagt"])
        header_en, rows_en = exports.rows(self.event, "en")
        self.assertEqual(
            header_en[:5] + header_en[9:10],
            ["Title", "First name", "Last name", "Email", "Status", "Food"],
        )
        self.assertNotIn("Name", header_en)
        self.assertEqual(rows_en[1][4], "Confirmed")
        self.assertEqual(rows_en[1][10], "Yes")

    def test_attendance_column(self):
        from registrations.models import Registration

        done = add_registration(self.event, self.quota, CONFIRMED, name="A", created_at=self.at(8))
        open_ = add_registration(self.event, self.quota, CONFIRMED, name="B", created_at=self.at(9))
        none = add_registration(self.event, self.quota, CONFIRMED, name="C", created_at=self.at(10))
        gone = add_registration(self.event, self.quota, CANCELLED, name="D", created_at=self.at(11))
        moment = datetime(2026, 12, 1, 14, 30, tzinfo=BERLIN)
        Registration.objects.filter(pk__in=[done.pk, gone.pk]).update(
            attendance_due_at=moment, attendance_confirmed_at=moment
        )
        Registration.objects.filter(pk=open_.pk).update(attendance_due_at=moment)
        header, rows = exports.rows(self.event, "de")
        self.assertEqual(header[5], "Zusage")
        self.assertEqual([r[5] for r in rows], ["zugesagt 2026-12-01 14:30", "offen bis 2026-12-01 14:30", "", ""])
        header, rows = exports.rows(self.event, "en")
        self.assertEqual(header[5], "Attendance")
        self.assertEqual(
            [r[5] for r in rows],
            ["confirmed 2026-12-01 14:30", "open until 2026-12-01 14:30", "", ""],
        )
        del none

    def test_safe_cell(self):
        for raw in ("=1+1", "+49 541", "-x", "@SUM(A1)", "\t=1+1", "\r=1+1", "|cmd"):
            self.assertEqual(exports.safe_cell(raw), "'" + raw)
        self.assertEqual(exports.safe_cell("Anna"), "Anna")
        self.assertEqual(exports.safe_cell(3), "3")
        self.assertEqual(exports.safe_cell(""), "")

    def test_export_csv_bom_semicolon_umlauts(self):
        add_registration(self.event, self.quota, CONFIRMED, name="Jörg; \"Übel\"",
                         created_at=self.at(12))
        res = self.as_user(self.user).get(f"{self.url}.csv")
        self.assertEqual(res.status_code, 200, res.content)
        self.assertEqual(res["Content-Type"], "text/csv; charset=utf-8")
        today = timezone.localdate().isoformat()
        self.assertEqual(
            res["Content-Disposition"],
            f'attachment; filename="sommerfest-teilnehmende-{today}.csv"',
        )
        body = res.content
        self.assertTrue(body.startswith(b"\xef\xbb\xbf"))
        text = body.decode("utf-8-sig")
        self.assertIn("\r\n", text)
        parsed = list(csv.reader(io.StringIO(text, newline=""), delimiter=";"))
        self.assertEqual(parsed[0][:5], ["Titel", "Vorname", "Nachname", "E-Mail", "Status"])
        self.assertEqual(parsed[1][1:3], ["Jörg;", "\"Übel\""])
        self.assertEqual(parsed[1][4], "Bestätigt")
        en = self.as_user(self.user).get(f"{self.url}.csv", {"lang": "en"})
        self.assertIn("Confirmed", en.content.decode("utf-8-sig"))

    def test_export_neutralizes_formulas(self):
        Question.objects.filter(pk=self.q_bus.pk).update(label_de="=HYPERLINK(1)")
        add_registration(self.event, self.quota, CONFIRMED, name="=cmd|' /C calc'!A0",
                         email="ok@example.org")
        r = self.event.registrations.get()
        r.companion_names = "+Paul"
        r.save()
        header, rows = exports.rows(self.event, "de")
        self.assertEqual(header[10], "'=HYPERLINK(1)")
        self.assertEqual(rows[0][1], "'=cmd|' /C")
        self.assertEqual(rows[0][8], "'+Paul")
        res = self.as_user(self.user).get(f"{self.url}.xlsx")
        sheet = load_workbook(io.BytesIO(res.content)).active
        self.assertEqual(sheet["B2"].value, "'=cmd|' /C")
        self.assertEqual(sheet["B2"].data_type, "s")
        self.assertEqual(sheet["K1"].data_type, "s")

    def test_xlsx_control_characters_cannot_uncover_formula(self):
        data = exports.to_xlsx(["\x07=A1"], [["\x01+1"]])
        sheet = load_workbook(io.BytesIO(data)).active
        self.assertEqual((sheet["A1"].value, sheet["A2"].value), ("'=A1", "'+1"))

    def test_export_xlsx_opens(self):
        add_registration(self.event, self.quota, CONFIRMED, name="Jörg\x07Übel")
        res = self.as_user(self.user).get(f"{self.url}.xlsx")
        self.assertEqual(res.status_code, 200, res.content)
        self.assertEqual(
            res["Content-Type"],
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        self.assertTrue(res["Content-Disposition"].endswith('.xlsx"'))
        sheet = load_workbook(io.BytesIO(res.content)).active
        rows = list(sheet.iter_rows(values_only=True))
        self.assertEqual(rows[0][:8], ("Titel", "Vorname", "Nachname", "E-Mail", "Status",
                                       "Zusage", "Kontingent", "Begleitungen"))
        self.assertTrue(sheet["A1"].font.bold)
        self.assertEqual(rows[1][2], "JörgÜbel")

    def test_export_404_for_foreign_event(self):
        stranger = self.make_user(username="x")
        for ext in ("csv", "xlsx"):
            self.assertEqual(self.as_user(stranger).get(f"{self.url}.{ext}").status_code, 404)
        other = make_event(self.org)
        self.assertEqual(
            self.as_user(self.user).get(f"{BASE}{other.pk}/export.csv").status_code, 404
        )

    def test_export_allowed_on_locked_and_cancelled(self):
        Event.objects.filter(pk=self.event.pk).update(
            locked_by_admin=True, status=Event.Status.CANCELLED
        )
        self.assertEqual(self.as_user(self.user).get(f"{self.url}.csv").status_code, 200)
