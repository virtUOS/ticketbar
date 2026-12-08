# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Rate limits of the anonymous public endpoints, per client IP (DRF throttling).

The client IP comes from DRF's ``get_ident``: with ``REST_FRAMEWORK["NUM_PROXIES"]``
it is taken from ``X-Forwarded-For``, otherwise from ``REMOTE_ADDR``. Only a
SHA-256 hash of it ends up in cache keys. The rate is read from the settings on
every request (not once at import like DRF's ``DEFAULT_THROTTLE_RATES``), so
tests can override it.
"""
import hashlib

from django.conf import settings
from rest_framework.throttling import SimpleRateThrottle


class _SettingRateThrottle(SimpleRateThrottle):
    setting = ""

    def get_rate(self):
        return getattr(settings, self.setting)

    def get_cache_key(self, request, view):
        ident = hashlib.sha256(self.get_ident(request).encode()).hexdigest()
        return self.cache_format % {"scope": self.scope, "ident": ident}


class PublicWriteThrottle(_SettingRateThrottle):
    """POSTs of the public API (``TICKETBAR_THROTTLE_WRITE``, e.g. "20/hour")."""

    scope = "public_write"
    setting = "TICKETBAR_THROTTLE_WRITE"


class PublicReadThrottle(_SettingRateThrottle):
    """GETs of the public API (``TICKETBAR_THROTTLE_READ``, looser)."""

    scope = "public_read"
    setting = "TICKETBAR_THROTTLE_READ"


class UniLoginPollThrottle(_SettingRateThrottle):
    """Polling for a university-login result (``TICKETBAR_THROTTLE_POLL``).

    Separate from ``PublicWriteThrottle``: one login polls up to 150 times,
    which must neither exhaust nor share the budget of the registration POST.
    """

    scope = "uni_login_poll"
    setting = "TICKETBAR_THROTTLE_POLL"


class TranslateThrottle(_SettingRateThrottle):
    """Machine-translation drafts per signed-in account (``TICKETBAR_THROTTLE_TRANSLATE``).

    Keyed by the user id, not the IP: editors behind one proxy share an IP,
    and every request here is authenticated anyway.
    """

    scope = "translate"
    setting = "TICKETBAR_THROTTLE_TRANSLATE"

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": request.user.pk}
