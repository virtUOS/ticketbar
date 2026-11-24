# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Invite code generation, lookup and consumption."""
import re
import secrets

from django.db import IntegrityError, transaction
from django.db.models import F

from events.models import InviteCode

# No 0/O/1/I to keep codes readable.
ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CODE_LENGTH = 10


class CodeError(Exception):
    """Raised for unusable codes; reason is unknown|expired|used_up|email_mismatch."""

    def __init__(self, reason):
        super().__init__(reason)
        self.reason = reason


def _random_code():
    return "".join(secrets.choice(ALPHABET) for _ in range(CODE_LENGTH))


def _create_one(quota, **fields):
    while True:
        try:
            with transaction.atomic():
                return InviteCode.objects.create(
                    quota=quota, code=_random_code(), **fields
                )
        except IntegrityError:
            continue  # unique collision, try another code


def generate(quota, *, kind, count=1, max_uses=1, email="", expires_at=None):
    if kind == InviteCode.Kind.PERSONAL:
        max_uses = 1
    return [
        _create_one(
            quota,
            kind=kind,
            max_uses=max_uses,
            email=email,
            expires_at=expires_at,
        )
        for _ in range(count)
    ]


def lookup(code, now):
    normalized = re.sub(r"[\s-]+", "", code or "").upper()
    try:
        invite = InviteCode.objects.get(code=normalized)
    except InviteCode.DoesNotExist:
        raise CodeError("unknown") from None
    if invite.expires_at is not None and invite.expires_at <= now:
        raise CodeError("expired")
    if invite.uses >= invite.max_uses:
        raise CodeError("used_up")
    return invite


def consume(invite):
    """Count one use. Call only inside the locked transaction of register()."""
    InviteCode.objects.filter(pk=invite.pk).update(uses=F("uses") + 1)
    invite.refresh_from_db()
