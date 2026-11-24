# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from modeltranslation.translator import TranslationOptions, register

from venues.models import Venue


@register(Venue)
class VenueTranslationOptions(TranslationOptions):
    fields = ("name", "directions", "accessibility")
