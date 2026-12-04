# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from modeltranslation.translator import TranslationOptions, register

from events.models import Event, Question, QuestionTemplate


@register(Event)
class EventTranslationOptions(TranslationOptions):
    fields = ("title", "summary", "description", "submission_hint")


@register(Question)
class QuestionTranslationOptions(TranslationOptions):
    fields = ("label", "hint")


@register(QuestionTemplate)
class QuestionTemplateTranslationOptions(TranslationOptions):
    fields = ("label", "hint")
