# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from modeltranslation.translator import TranslationOptions, register

from program.models import Item, Page, Room, Track


@register(Page)
class PageTranslationOptions(TranslationOptions):
    fields = ("title", "body")


@register(Track)
class TrackTranslationOptions(TranslationOptions):
    fields = ("name",)


@register(Item)
class ItemTranslationOptions(TranslationOptions):
    fields = ("title", "abstract")


@register(Room)
class RoomTranslationOptions(TranslationOptions):
    fields = ("name",)
