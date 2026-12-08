# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

import hashlib
from datetime import timedelta
from unittest import mock
from urllib.parse import parse_qs, urlparse

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import SuspiciousOperation
from django.test import TestCase, override_settings
from django.utils.timezone import now
from rest_framework.test import APIClient

from events.testing import make_event, make_quota
from participants.models import UniProof
from participants.oidc import fetch_claims
from participants.proofs import ProofError, claim, find, purge_expired, store_login

NOW = now()
PAIRING = "p" * 32
CLAIMS = {"sub": "s1", "email": "A@Uni.de", "given_name": "Ada", "family_name": "L"}
OIDC = {
    "OIDC_OP_AUTHORIZATION_ENDPOINT": "https://idp.example/auth",
    "OIDC_RP_CLIENT_ID": "ticketbar",
    "OIDC_USE_PKCE": False,
}
START = "/oidc/participant/start/"
CALLBACK = "/oidc/participant/callback/"


def code_of(fn):
    try:
        fn()
    except ProofError as exc:
        return exc.code
    return None


class ProofTests(TestCase):
    def test_store_and_claim_once(self):
        store_login(PAIRING, CLAIMS, NOW)
        key, proof = claim(PAIRING, NOW)
        self.assertEqual(proof.email, "a@uni.de")
        self.assertEqual((proof.first_name, proof.last_name), ("Ada", "L"))
        self.assertEqual(code_of(lambda: claim(PAIRING, NOW)), "not_found")
        self.assertEqual(find(key, NOW + timedelta(minutes=29)).pk, proof.pk)
        self.assertEqual(code_of(lambda: find(key, NOW + timedelta(minutes=31))), "proof_expired")
        self.assertEqual(code_of(lambda: find("wrong", NOW)), "proof_expired")

    def test_only_hashes_are_stored(self):
        store_login(PAIRING, CLAIMS, NOW)
        row = UniProof.objects.get()
        self.assertEqual(row.pairing_hash, hashlib.sha256(PAIRING.encode()).hexdigest())
        key, _ = claim(PAIRING, NOW)
        row.refresh_from_db()
        self.assertIsNone(row.pairing_hash)
        self.assertEqual(row.key_hash, hashlib.sha256(key.encode()).hexdigest())
        self.assertEqual(row.expires_at, NOW + timedelta(minutes=30))

    def test_claim_pending_and_no_email(self):
        self.assertEqual(code_of(lambda: claim(PAIRING, NOW)), "not_found")
        proof = store_login(PAIRING, {"sub": "s1", "given_name": "Ada"}, NOW)
        self.assertEqual(proof.error, "no_email")
        self.assertEqual(code_of(lambda: claim(PAIRING, NOW)), "proof_no_email")

    def test_claim_expired(self):
        store_login(PAIRING, CLAIMS, NOW)
        self.assertEqual(
            code_of(lambda: claim(PAIRING, NOW + timedelta(minutes=31))), "proof_expired"
        )

    def test_odd_claim_values(self):
        for claims in (
            {"email": ["a@uni.de"]},
            {"email": "not an address"},
            {"email": "a@uni.de", "given_name": ["x"], "family_name": 3},
        ):
            UniProof.objects.all().delete()
            proof = store_login(PAIRING, claims, NOW)
            if "given_name" in claims:
                self.assertEqual((proof.email, proof.first_name, proof.last_name), ("a@uni.de", "", ""))
            else:
                self.assertEqual(proof.error, "no_email")

    def test_long_names_are_cut(self):
        proof = store_login(PAIRING, {**CLAIMS, "given_name": "x" * 100}, NOW)
        proof.refresh_from_db()
        self.assertEqual(proof.first_name, "x" * 70)

    def test_login_again_replaces_unclaimed(self):
        store_login(PAIRING, CLAIMS, NOW)
        store_login(PAIRING, {**CLAIMS, "email": "b@uni.de"}, NOW)
        self.assertEqual(UniProof.objects.count(), 1)
        self.assertEqual(claim(PAIRING, NOW)[1].email, "b@uni.de")

    def test_purge_expired(self):
        store_login(PAIRING, CLAIMS, NOW - timedelta(hours=1))
        store_login("q" * 32, CLAIMS, NOW)
        self.assertEqual(purge_expired(NOW), 1)
        self.assertEqual(UniProof.objects.count(), 1)


