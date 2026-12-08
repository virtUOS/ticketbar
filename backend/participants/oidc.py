# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Token exchange for the participant login, without any Django user.

Reuses the building blocks of the management login's backend
(``basicbar_auth.oidc.OIDCBackend``: token request, ID-token signature and
nonce check, userinfo) but none of its user handling: no ``authenticate``, no
``filter_users_by_claims``/``create_user``, no ``store_tokens`` (which would
write the ID token into a session a manager may share). ``verify_claims`` is
skipped too: it rejects a missing e-mail, which ``store_login`` reports as
``proof_no_email`` instead.
"""
from basicbar_auth.oidc import OIDCBackend
from django.core.exceptions import SuspiciousOperation


def fetch_claims(
    request, *, code: str, nonce: str, code_verifier: str | None, redirect_uri: str
) -> dict:
    """Userinfo claims for an authorisation ``code`` (as the management stores them)."""
    backend = OIDCBackend()
    backend.request = request
    token_payload = {
        "client_id": backend.OIDC_RP_CLIENT_ID,
        "client_secret": backend.OIDC_RP_CLIENT_SECRET,
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": redirect_uri,
    }
    if code_verifier is not None:
        token_payload["code_verifier"] = code_verifier
    token_info = backend.get_token(token_payload)
    id_token = token_info.get("id_token")
    access_token = token_info.get("access_token")
    if not id_token or not access_token:
        raise SuspiciousOperation("token response without id_token/access_token")
    payload = backend.verify_token(id_token, nonce=nonce)
    if not payload:
        raise SuspiciousOperation("ID token could not be verified")
    claims = backend.get_userinfo(access_token, id_token, payload)
    if not isinstance(claims, dict) or claims.get("sub") != payload.get("sub"):
        # OIDC Core 5.3.2: the userinfo subject must match the ID token's.
        raise SuspiciousOperation("userinfo subject differs from the ID token")
    return claims
