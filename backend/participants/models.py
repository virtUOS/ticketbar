# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Short-lived proof of a participant's university login.

A ``UniProof`` row holds what the identity provider said about a person who
signed in to book a university-only place. It is no account: no ``User`` is
created and nothing outlives ``expires_at`` (``tick`` deletes it). The claims
never leave the server; the public form only ever sees an opaque key.
"""
from django.db import models


class UniProof(models.Model):
    # SHA-256 hex of the pairing id the form created; cleared once claimed.
    pairing_hash = models.CharField(max_length=64, unique=True, null=True)
    # SHA-256 hex of the key handed to the form when claiming.
    key_hash = models.CharField(max_length=64, unique=True, null=True)
    claims = models.JSONField(default=dict)
    email = models.EmailField(blank=True)
    first_name = models.CharField(max_length=70, blank=True)
    last_name = models.CharField(max_length=70, blank=True)
    # "no_email" when the login brought no usable address.
    error = models.CharField(max_length=20, blank=True)
    created_at = models.DateTimeField()
    expires_at = models.DateTimeField(db_index=True)

    def __str__(self):
        return f"UniProof {self.pk}"
