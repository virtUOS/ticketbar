# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Store, hand out and look up university-login proofs.

Only SHA-256 hashes of the pairing id and of the key are stored, so a database
dump reveals neither. The pairing id can be claimed once; the key it yields is
valid until ``expires_at`` (30 minutes after the login) and may be used
several times within that window.
"""
import hashlib
import re
import secrets
from datetime import timedelta

from basicbar_auth import conf as auth_conf
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction

from participants.models import UniProof

LIFETIME = timedelta(minutes=30)
NAME_MAX_LENGTH = 70
EMAIL_MAX_LENGTH = 254
# The random id the public form creates to pair its login window with itself.
_PAIRING = re.compile(r"[A-Za-z0-9_-]{16,128}")


def valid_pairing(value) -> bool:
    return isinstance(value, str) and _PAIRING.fullmatch(value) is not None


class ProofError(Exception):
    """A proof cannot be used; ``code`` is a stable machine-readable reason."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


def _hash(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def _text(claims: dict, setting: str) -> str:
    value = claims.get(auth_conf.get(setting))
    return " ".join(value.split()) if isinstance(value, str) else ""


def _email(claims: dict) -> str:
    email = _text(claims, "OIDC_CLAIM_EMAIL").lower()
    if not email or len(email) > EMAIL_MAX_LENGTH:
        return ""
    try:
        validate_email(email)
    except ValidationError:
        return ""
    return email


def store_login(pairing: str, claims: dict, now) -> UniProof:
    """Store the result of a login under ``pairing`` (replacing an unclaimed one)."""
    claims = claims if isinstance(claims, dict) else {}
    email = _email(claims)
    proof, _ = UniProof.objects.update_or_create(
        pairing_hash=_hash(pairing),
        defaults={
            "claims": claims,
            "email": email,
            "first_name": _text(claims, "OIDC_CLAIM_FIRST_NAME")[:NAME_MAX_LENGTH],
            "last_name": _text(claims, "OIDC_CLAIM_LAST_NAME")[:NAME_MAX_LENGTH],
            "error": "" if email else "no_email",
            "created_at": now,
            "expires_at": now + LIFETIME,
        },
    )
    return proof


def claim(pairing: str, now) -> tuple[str, UniProof]:
    """Exchange ``pairing`` for a fresh key, once.

    An unknown pairing (login not finished yet, or already claimed) raises
    ``not_found``; the caller decides how to present that.
    """
    with transaction.atomic():
        proof = (
            UniProof.objects.select_for_update().filter(pairing_hash=_hash(pairing)).first()
        )
        if proof is None:
            raise ProofError("not_found")
        if proof.expires_at <= now:
            raise ProofError("proof_expired")
        if proof.error == "no_email":
            raise ProofError("proof_no_email")
        key = secrets.token_urlsafe(32)
        proof.key_hash = _hash(key)
        proof.pairing_hash = None
        proof.save(update_fields=["key_hash", "pairing_hash"])
    return key, proof


def find(key: str, now) -> UniProof:
    """The valid proof behind ``key``; ``proof_expired`` when unknown or past its time."""
    proof = UniProof.objects.filter(key_hash=_hash(key or "")).first()
    if proof is None or proof.expires_at <= now:
        raise ProofError("proof_expired")
    return proof


def purge_expired(now) -> int:
    """Delete proofs past their time; returns how many."""
    deleted, _ = UniProof.objects.filter(expires_at__lte=now).delete()
    return deleted
