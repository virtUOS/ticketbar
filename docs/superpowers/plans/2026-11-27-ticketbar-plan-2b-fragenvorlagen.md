# ticketBAR Plan 2b – Fragenvorlagen – Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Systemadmins pflegen hochschulweite Fragenvorlagen (de/en). Teams übernehmen sie als Kopie in ihre Veranstaltung. Alle Fragen bekommen englische Antwortoptionen und einen Hinweistext.

**Architecture:** `events.Question` bekommt `hint` (übersetzt) und `options_en` (parallele Liste). Ein neues Modell `events.QuestionTemplate` hat dieselben Felder und dieselbe Prüfung, beides über einen gemeinsamen Helfer. Die Übernahme ist ein `POST …/questions/` mit `{"template": id}`, der die Felder kopiert. Antworten speichern weiter den deutschen Optionstext; Übersetzungen werden nur bei der Anzeige nachgeschlagen.

**Tech Stack:** Django/DRF, modeltranslation, PostgreSQL; React/Vite/TypeScript, `@basicbar/ui` (`TranslatableField`), vitest.

**Spec:** `docs/superpowers/specs/2026-11-27-ticketbar-fragenvorlagen-design.md`

## Global Constraints

- Branch `feature/fragenvorlagen` (von `main`), nie auf `main`. Commits mit Trailer `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`, Dateien einzeln stagen.
- SPDX-Header (`Apache-2.0`, `Copyright 2026 Universität Osnabrück (virtUOS)`) in jeder neuen Quelldatei.
- **Gespeicherte Antworten, Prüfung der Antworten und Exporte bleiben beim deutschen Optionstext.** `options_en` dient nur der Anzeige.
- `options_en` ist leer oder genau so lang wie `options`, ohne leere Einträge.
- `hint` max. **500** Zeichen je Sprache; `label` max. **300**, Deutsch Pflicht.
- Vorlagen schreiben nur Systemadmins; aktive Vorlagen lesen alle mit Verwaltungsrolle (`has_any_management_role`).
- Kopie, keine Verknüpfung: Änderungen oder Löschen einer Vorlage ändern nie eine Frage einer Veranstaltung.
- Fehler als `{"code","fields"?}`, im UI nur über `errorText`/`ErrorNote`. Rückfragen nur per `useConfirm()`. Jede Seite hat `intro`.
- UI-Texte: Englisch als i18n-Key, Deutsch in `src/locales/de/translation.json` (Sie-Form); öffentliches Bundle mit eigenen Locales, Import-Grenze, Budget 120 KiB gzip.

## Review Focus

1. **Englische Anmeldung mit übersetzten Optionen:** Das Formular zeigt „vegetarian“, sendet „vegetarisch“; die Prüfung akzeptiert es, der Export zeigt „vegetarisch“. Test in Task 3.
2. **Team streicht nach Anmeldungen eine Option:** „Meine Anmeldung“ zeigt den gespeicherten Text weiter an, ohne Fehler. Test in Task 3.
3. **Vorlage nach Übernahme geändert oder gelöscht:** Die übernommene Frage bleibt unverändert. Test in Task 2.
4. **`options_en` mit falscher Länge oder leeren Einträgen** (Vorlage und Frage) → Feldfehler, nichts gespeichert. Test in Task 1 und 2.
5. **Ausgeblendete oder fremde Vorlage übernehmen** (inaktiv, nicht existent) → 404 bzw. Feldfehler, keine Frage angelegt. Test in Task 2.

---

## Dateiübersicht

