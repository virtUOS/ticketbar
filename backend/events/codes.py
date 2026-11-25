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


# Postgres' name for the inline UNIQUE on InviteCode.code (see 0002_invitecode).
CODE_UNIQUE_CONSTRAINT = "events_invitecode_code_key"
MAX_ATTEMPTS = 10
MAX_COUNT = 500


def _create_one(quota, **fields):
    for _attempt in range(MAX_ATTEMPTS):
        try:
            with transaction.atomic():
                return InviteCode.objects.create(
                    quota=quota, code=_random_code(), **fields
                )
        except IntegrityError as exc:
            if CODE_UNIQUE_CONSTRAINT not in str(exc):
                raise
            # Collision with an existing code: try another one.
    raise RuntimeError(f"no unique invite code after {MAX_ATTEMPTS} attempts")


def generate(quota, *, kind, count=1, max_uses=1, email="", expires_at=None):
    if kind not in InviteCode.Kind.values:
        raise ValueError(f"invalid invite code kind: {kind!r}")
    if not 1 <= count <= MAX_COUNT:
        raise ValueError(f"count must be between 1 and {MAX_COUNT}, got {count!r}")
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


def find(code):
    """The invite for ``code`` (whitespace/dashes/case ignored), whatever its state."""
    normalized = re.sub(r"[\s-]+", "", code or "").upper()
    try:
        return InviteCode.objects.select_related("quota").get(code=normalized)
    except InviteCode.DoesNotExist:
        raise CodeError("unknown") from None


def check(invite, now):
    """Raise CodeError("expired"/"used_up") unless ``invite`` is still usable."""
    if invite.expires_at is not None and invite.expires_at <= now:
        raise CodeError("expired")
    if invite.uses >= invite.max_uses:
        raise CodeError("used_up")


def lookup(code, now, event_id=None):
    """A usable invite; with ``event_id`` a code of another event is "unknown"."""
    invite = find(code)
    if event_id is not None and invite.quota.event_id != event_id:
        raise CodeError("unknown")
    check(invite, now)
    return invite


def consume(invite):
    """Count one use. Call only inside the locked transaction of register()."""
    InviteCode.objects.filter(pk=invite.pk).update(uses=F("uses") + 1)
    invite.refresh_from_db()