@override_settings(**OIDC)
class StartTests(TestCase):
    def start(self, pairing=PAIRING, site="same-origin", method="get", client=None, **extra):
        if site is not None:
            extra["HTTP_SEC_FETCH_SITE"] = site
        client = client or self.client
        return getattr(client, method)(START + f"?pairing={pairing}&lang=en", **extra)

    def assertIdpRedirect(self, response, prompt):
        self.assertEqual(response.status_code, 302)
        url = urlparse(response["Location"])
        self.assertEqual(f"{url.scheme}://{url.netloc}{url.path}", "https://idp.example/auth")
        query = parse_qs(url.query)
        self.assertEqual(query["redirect_uri"], ["http://testserver" + CALLBACK])
        self.assertEqual(query.get("prompt"), prompt)
        state = query["state"][0]
        self.assertIn(state, self.client.session["oidc_states"])
        return query

    def test_start_rejects_bad_pairing(self):
        for bad in ("short", "x" * 129, "a" * 20 + "!", ""):
            self.assertEqual(self.start(pairing=bad).status_code, 400, bad)
        self.assertNotIn("oidc_states", self.client.session)

    def test_same_origin_starts_silently(self):
        query = self.assertIdpRedirect(self.start(), ["none"])
        self.assertEqual(query["ui_locales"], ["en"])
        login = self.client.session["participant_login"]
        self.assertEqual((login["pairing"], login["silent"]), (PAIRING, True))

    def test_start_cross_site_needs_click(self):
        for site in ("cross-site", "none", None, "same-site"):
            response = self.start(site=site)
            self.assertEqual(response.status_code, 200, site)
            self.assertContains(response, "csrfmiddlewaretoken")
            self.assertEqual(response["X-Frame-Options"], "DENY")
            self.assertNotIn("oidc_states", self.client.session)
            self.assertNotIn("participant_login", self.client.session)
        client = self.client_class(enforce_csrf_checks=True)
        page = self.start(site="cross-site", client=client)
        token = page.context["csrf_token"]
        refused = client.post(START + f"?pairing={PAIRING}&lang=en", {"pairing": PAIRING})
        self.assertEqual(refused.status_code, 403)
        response = client.post(
            START + f"?pairing={PAIRING}&lang=en",
            {"pairing": PAIRING, "csrfmiddlewaretoken": token},
        )
        self.client = client
        self.assertIdpRedirect(response, ["none"])

    def test_confirm_page_speaks_german(self):
        response = self.client.get(START + f"?pairing={PAIRING}&lang=de")
        self.assertContains(response, "Mit Uni-Login bei ticketBAR anmelden?")
        self.assertContains(response, 'name="lang" value="de"')

    def test_cross_site_does_not_overwrite_running_login(self):
        self.start()
        self.start(pairing="z" * 32, site="cross-site")
        self.assertEqual(self.client.session["participant_login"]["pairing"], PAIRING)

    @override_settings(DEBUG=True)
    def test_same_site_is_enough_in_debug(self):
        self.assertIdpRedirect(self.start(site="same-site"), ["none"])


BACKEND = "basicbar_auth.oidc.OIDCBackend"


@override_settings(
    **OIDC,
    OIDC_OP_TOKEN_ENDPOINT="https://idp.example/token",
    OIDC_OP_USER_ENDPOINT="https://idp.example/userinfo",
    OIDC_OP_JWKS_ENDPOINT="https://idp.example/jwks",
    OIDC_RP_CLIENT_SECRET="secret",
)
class FetchClaimsTests(TestCase):
    def run_fetch(self, userinfo=None, token=None, code_verifier=None):
        token = token or {"id_token": "idt", "access_token": "at"}
        userinfo = userinfo or {"sub": "s1", "email": "a@uni.de"}
        with (
            mock.patch(f"{BACKEND}.get_token", return_value=token) as get_token,
            mock.patch(f"{BACKEND}.verify_token", return_value={"sub": "s1"}) as verify,
            mock.patch(f"{BACKEND}.get_userinfo", return_value=userinfo) as get_userinfo,
            mock.patch(f"{BACKEND}.store_tokens") as store_tokens,
            mock.patch(f"{BACKEND}.verify_claims") as verify_claims,
            mock.patch(f"{BACKEND}.get_or_create_user") as get_or_create,
        ):
            try:
                return fetch_claims(
                    None, code="c", nonce="n", code_verifier=code_verifier,
                    redirect_uri="https://t.example/cb",
                )
            finally:
                self.calls = {
                    "get_token": get_token, "verify": verify, "get_userinfo": get_userinfo,
                }
                store_tokens.assert_not_called()
                verify_claims.assert_not_called()
                get_or_create.assert_not_called()

    def test_exchanges_code_and_returns_userinfo(self):
        claims = self.run_fetch()
        self.assertEqual(claims, {"sub": "s1", "email": "a@uni.de"})
        payload = self.calls["get_token"].call_args.args[0]
        self.assertEqual(
            payload,
            {
                "client_id": "ticketbar", "client_secret": "secret",
                "grant_type": "authorization_code", "code": "c",
                "redirect_uri": "https://t.example/cb",
            },
        )
        self.calls["verify"].assert_called_once_with("idt", nonce="n")
        self.calls["get_userinfo"].assert_called_once_with("at", "idt", {"sub": "s1"})
        self.assertEqual(get_user_model().objects.count(), 0)

    def test_sends_code_verifier_when_given(self):
        self.run_fetch(code_verifier="v" * 43)
        self.assertEqual(self.calls["get_token"].call_args.args[0]["code_verifier"], "v" * 43)

    def test_refuses_inconsistent_answers(self):
        with self.assertRaises(SuspiciousOperation):
            self.run_fetch(userinfo={"sub": "other", "email": "a@uni.de"})
        with self.assertRaises(SuspiciousOperation):
            self.run_fetch(token={"access_token": "at"})
        self.calls["verify"].assert_not_called()