- `backend/events/models.py`, `backend/events/translation.py`, Migration in `backend/events/migrations/`.
- `backend/registrations/services.py` (`QUESTION_COPY_FIELDS`), `backend/registrations/serializers.py` (öffentliche Fragen, `_labeled_answers`).
- `backend/manage/serializers/events.py` (`QuestionSerializer`), neu `backend/manage/serializers/question_templates.py`, neu `backend/manage/views/question_templates.py`, `backend/manage/views/events.py` (Übernahme), `backend/manage/urls.py`.
- `backend/events/management/commands/seed_demo.py`.
- Frontend: `api/types.ts`, `api/manage.ts`, `pages/events/EventQuestions.tsx`, neu `pages/admin/QuestionTemplates.tsx`, neu `components/QuestionFields.tsx` (gemeinsame Felder für Frage und Vorlage), `components/Nav.tsx`, `main.tsx`, `lib/questions.ts` (neu, mit Test), `locales/de/translation.json`; öffentlich: `public/lib/form.ts`, `public/components/QuestionField.tsx`.

---

### Task 1: Datenmodell und gemeinsame Prüfung

**Files:**
- Modify: `backend/events/models.py`, `backend/events/translation.py`, `backend/registrations/services.py`
- Create: Migration `backend/events/migrations/0009_question_hint_options_en_questiontemplate.py`
- Test: `backend/events/tests/test_models.py`, `backend/manage/tests/test_events.py` (Kopieren)

**Interfaces:**
- Produces:
  - Abstrakte Basis `events.models.QuestionFields(models.Model)` mit `label CharField(300)`, `kind` (choices `Question.Kind` → als `QuestionKind` auf Modulebene, `Question.Kind = QuestionKind` bleibt als Alias), `options JSONField(default=list, blank=True)`, `options_en JSONField(default=list, blank=True)`, `required BooleanField(default=False)`, `hint TextField(blank=True, max_length=500)`, `position IntegerField(default=0)`; `clean()` mit den bisherigen Regeln (Code `options_required`) plus: `options` ohne Dubletten (Code `options_duplicate`); `options_en` leer oder gleich lang wie `options` und ohne leere Einträge (Code `options_en_mismatch`, Feld `options_en`); bei Typ ohne Optionen werden `options` und `options_en` geleert.
  - `QuestionFields.option_label(value: str, lang: str) -> str`: bei `lang == "en"` und gefülltem `options_en` die englische Beschriftung der Option an der Position von `value` in `options`; sonst `value` unverändert.
  - `QuestionFields.option_labels(lang: str) -> list[str]`.
  - `Question(QuestionFields)` mit `event` FK wie bisher.
  - `QuestionTemplate(QuestionFields)` zusätzlich `is_active BooleanField(default=True)`, `updated_at DateTimeField(auto_now=True)`, `updated_by FK User SET_NULL null related_name="+"`; `Meta.ordering = ["position", "id"]`.
  - `QuestionTemplate.question_fields() -> dict`: alle kopierbaren Felder (`label_de`, `label_en`, `hint_de`, `hint_en`, `kind`, `options`, `options_en`, `required`).
  - modeltranslation: `Question` und `QuestionTemplate` übersetzen `label` und `hint`.
  - `QUESTION_COPY_FIELDS` enthält zusätzlich `hint_de`, `hint_en`, `options_en`.

- [ ] **Step 1: Failing tests:**
  - `test_options_en_must_match_length`: `Question(kind="choice", options=["a","b"], options_en=["x"])` → `full_clean` wirft `ValidationError` mit Code `options_en_mismatch` an `options_en`; mit `["x",""]` ebenso; mit `[]` und `["x","y"]` gültig.
  - `test_duplicate_options_rejected`: `options=["a","a"]` → Code `options_duplicate`.
  - `test_option_label`: `options=["vegetarisch","vegan"]`, `options_en=["vegetarian","vegan"]` → `option_label("vegetarisch","en") == "vegetarian"`, `option_label("vegetarisch","de") == "vegetarisch"`, `option_label("koscher","en") == "koscher"`; ohne `options_en` → deutscher Text.
  - `test_template_same_rules`: dieselben drei Prüfungen für `QuestionTemplate`.
  - `test_copy_event_copies_hint_and_options_en`: Veranstaltung kopieren (vorhandener Service) → Kopie hat `hint_de`, `hint_en`, `options_en`.
