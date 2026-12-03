# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from django.core import mail
from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings

from mailing.models import SentMail


class MailSamplesTests(TestCase):
    @override_settings(DEBUG=True)
    def test_mail_samples_sends_all_kinds(self):
        call_command("mail_samples")
        self.assertEqual(len(mail.outbox), 18)
        for message in mail.outbox:
            self.assertTrue(message.subject.startswith("[Muster] "), message.subject)
            self.assertEqual(message.to, ["sample@example.org"])
            self.assertEqual(len(message.alternatives), 1)
            content, mimetype = message.alternatives[0]
            self.assertEqual(mimetype, "multipart/related", message.subject)
            self.assertIn("text/html", [p.get_content_type() for p in content.walk()])
        self.assertEqual(SentMail.objects.count(), 0)

    @override_settings(DEBUG=True)
    def test_samples_attach_ics_when_text_says_so_and_use_real_labels(self):
        call_command("mail_samples")
        confirmed = [m for m in mail.outbox if "bestätigt" in m.subject.lower()]
        self.assertTrue(confirmed)
        for message in confirmed:
            self.assertEqual(
                [a.get_filename() for a in message.attachments], ["event.ics"], message.subject
            )
        organizer = [m for m in mail.outbox if "Einladung: " in m.subject and "ticketBAR" in m.subject]
        self.assertEqual(len(organizer), 1)
        self.assertNotIn("Member", organizer[0].body)

    @override_settings(DEBUG=True)
    def test_mail_samples_options(self):
        call_command("mail_samples", "--to", "x@example.org", "--lang", "en")
        self.assertEqual(len(mail.outbox), 18)
        self.assertEqual(mail.outbox[0].to, ["x@example.org"])

    @override_settings(DEBUG=False)
    def test_mail_samples_refuses_without_debug(self):
        with self.assertRaises(CommandError):
            call_command("mail_samples")
        self.assertEqual(len(mail.outbox), 0)
