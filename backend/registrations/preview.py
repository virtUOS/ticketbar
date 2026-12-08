# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Signed, short-lived keys for the registration form preview."""
from django.core import signing

SALT = "ticketbar.form-preview"
MAX_AGE = 60 * 60  # seconds


class PreviewInvalid(Exception):
    pass


class PreviewExpired(Exception):
    pass


def make_preview_token(event_id: int) -> str:
    return signing.dumps(int(event_id), salt=SALT, compress=True)


def read_preview_token(token: str) -> int:
    try:
        value = signing.loads(token, salt=SALT, max_age=MAX_AGE)
    except signing.SignatureExpired as exc:
        raise PreviewExpired from exc
    except signing.BadSignature as exc:
        raise PreviewInvalid from exc
    if not isinstance(value, int) or isinstance(value, bool):
        raise PreviewInvalid
    return value
