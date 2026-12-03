# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

import re
from unittest import mock

from django.test import SimpleTestCase
from django.utils import translation

from mailing.blocks import (
    Button,
    Greeting,
    Mail,
    Paragraph,
    Section,
    TeamText,
    Ticket,
)
from mailing.render import render_both, render_html, render_text

XSS = "<script>alert(1)</script>"


class RenderTests(SimpleTestCase):
    def test_text_sections_and_buttons(self):
        mail = Mail(
            [
                Greeting("Hallo A,"),
                Section(
                    "Kommen Sie?",
                    "Bitte bis X.",
                    [Button("Ich komme", "https://x/a?attend=1", True, "✓")],
                ),
            ]
        )
        text = render_text(mail)
        self.assertIn("Kommen Sie?\nBitte bis X.\n✓ Ich komme: https://x/a?attend=1", text)
        self.assertTrue(text.endswith("\n"))
        self.assertFalse(text.endswith("\n\n"))
        self.assertNotIn("\n\n\n", text)

    def test_text_ticket_single_and_multi_day(self):
        with translation.override("en"):
            single = render_text(
                Mail([Ticket("Confirmed", "ok", "Workshop", ["Thu 10:00 – 12:00"])])
            )
            multi = render_text(
                Mail(
                    [
                        Ticket(
                            "Confirmed",
                            "ok",
                            "Workshop",
                            ["Thu 10:00 – 12:00", "Fri 10:00 – 12:00"],
                            location="Room 1",
                            code="ABC",
                        )
                    ]
                )
            )
        self.assertIn("When: Thu 10:00 – 12:00", single)
        self.assertNotIn("Dates:", single)
        self.assertNotIn("Where:", single)
        self.assertIn("Status: Confirmed", single)
        self.assertIn("Dates:", multi)
        self.assertIn("Thu 10:00 – 12:00", multi)
        self.assertIn("Fri 10:00 – 12:00", multi)
        self.assertNotIn("When:", multi)
        self.assertIn("Where: Room 1", multi)
        self.assertIn("Your invitation code: ABC", multi)

    def test_html_escapes_data(self):
        mail = Mail(
            [
                Ticket(XSS, "ok", XSS, [XSS], location=XSS),
                Paragraph(XSS),
                Section(XSS, XSS, [Button(XSS, "https://x/y", True)]),
            ]
        )
        html = render_html(mail)
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;", html)

    def test_team_text_linkifies_only_http(self):
        html = render_html(
            Mail(
                [
                    TeamText(
                        "Siehe https://a.de/x?y=1&z=2\n<b>x</b> javascript:alert(1)"
                    )
                ]
            )
        )
        self.assertIn('<a href="https://a.de/x?y=1&amp;z=2"', html)
        self.assertIn("<br>", html)
        self.assertIn("&lt;b&gt;", html)
        self.assertNotIn('href="javascript:', html)

    def test_html_has_buttons_wordmark_preheader(self):
        mail = Mail(
            [
                Section(
                    "Kommen Sie?",
                    "Bitte.",
                    [Button("Ich komme", "https://x/a?attend=1&b=2", True, "✓")],
                )
            ],
            preheader="Vorschautext",
        )
        html = render_html(mail)
        self.assertIn('href="https://x/a?attend=1&amp;b=2"', html)
        self.assertIn("ticketBAR", html)
        self.assertNotIn("<img", html)
        self.assertIn("Vorschautext", html)
        self.assertIn("color-scheme", html)
        self.assertNotIn('src="http', html)

    def test_render_both_falls_back_to_text_only(self):
        mail = Mail([Paragraph("Hallo")])
        with (
            mock.patch("mailing.render.render_html", side_effect=RuntimeError("x")),
            self.assertLogs("mailing.render", "ERROR"),
        ):
            text, html = render_both(mail)
        self.assertEqual(text, "Hallo\n")
        self.assertEqual(html, "")

    def test_ticket_stub_hidden_in_outlook(self):
        html = render_html(
            Mail([Ticket("Confirmed", "ok", "Workshop", ["Thu 10:00 – 12:00"])])
        )
        start = html.index("<!--[if !mso]><!-->")
        end = html.index("<!--<![endif]-->")
        self.assertIn("TICKET", html[start:end])
        self.assertEqual(html.count("TICKET"), 1)

    def test_primary_button_has_bgcolor_cell(self):
        html = render_html(
            Mail(
                [
                    Section(
                        "H",
                        "",
                        [Button("Ja", "https://x/a", True), Button("Nein", "https://x/b")],
                    )
                ]
            )
        )
        self.assertRegex(html, r'<td bgcolor="#ad1034"[^>]*><a href="https://x/a"')
        self.assertRegex(html, r'<td bgcolor="#ffffff"[^>]*><a href="https://x/b"')

    def test_buttons_each_in_own_table_so_they_wrap(self):
        buttons = [Button(f"Option {i}", f"https://x/{i}", i == 0) for i in range(6)]
        html = render_html(Mail([Section("H", "", buttons)]))
        tables = re.findall(r"<table[^>]*>(?:(?!</table>).)*</table>", html, re.DOTALL)
        with_bg = [t for t in tables if "<td bgcolor=" in t]
        self.assertEqual(len(with_bg), 6)
        for t in with_bg:
            self.assertEqual(t.count("<td bgcolor="), 1)


