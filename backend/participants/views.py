# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Login window of the participant login (popup opened by the public form).

``start`` sends the window to the identity provider, ``callback`` stores the
result as a ``UniProof`` under the form's pairing id. Neither view calls
``authenticate``/``login``: no ``User`` and no management session come into
being.

Protection against planted links: whoever knows a pairing id can claim the
proof stored under it. A silent (``prompt=none``) login from a link someone
else crafted would hand them the victim's proof, so ``start`` only proceeds at
once when the request comes from ticketBAR itself (``Sec-Fetch-Site``);
otherwise it asks first and continues on a CSRF-protected POST.
"""
import logging
from urllib.parse import urlsplit

from django.conf import settings
from django.http import HttpResponseBadRequest, HttpResponseRedirect
from django.shortcuts import render
from django.urls import reverse
from django.utils import timezone, translation
from django.views.generic import View
from mozilla_django_oidc.utils import absolutify, import_from_settings
from mozilla_django_oidc.views import OIDCAuthenticationRequestView

from participants.oidc import fetch_claims
from participants.proofs import store_login, valid_pairing

logger = logging.getLogger(__name__)

SESSION_KEY = "participant_login"
CALLBACK = "participant-oidc-callback"
START = "participant-oidc-start"
LANGUAGES = ("de", "en")
# Answers to a prompt=none request that mean "ask the person" (OIDC Core 3.1.2.6).
SILENT_FAILURES = {
    "login_required",
    "interaction_required",
    "consent_required",
    "account_selection_required",
}


def _language(value):
    return value if value in LANGUAGES else "de"


def _trusted_origin(request):
    """The window was opened by ticketBAR itself, not by a foreign page or link."""
    site = request.headers.get("Sec-Fetch-Site", "")
    # Dev: Vite and Django run on different ports of localhost (same-site).
    return site == "same-origin" or (settings.DEBUG and site == "same-site")


def _public_origin():
    parts = urlsplit(settings.TICKETBAR_PUBLIC_BASE_URL)
    return f"{parts.scheme}://{parts.netloc}"


def _done(request, result, lang):
    with translation.override(_language(lang)):
        return render(
            request,
            "participants/login_done.html",
            {"result": result, "target_origin": _public_origin()},
        )


class ParticipantLoginStartView(OIDCAuthenticationRequestView):
    """``/oidc/participant/start/?pairing=<id>&lang=de|en``."""

    http_method_names = ["get", "post"]

    @staticmethod
    def get_settings(attr, *args):
        if attr == "OIDC_AUTHENTICATION_CALLBACK_URL":
            return CALLBACK
        return import_from_settings(attr, *args)

    def get_extra_params(self, request):
        params = dict(super().get_extra_params(request))  # never mutate the setting
        login = request.session.get(SESSION_KEY) or {}
        if login.get("silent"):
            params["prompt"] = "none"
        params["ui_locales"] = _language(login.get("lang"))
        return params

    def get(self, request):
        login = request.session.get(SESSION_KEY)
        if login and login.get("retry") and "pairing" not in request.GET:
            # Second, interactive attempt after a failed silent one, set up by
            # the callback (once); the IdP redirect chain makes it cross-site.
            del login["retry"]
            request.session[SESSION_KEY] = login
            return super().get(request)
        pairing = request.GET.get("pairing", "")
        lang = _language(request.GET.get("lang"))
        if not valid_pairing(pairing):
            return HttpResponseBadRequest("invalid pairing")
        if not _trusted_origin(request):
            with translation.override(lang):
                return render(
                    request,
                    "participants/login_start.html",
                    {"pairing": pairing, "lang": lang},
                )
        return self._begin(request, pairing, lang)

    def post(self, request):
        # CsrfViewMiddleware has checked the token of the confirmation page.
        pairing = request.POST.get("pairing", "")
        if not valid_pairing(pairing):
            return HttpResponseBadRequest("invalid pairing")
        return self._begin(request, pairing, _language(request.POST.get("lang")))

    def _begin(self, request, pairing, lang):
        request.session[SESSION_KEY] = {"pairing": pairing, "silent": True, "lang": lang}
        return super().get(request)


class ParticipantLoginCallbackView(View):
    """``/oidc/participant/callback/``: called by the identity provider."""

    http_method_names = ["get"]

    def get(self, request):
        login = request.session.get(SESSION_KEY)
        lang = (login or {}).get("lang")
        entry = self._pop_state(request)
        if entry is None or not login:
            return _done(request, "aborted", lang)
        error = request.GET.get("error")
        if error and login.get("silent") and error in SILENT_FAILURES:
            login.update(silent=False, retry=True)
            request.session[SESSION_KEY] = login
            return HttpResponseRedirect(reverse(START))
        del request.session[SESSION_KEY]
        code = request.GET.get("code")
        if error or not code:
            return _done(request, "aborted", lang)
        try:
            claims = fetch_claims(
                request,
                code=code,
                nonce=entry.get("nonce"),
                code_verifier=entry.get("code_verifier"),
                redirect_uri=absolutify(request, reverse(CALLBACK)),
            )
        except Exception as exc:  # noqa: BLE001 — any failure aborts the login
            logger.warning("Participant login failed: %s", type(exc).__name__)
            return _done(request, "aborted", lang)
        proof = store_login(login["pairing"], claims, timezone.now())
        return _done(request, "no_email" if proof.error else "done", lang)

    @staticmethod
    def _pop_state(request):
        """The session entry of ``state``, removed so it cannot be replayed."""
        state = request.GET.get("state")
        states = request.session.get("oidc_states")
        if not state or not isinstance(states, dict) or state not in states:
            return None
        entry = states.pop(state)
        request.session.modified = True
        return entry if isinstance(entry, dict) else None