@override_settings(**OIDC)
class CallbackTests(TestCase):
    def prepare(self, silent=False):
        session = self.client.session
        session["participant_login"] = {"pairing": PAIRING, "silent": silent, "lang": "de"}
        session["oidc_states"] = {"s": {"nonce": "n", "code_verifier": None, "added_on": 0}}
        session.save()

    @mock.patch("participants.views.fetch_claims", return_value=CLAIMS)
    def test_callback_creates_no_user(self, fetch):
        self.prepare()
        response = self.client.get(CALLBACK + "?code=c&state=s")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "ticketbar-uni-login")
        self.assertNotContains(response, "a@uni.de")
        self.assertNotContains(response, "A@Uni.de")
        self.assertEqual(get_user_model().objects.count(), 0)
        self.assertEqual(UniProof.objects.get().email, "a@uni.de")
        session = self.client.session
        self.assertNotIn("_auth_user_id", session)
        self.assertNotIn("oidc_id_token", session)
        self.assertNotIn("s", session["oidc_states"])
        self.assertNotIn("participant_login", session)
        kwargs = fetch.call_args.kwargs
        self.assertEqual(
            (kwargs["code"], kwargs["nonce"], kwargs["code_verifier"], kwargs["redirect_uri"]),
            ("c", "n", None, "http://testserver" + CALLBACK),
        )

    @override_settings(TICKETBAR_PUBLIC_BASE_URL="https://anmeldung.example.org/x")
    @mock.patch("participants.views.fetch_claims", return_value=CLAIMS)
    def test_message_goes_to_public_origin(self, fetch):
        self.prepare()
        response = self.client.get(CALLBACK + "?code=c&state=s")
        self.assertContains(response, '"https://anmeldung.example.org"')

    @mock.patch("participants.views.fetch_claims", return_value={"sub": "s1"})
    def test_callback_without_email(self, fetch):
        self.prepare()
        response = self.client.get(CALLBACK + "?code=c&state=s")
        self.assertEqual(response.context["result"], "no_email")
        self.assertEqual(UniProof.objects.get().error, "no_email")

    @mock.patch("participants.views.fetch_claims", return_value=CLAIMS)
    def test_callback_unknown_state(self, fetch):
        self.prepare()
        response = self.client.get(CALLBACK + "?code=c&state=other")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["result"], "aborted")
        self.assertFalse(UniProof.objects.exists())
        fetch.assert_not_called()

    @mock.patch("participants.views.fetch_claims", side_effect=Exception("token"))
    def test_callback_token_failure(self, fetch):
        self.prepare()
        with self.assertLogs("participants.views", "WARNING"):
            response = self.client.get(CALLBACK + "?code=c&state=s")
        self.assertEqual(response.context["result"], "aborted")
        self.assertFalse(UniProof.objects.exists())

    def test_silent_failure_retries_interactive(self):
        self.prepare(silent=True)
        response = self.client.get(CALLBACK + "?error=login_required&state=s")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], START)
        self.assertIs(self.client.session["participant_login"]["silent"], False)
        self.assertNotIn("s", self.client.session["oidc_states"])
        # The IdP redirect chain makes the retry cross-site: it still starts at once,
        # with the pairing from the session, without prompt=none.
        retry = self.client.get(START, HTTP_SEC_FETCH_SITE="cross-site")
        self.assertEqual(retry.status_code, 302)
        query = parse_qs(urlparse(retry["Location"]).query)
        self.assertNotIn("prompt", query)
        self.assertEqual(self.client.session["participant_login"]["pairing"], PAIRING)
        # Only once.
        again = self.client.get(START, HTTP_SEC_FETCH_SITE="cross-site")
        self.assertEqual(again.status_code, 400)

    def test_interactive_failure_aborts(self):
        self.prepare(silent=False)
        response = self.client.get(CALLBACK + "?error=access_denied&state=s")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["result"], "aborted")

    def test_silent_failure_needs_valid_state(self):
        self.prepare(silent=True)
        response = self.client.get(CALLBACK + "?error=login_required&state=other")
        self.assertEqual(response.status_code, 200)
        self.assertIs(self.client.session["participant_login"]["silent"], True)


