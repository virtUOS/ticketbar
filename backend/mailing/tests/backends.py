# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Mail backends for tests."""
from smtplib import SMTPException

from django.core.mail.backends.locmem import EmailBackend


class FailOnceBackend(EmailBackend):
    """Raises on the first send after reset(), then behaves like locmem."""

    failed = False

    @classmethod
    def reset(cls):
        cls.failed = False

    def send_messages(self, messages):
        if not type(self).failed:
            type(self).failed = True
            raise SMTPException("simulated outage")
        return super().send_messages(messages)
