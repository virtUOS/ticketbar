# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Test helpers."""
import itertools

from django.contrib.auth import get_user_model

_counter = itertools.count(1)


def make_user(*, username=None, subject=None, claims=None, is_staff=False, **extra):
    n = next(_counter)
    return get_user_model().objects.create(
        username=username or f"user{n}",
        subject=subject or f"sub-{n}",
        claims=claims or {},
        is_staff=is_staff,
        **extra,
    )