- [ ] **Step 2:** `docker compose exec backend python manage.py test events registrations` → FAIL.
- [ ] **Step 3:** Implementieren, Migration erzeugen (`makemigrations events`); bestehende Daten bleiben gültig (`options_en=[]`, `hint=""`).
- [ ] **Step 4:** Volle Backend-Suite grün, `makemigrations --check` sauber, ruff sauber.
- [ ] **Step 5: Commit** `feat(events): Hinweis, englische Optionen, Fragenvorlagen-Modell`.

### Task 2: Verwaltungs-API

**Files:**
- Create: `backend/manage/serializers/question_templates.py`, `backend/manage/views/question_templates.py`
- Modify: `backend/manage/serializers/events.py`, `backend/manage/views/events.py`, `backend/manage/urls.py`
- Test: `backend/manage/tests/test_question_templates.py` (neu), `backend/manage/tests/test_events.py`

**Interfaces:**
- Consumes: Task 1.
- Produces:
  - `QuestionSerializer` liefert und nimmt zusätzlich `hint_de`, `hint_en` (je max. 500, optional) und `options_en` (Liste von Texten, optional).
  - `QuestionTemplateSerializer`: Felder wie `QuestionSerializer` plus `id`, `is_active`, `updated_at`, `updated_by_name` (read-only, `display_name`).
  - `GET /api/manage/question-templates/` → Liste. Systemadmins: alle; sonst nur `is_active=True`, und nur mit `has_any_management_role` (sonst 403).
  - `POST /api/manage/question-templates/` (Systemadmin) → 201; Position = ans Ende.
  - `PATCH /api/manage/question-templates/<id>/`, `DELETE …/<id>/` (Systemadmin). `updated_by` = Anfragende Person.
  - Reihenfolge wie bei Fragen über das Feld `position` (PATCH); keine eigene Route.
  - `POST /api/manage/events/<pk>/questions/` mit genau `{"template": <id>}` (keine weiteren Felder, sonst 400 `{"template": ["invalid"]}`): kopiert `question_fields()` der **aktiven** Vorlage in eine neue Frage am Ende; inaktive oder nicht vorhandene Vorlage → 400 `{"template": ["invalid"]}`. Rechte wie beim Anlegen einer Frage (`get_writable_event`).
  - Modell-Fehler aus `full_clean` (z. B. `options_en_mismatch`) erscheinen als Feldfehler wie bisher `options_required`.

- [ ] **Step 1: Failing tests:**
  - `test_sysadmin_crud_template`: anlegen (de/en, Optionen, `options_en`, Hinweis), ändern, ausblenden, löschen; `updated_by_name` gesetzt.
  - `test_non_sysadmin_cannot_write`: Teammitglied POST/PATCH/DELETE → 403.
  - `test_manager_sees_only_active`: Teammitglied GET → nur aktive; Person ohne Verwaltungsrolle → 403.
  - `test_template_options_en_mismatch`: 400 mit `fields.options_en`.
  - `test_apply_template_copies_fields`: Team übernimmt Vorlage → 201, Frage mit `label_de/en`, `hint_de/en`, `kind`, `options`, `options_en`, `required` der Vorlage, Position am Ende.
  - `test_template_change_does_not_touch_question`: nach Übernahme Vorlage ändern und löschen → Frage unverändert.
  - `test_apply_inactive_or_missing_template`: inaktiv bzw. `999999` → 400 `fields.template`, keine Frage; mit zusätzlichem Feld `label_de` → 400.
  - `test_question_hint_and_options_en_roundtrip` (`test_events.py`): PATCH einer Frage mit `hint_en`, `options_en` → GET liefert sie.