@override_settings(TICKETBAR_THROTTLE_WRITE="60/hour", TICKETBAR_THROTTLE_READ="1000/hour")
class ClaimApiTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.client = APIClient(enforce_csrf_checks=True)
        self.ev = make_event(slug="sommerfest")
        self.url = "/api/public/events/sommerfest/uni-login/"

    def test_uni_login_claim_endpoint(self):
        make_quota(self.ev, name="Uni", uni_only=True)
        make_quota(
            self.ev, name="Beschäftigte", uni_only=True, uni_all_accounts=False,
            uni_claim_key="eduPersonAffiliation", uni_claim_values=["employee"],
        )
        make_quota(self.ev, name="Uni VIP", uni_only=True, access="code")
        response = self.client.post(self.url, {"pairing": PAIRING}, format="json")
        self.assertEqual((response.status_code, response.json()), (202, {"code": "proof_pending"}))
        store_login(PAIRING, {**CLAIMS, "eduPersonAffiliation": "student"}, now())
        response = self.client.post(self.url, {"pairing": PAIRING}, format="json")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(
            set(body), {"proof", "email", "first_name", "last_name", "expires_at", "quotas"}
        )
        self.assertEqual(body["email"], "a@uni.de")
        self.assertEqual(body["quotas"], [{"name": "Uni", "state": "open"}])
        self.assertNotIn("eduPersonAffiliation", str(body))
        self.assertEqual(find(body["proof"], now()).email, "a@uni.de")
        # The pairing is spent.
        again = self.client.post(self.url, {"pairing": PAIRING}, format="json")
        self.assertEqual(again.status_code, 202)

    def test_claim_errors(self):
        store_login(PAIRING, {"sub": "x"}, now())
        response = self.client.post(self.url, {"pairing": PAIRING}, format="json")
        self.assertEqual((response.status_code, response.json()), (400, {"code": "proof_no_email"}))
        store_login("q" * 32, CLAIMS, now() - timedelta(hours=1))
        response = self.client.post(self.url, {"pairing": "q" * 32}, format="json")
        self.assertEqual((response.status_code, response.json()), (400, {"code": "proof_expired"}))
        response = self.client.post(self.url, {"pairing": 5}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_unknown_event_keeps_pairing(self):
        store_login(PAIRING, CLAIMS, now())
        response = self.client.post(
            "/api/public/events/nope/uni-login/", {"pairing": PAIRING}, format="json"
        )
        self.assertEqual((response.status_code, response.json()), (404, {"code": "not_found"}))
        self.assertEqual(self.client.post(self.url, {"pairing": PAIRING}, format="json").status_code, 200)

    def test_claim_poll_has_own_throttle(self):
        for _ in range(61):
            response = self.client.post(self.url, {"pairing": PAIRING}, format="json")
            self.assertEqual(response.status_code, 202)
        response = self.client.post(
            "/api/public/events/sommerfest/registrations/",
            {"first_name": "A", "last_name": "B", "email": "a@x.de"},
            format="json",
        )
        self.assertEqual(response.status_code, 201)

    @override_settings(TICKETBAR_THROTTLE_POLL="2/hour")
    def test_poll_throttle_applies(self):
        codes = [
            self.client.post(self.url, {"pairing": PAIRING}, format="json").status_code
            for _ in range(3)
        ]
        self.assertEqual(codes, [202, 202, 429])
