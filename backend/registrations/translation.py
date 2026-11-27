# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from modeltranslation.translator import TranslationOptions, register

from registrations.models import Message


@register(Message)
class MessageTranslationOptions(TranslationOptions):
    fields = ("subject", "body")