- [ ] **Step 2:** → FAIL.
- [ ] **Step 3:** Implementieren; gemeinsame Felddefinition für beide Serializer (z. B. Mixin), keine Kopie der Liste.
- [ ] **Step 4:** Tests grün; volle Suite; ruff.
- [ ] **Step 5: Commit** `feat(manage): API für Fragenvorlagen und Übernahme`.

### Task 3: Öffentliches Formular und „Meine Anmeldung“

**Files:**
- Modify: `backend/registrations/serializers.py`, `frontend/src/public/lib/form.ts`, `frontend/src/public/components/QuestionField.tsx`
- Test: `backend/registrations/tests/test_api.py`, `backend/registrations/tests/test_register.py`, `frontend/src/public/lib/form.test.ts`

**Interfaces:**
- Consumes: `option_label`, `option_labels` (Task 1).
- Produces: öffentliche Frage `{id, label, kind, options, option_labels, hint, required}`; `options` sind die Werte (deutsch), `option_labels` die Anzeige in der aktiven Sprache, `hint` in der aktiven Sprache (Rückfall Deutsch, sonst `""`). `_labeled_answers` gibt `value` in der aktiven Sprache aus (Einzelwert bzw. Liste über `option_label`), Freitext und Ja/Nein unverändert.

- [ ] **Step 1: Failing tests:**
  - Backend `test_public_question_option_labels_en`: Anfrage mit Sprache en → `option_labels == ["vegetarian","vegan"]`, `options == ["vegetarisch","vegan"]`, `hint` englisch; ohne `options_en` → `option_labels == options`.
  - Backend `test_register_en_with_german_value`: Anmeldung (en) mit Antwort `"vegetarisch"` → angenommen, gespeichert `"vegetarisch"`; Export enthält `vegetarisch`.
  - Backend `test_my_registration_translates_answer`: en → Antwort `"vegetarian"`; nach Streichen der Option aus der Frage → `"vegetarisch"` (gespeicherter Text), kein Fehler.
  - Frontend `form.test.ts`: Hilfsfunktion `optionLabel(question, value)` liefert Beschriftung an gleicher Position, sonst `value`.
- [ ] **Step 2:** → FAIL.
- [ ] **Step 3:** Serializer und `QuestionField`: Auswahlfelder zeigen `option_labels[i]`, senden `options[i]`; Hinweis als `<p id=…>` unter der Frage mit `aria-describedby` am Feld bzw. an der Gruppe.
- [ ] **Step 4:** Backend- und Frontend-Tests grün; `npm run check:bundle` unter Budget.
- [ ] **Step 5: Commit** `feat(public): übersetzte Optionen und Hinweis im Anmeldeformular`.

### Task 4: Fragenreiter – Hinweis, englische Optionen, „Aus Vorlage“

**Files:**
- Create: `frontend/src/components/QuestionFields.tsx`, `frontend/src/lib/questions.ts`, `frontend/src/lib/questions.test.ts`
- Modify: `frontend/src/api/types.ts`, `frontend/src/api/manage.ts`, `frontend/src/pages/events/EventQuestions.tsx`, `frontend/src/locales/de/translation.json`

**Interfaces:**
- Consumes: API aus Task 2.
- Produces:
  - Typen `QuestionTemplate`, `QuestionTemplateInput`; `QuestionInput` um `hint_de`, `hint_en`, `options_en` erweitert.
  - `manage.ts`: `listQuestionTemplates()`, `createQuestionTemplate(input)`, `patchQuestionTemplate(id, input)`, `deleteQuestionTemplate(id)`, `applyQuestionTemplate(eventId, templateId)`.
  - `QuestionFields` (Komponente): Beschriftung (`TranslatableField`), Typ, Optionen mit je einem englischen Feld daneben, Pflichtfeld, Hinweis (`TranslatableField`, mehrzeilig). Wird in Task 5 für Vorlagen wiederverwendet.
  - `lib/questions.ts`: `optionsPayload(rows: {de: string; en: string}[]) -> {options: string[]; options_en: string[]}` (leere Zeilen entfernen; `options_en` leer, wenn keine Zeile Englisch hat); `englishOptionsIncomplete(rows) -> boolean` (manche, aber nicht alle Zeilen mit Englisch).