class LinkifyTests(SimpleTestCase):
    def hrefs(self, text):
        html = render_html(Mail([TeamText(text)]))
        return re.findall(r'<a href="([^"]*)" style="color:#ad1034">([^<]*)</a>', html)

    def test_trailing_punctuation_and_quotes_are_excluded(self):
        cases = {
            "Siehe (https://ex.org/x).": "https://ex.org/x",
            "Siehe https://ex.org/x.": "https://ex.org/x",
            "Siehe \u201ehttps://ex.org/a\u201c.": "https://ex.org/a",
            'Siehe "https://ex.org/a".': "https://ex.org/a",
            "Siehe <https://ex.org/a>": "https://ex.org/a",
            "Siehe https://ex.org/a, dann": "https://ex.org/a",
            "Siehe https://ex.org/Foo_(bar)": "https://ex.org/Foo_(bar)",
        }
        for text, url in cases.items():
            with self.subTest(text=text):
                self.assertEqual(self.hrefs(text), [(url, url)])

    def test_ampersand_is_escaped_once(self):
        self.assertEqual(
            self.hrefs("https://ex.org/a?x=1&y=2"),
            [("https://ex.org/a?x=1&amp;y=2", "https://ex.org/a?x=1&amp;y=2")],
        )

    def test_javascript_is_not_linked_and_text_is_escaped(self):
        html = render_html(Mail([TeamText("javascript:alert(1) <b>x</b>")]))
        self.assertNotIn("<a href", html)
        self.assertIn("&lt;b&gt;x&lt;/b&gt;", html)

    def test_outlook_ghost_table_and_font_style(self):
        html = render_html(Mail([Paragraph("Hallo")]))
        self.assertIn(
            '<!--[if mso]><table role="presentation" width="600"', html
        )
        self.assertIn("<!--[if mso]></td></tr></table><![endif]-->", html)
        self.assertIn("<!--[if mso]><style>table,td,p,a,div,span{font-family:", html)

    def test_button_cell_has_mso_padding(self):
        html = render_html(Mail([Section("H", "", [Button("Ja", "https://x/a", True)])]))
        self.assertIn("mso-padding-alt:9px 16px", html)

    def test_preheader_is_padded(self):
        html = render_html(Mail([Paragraph("Hi")], preheader="Vorschau"))
        self.assertIn("Vorschau&zwnj;&nbsp;&zwnj;&nbsp;", html)

    def test_invite_code_is_bold_monospace(self):
        html = render_html(
            Mail([Ticket("Invited", "info", "W", ["Thu"], code="ABC123")])
        )
        self.assertRegex(html, r"font-family:Consolas,Menlo,monospace[^>]*font-weight:700[^>]*>[^<]*ABC123")
