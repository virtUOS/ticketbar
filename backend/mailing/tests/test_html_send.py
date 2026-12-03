# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from django.core import mail
from django.test import TestCase, override_settings

from mailing.models import SentMail
from mailing.send import retry_pending, send_once
from mailing.tests.backends import FailOnceBackend

ICS = {
    "filename": "event.ics",
    "content": "BEGIN:VCALENDAR\nEND:VCALENDAR\n",
    "mimetype": "text/calendar; method=PUBLISH; charset=UTF-8",
}
KW = {"to": "a@x.de", "subject": "S", "body": "B", "reply_to": "t@x.de"}


def types(message):
    return [p.get_content_type() for p in message.message().walk()]


class HtmlSendTests(TestCase):
    def test_html_mail_structure(self):
        row = send_once("k1", html="<p>x</p>", attachments=[ICS], **KW)
        self.assertEqual(row.body_html, "<p>x</p>")
        msg = mail.outbox[0].message()
        self.assertEqual(msg.get_content_type(), "multipart/mixed")
        got = types(mail.outbox[0])
        order = [
            "multipart/mixed",
            "multipart/alternative",
            "text/plain",
            "text/html",
            "text/calendar",
        ]
        self.assertEqual(got, order)
        (html,) = [p for p in msg.walk() if p.get_content_type() == "text/html"]
        self.assertEqual(html.get_content_charset(), "utf-8")
        self.assertNotIn("image/png", got)

    def test_html_without_attachments_has_no_mixed_level(self):
        send_once("k1", html="<p>x</p>", **KW)
        self.assertEqual(
            types(mail.outbox[0])[0], "multipart/alternative"
        )

    def test_text_only_without_html(self):
        row = send_once("k1", **KW)
        self.assertEqual(row.body_html, "")
        self.assertNotIn("text/html", types(mail.outbox[0]))

    @override_settings(EMAIL_BACKEND="mailing.tests.backends.FailOnceBackend")
    def test_legacy_row_without_html_is_retried_as_text(self):
        FailOnceBackend.reset()
        SentMail.objects.create(
            key="k2", recipient="a@x.de", subject="S", body_text="b"
        )
        with self.assertLogs("mailing.send", "WARNING"):
            self.assertEqual(retry_pending(), 0)
        self.assertEqual(retry_pending(), 1)
        self.assertEqual(types(mail.outbox[0]), ["text/plain"])

    @override_settings(EMAIL_BACKEND="mailing.tests.backends.FailOnceBackend")
    def test_retry_keeps_html(self):
        FailOnceBackend.reset()
        with self.assertLogs("mailing.send", "WARNING"):
            send_once("k4", html="<p>x</p>", **KW)
        self.assertEqual(len(mail.outbox), 0)
        self.assertEqual(retry_pending(), 1)
        self.assertIn("text/html", types(mail.outbox[0]))