- Texte (en-Key → de): „From template“ → „Aus Vorlage“; „Hint“ → „Hinweis“; Hinweis-Erklärung „Shown below the question in the registration form, e.g. why you ask and when the answer is deleted.“ → „Steht im Anmeldeformular unter der Frage, z. B. wozu Sie fragen und wann die Angabe gelöscht wird.“; „English“ → „Englisch“; „Please translate all options or none.“ → „Bitte alle Optionen übersetzen oder keine.“

- [ ] **Step 1: Failing tests** `lib/questions.test.ts`: `optionsPayload` mit Leerzeilen, nur Deutsch, Deutsch+Englisch; `englishOptionsIncomplete` für keine/einige/alle.
- [ ] **Step 2:** → FAIL.
- [ ] **Step 3:** Formular auf `QuestionFields` umstellen; Menü „Aus Vorlage“ neben „Frage hinzufügen“ (nur wenn aktive Vorlagen existieren und die Veranstaltung beschreibbar ist); Auswahl ruft `applyQuestionTemplate` und öffnet danach die neue Frage zum Bearbeiten.
- [ ] **Step 4:** `npx tsc -b`, `npm test`, `npm run check:dialogs` grün.
- [ ] **Step 5: Commit** `feat(frontend): Hinweis, englische Optionen, Aus Vorlage`.

### Task 5: Admin-Seite „Fragenvorlagen“ und Demo-Daten

**Files:**
- Create: `frontend/src/pages/admin/QuestionTemplates.tsx`
- Modify: `frontend/src/main.tsx` (Route `admin/fragenvorlagen` mit `RequireRole role="systemAdmin"`), `frontend/src/components/Nav.tsx` (Eintrag „Question templates“ → „Fragenvorlagen“ neben „Veranstalter“), `frontend/src/locales/de/translation.json`, `backend/events/management/commands/seed_demo.py`
- Test: `backend/events/tests/test_seed_demo.py` (neu)

**Interfaces:**
- Consumes: `QuestionFields`, API-Funktionen (Task 4).
- Texte: `intro` „Standard questions that every team can copy into its registration form with one click. Changes only affect future copies.“ → „Standardfragen, die jedes Team mit einem Klick ins Anmeldeformular übernehmen kann. Änderungen wirken nur auf künftige Übernahmen.“; „Hide“/„Show“ → „Ausblenden“/„Einblenden“; Löschen-Rückfrage „Delete template?“ → „Vorlage löschen?“ mit „Questions already copied stay unchanged.“ → „Bereits übernommene Fragen bleiben unverändert.“

- [ ] **Step 1: Failing test** `test_seed_demo_creates_templates`: `seed_demo` zweimal ausführen → genau vier Vorlagen mit `label_de` „Ernährung“, „Barrierefreiheit“, „Fachbereich“, „Berufsgruppe“, jeweils mit `label_en` und (bei Auswahltypen) gleich langen `options_en`.
- [ ] **Step 2:** → FAIL.
- [ ] **Step 3:** Seed (idempotent, per `label_de`), Seite: Liste (Beschriftung, Typ, Zahl der Optionen, „de/en“ bzw. „nur de“, ausgeblendet-Kennzeichen), anlegen/bearbeiten mit `QuestionFields`, Reihenfolge über eine Positionszahl wie bei Fragen, ausblenden/einblenden, löschen mit `useConfirm()`.
- [ ] **Step 4:** Volle Suiten: `manage.py test`, ruff, `makemigrations --check`, `tsc -b`, `npm test`, `check:dialogs`, `check:bundle`.
- [ ] **Step 5: Commit** `feat(frontend): Admin-Seite Fragenvorlagen, Demo-Vorlagen`.
