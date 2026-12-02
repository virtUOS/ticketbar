# ticketBAR Plan 2d – Nachfragen – Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Das Team schickt eine Frage der Veranstaltung als Nachfrage an Angemeldete; die Mail enthält Antwort-Links, die „Meine Anmeldung“ mit vorausgewählter Antwort öffnen; gespeichert wird per POST; Antworten erscheinen in Liste und Export.

**Architecture:** Fragen bekommen `in_form` und `allow_other`. Neues Modell `registrations.Inquiry` (wie `Message`), Versand schreibt je Empfänger einen Verlaufseintrag `INQUIRY`, die Mail verschickt der Hintergrundschritt der Mitteilungen. Antworten bleiben in `Registration.answers`; neue Service-Funktion `answer_question` und öffentlicher POST-Endpunkt.

**Tech Stack:** Django/DRF, PostgreSQL; React/Vite/TypeScript, `@basicbar/ui`, vitest.

**Spec:** `docs/superpowers/specs/2026-12-02-ticketbar-nachfragen-design.md`

## Global Constraints

- Branch `feature/nachfragen`, nie auf `main`. Commits mit Trailer `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`, Dateien einzeln stagen.
- SPDX-Header (`Apache-2.0`, `Copyright 2026 Universität Osnabrück (virtUOS)`) in jeder neuen Quelldatei.
- **Ein GET ändert nie Zustand**: Links öffnen „Meine Anmeldung“ (`?q=<frage_id>&a=<index>` bzw. `?q=<frage_id>`), gespeichert wird per POST.
- **Jede Mail entsteht aus einem Verlaufseintrag**, Schlüssel `tl:<id>` (höchstens einmal).
- Empfänger: `registrations.messages.eligible_registrations(event)` (bestätigt, Bearbeitung, Nachrückerliste; Mail bestätigt bzw. nicht nötig), ohne die, die schon geantwortet haben.
- „Beantwortet“ = Schlüssel `str(question.id)` steht in `registration.answers`.
- Nach `event.starts_at`: keine Nachfrage senden (`event_started`), keine Antwort speichern (`not_answerable`), keine Nachfrage-Mail.
- „Sonstiges“-Freitext: höchstens ein Wert, der keine Option ist, 1–200 Zeichen (nach `strip`), nur bei `allow_other` und Fragetyp `choice`/`multi`.
- Rechte zum Senden wie bei Mitteilungen (`get_writable_event`).
- Fehler als `{"code","fields"?}`; im UI nur über `errorText`/`errorMessage`; Rückfragen per `useConfirm()` (Verwaltung) bzw. bestehendem Dialog (öffentlich).
- UI-Texte: Englisch als i18n-Key, Deutsch Sie-Form in `src/locales/de/translation.json` bzw. `src/public/locales/de.json`; öffentliches Bundle: Import-Grenze, Budget 120 KiB gzip.
- Mailtexte Deutsch in `backend/locale/de/LC_MESSAGES/django.po` (+ `compilemessages`).

## Review Focus

1. **Doppelter Versand / zweimal gesendete Nachfrage**: Wer schon eine offene Nachfrage-Mail zur selben Frage hat, bekommt beim erneuten Senden eine zweite – das ist gewollt („erneut an die Offenen“); aber dieselbe Nachfrage (`tl:<id>`) geht nie doppelt raus, und Beantwortete werden übersprungen. Test in Task 2 und 3.
2. **Antwort kommt zwischen Senden und Mailversand**: Mail entfällt (`choose_template` prüft „unbeantwortet“). Test in Task 3.
3. **Abgesagt oder Veranstaltung begonnen nach dem Senden**: keine Mail, POST → `not_answerable`. Test in Task 3 und 4.
4. **Ausgeblendete Frage**: erscheint nicht im Formular, Anmeldung mit Antwort darauf → `invalid_answers`; auf „Meine Anmeldung“ nur sichtbar, wenn sie dieser Person geschickt wurde. Test in Task 1 und 4.
5. **Manipulierter POST** (fremde Frage-ID, Option nicht vorhanden, zweiter Sonstiges-Text, leerer Text, `null` bei Pflichtfrage): 400 `invalid_answers` bzw. 409 `not_answerable`, nichts gespeichert. Test in Task 4.

---

## Dateiübersicht

- Backend Fragen: `events/models.py` (`QuestionFields`), Migration `events`, `registrations/services.py` (`_valid_answer`, `validate_answers`, neu `answer_question`), `registrations/serializers.py` (öffentliches Event, `my_registration`), `manage/serializers` der Fragen und Fragenvorlagen.
- Nachfragen: `registrations/models.py` (`Inquiry`, Kinds), Migration `registrations`, `registrations/inquiries.py` (neu), `mailing/notify.py`, `mailing/links.py`, Template `inquiry.txt`, `.po`.
- APIs: `registrations/api.py`, `registrations/urls.py`; `manage/views/inquiries.py` (neu), `manage/views/registrations.py` (Sammelaktion), `manage/views/events.py` (Fragen löschen), `manage/urls.py`, `manage/errors.py`.
- Frontend öffentlich: `public/api.ts`, `public/lib/` (Antwortlogik + Test), `public/components/QuestionField.tsx`, `RegistrationForm.tsx`, `public/pages/MyRegistration.tsx`, `public/locales/*`.
- Frontend Verwaltung: `api/types.ts`, `api/manage.ts`, `components/QuestionFields.tsx`, `pages/events/EventQuestions.tsx`, `EventParticipants.tsx`, `lib/timeline.ts`, `lib/errors.ts`, neue reine Hilfen in `lib/inquiries.ts` (+Test), `locales/de/translation.json`.

---

### Task 1: Fragen – „Im Formular zeigen“ und „Sonstiges“

**Files:**
- Modify: `backend/events/models.py` (`QuestionFields` + `question_fields()`/Kopierlisten), Migration `events/00xx_question_in_form_allow_other.py`, `backend/registrations/services.py` (`_valid_answer`, `validate_answers`), `backend/registrations/serializers.py` (öffentliches Event), Fragen- und Fragenvorlagen-Serializer in `backend/manage/`
- Test: `backend/registrations/tests/test_services.py` (oder vorhandene Antwort-Tests), `backend/manage/tests/test_questions.py`, `backend/manage/tests/test_question_templates.py`, `backend/registrations/tests/test_api.py`

**Interfaces:**
- Produces:
  - `QuestionFields.in_form = BooleanField(default=True)`, `allow_other = BooleanField(default=False)`; `clean()`: `allow_other` bei `bool`/`text` → Fehler Feld `allow_other`, Code `allow_other_kind`. Beide Felder werden beim Kopieren aus Vorlagen und beim Kopieren von Veranstaltungen übernommen.
  - `_valid_answer(question, value)`: bei `allow_other` akzeptiert `choice` auch einen String, der keine Option ist (1–200 Zeichen nach `strip`); `multi` eine Liste mit höchstens einem solchen Wert.
  - `validate_answers(event, answers)`: nur Fragen mit `in_form=True` zählen; Antwort auf ausgeblendete Frage → `invalid_answers`; ausgeblendete Pflichtfrage wird nicht verlangt.
  - Öffentliches Event (`questions`): nur `in_form=True`, zusätzlich Feld `allow_other`.
  - Verwaltungs-Serializer Fragen/Vorlagen: Felder `in_form`, `allow_other`.

- [ ] **Step 1: Tests:** `choice` mit `allow_other` und `"Laktosefrei"` → gültig; ohne `allow_other` → ungültig; `" "` und 201 Zeichen → ungültig; `multi` `["Vegan","Nüsse"]` (Nüsse keine Option) gültig, `["A-frei","B-frei"]` (zwei fremde) ungültig; Anmeldung mit Antwort auf `in_form=False` → 400 `invalid_answers`; ausgeblendete Pflichtfrage → Anmeldung ohne Antwort ok; öffentliches Event listet ausgeblendete Frage nicht, liefert `allow_other`; PATCH `allow_other=true` bei `kind=text` → 400 `fields.allow_other == ["allow_other_kind"]`; Vorlage mit `allow_other` → Frage aus Vorlage hat `allow_other`.
- [ ] **Step 2:** `docker compose exec backend python manage.py test registrations manage` → FAIL.
- [ ] **Step 3:** Implementieren, `makemigrations events`, `migrate`.
- [ ] **Step 4:** Tests → PASS.
- [ ] **Step 5:** Commit `feat: Fragen ausblendbar und mit „Sonstiges“`.

---

### Task 2: Modell `Inquiry` und Senden

**Files:**
- Modify: `backend/registrations/models.py`, Migration `registrations/00xx_inquiry.py`, `backend/mailing/notify.py` (`SILENT_KINDS`)
- Create: `backend/registrations/inquiries.py`
- Test: `backend/registrations/tests/test_inquiries.py` (neu)

**Interfaces:**
- Consumes: Task 1, `registrations.messages.eligible_registrations`.
- Produces:
  - `Inquiry(event FK CASCADE related_name="inquiries", question FK events.Question PROTECT related_name="inquiries", audience CharField choices=Message.Audience, statuses JSONField, author FK user SET_NULL, recipient_count PositiveIntegerField, created_at)`; Ordering `-created_at, -id`.
  - `TimelineEntry.Kind.INQUIRY="inquiry"` (Label „Question sent“), `ANSWERED="answered"` (Label „Answer given“); `ANSWERED` in `SILENT_KINDS`.
  - `inquiries.send_inquiry(event, question, *, author, audience, statuses=None, ids=None, now=None) -> tuple[Inquiry, int]` (`skipped` wie `send_message`): unter `select_for_update()` der Veranstaltung; `question.event_id != event.pk` → `ValueError`; `now >= starts_at` → `RegistrationError("event_started")`; Empfänger = `eligible_registrations` gefiltert nach Status/Auswahl, ohne Beantwortete; leer → `RegistrationError("no_recipients")`; Verlauf `INQUIRY` `{"inquiry_id", "question_id"}` je Empfänger (`bulk_create`, Mailversand separat wie Mitteilungen).
  - `inquiries.answered_count(question) -> tuple[int, int]` = (beantwortet, Basis): Basis = `eligible_registrations`; bei `in_form=False` nur Anmeldungen mit `INQUIRY`-Eintrag zu dieser Frage.
  - `inquiries.asked_question_ids(registration) -> set[int]`: Frage-IDs aus `INQUIRY`-Einträgen der Anmeldung.

- [ ] **Step 1: Tests:** Senden an Status `confirmed` → nur Bestätigte, Verlaufseinträge mit beiden IDs, `recipient_count`; Beantwortete übersprungen; abgesagte/unbestätigte Mail nie; Auswahl mit fremder ID → `skipped == 1`; alle beantwortet → `no_recipients`, kein `Inquiry`; nach Beginn → `event_started`; zweimal senden → zweiter Lauf erreicht nur noch Unbeantwortete (Review Focus 1); `answered_count` für sichtbare und ausgeblendete Frage; Frage mit Nachfrage löschen → `ProtectedError`.
- [ ] **Step 2–4:** FAIL → implementieren (`makemigrations registrations`, `migrate`) → `manage.py test registrations` PASS.
- [ ] **Step 5:** Commit `feat: Nachfragen senden`.

---

### Task 3: Nachfrage-Mail

**Files:**
- Create: `backend/mailing/templates/mailing/inquiry.txt`
- Modify: `backend/mailing/notify.py`, `backend/mailing/links.py`, `backend/locale/de/LC_MESSAGES/django.po` (+`.mo`)
- Test: `backend/mailing/tests/test_inquiry_mails.py` (neu)

**Interfaces:**
- Consumes: Task 2.
- Produces:
  - `links.answer_url(registration, question_id: int, index: int | None = None) -> str` = `manage_url + "?q=<id>"` bzw. `+ "&a=<index>"`.
  - Template-Konstante `INQUIRY="inquiry"`; `choose_template`: `Kind.INQUIRY` → `INQUIRY` nur wenn Status aktiv, Frage existiert, unbeantwortet und `now < starts_at`.
  - `send_messages` nimmt `Kind.INQUIRY` mit auf (gleicher Filter auf aktive Anmeldungen); `catch_up` schließt `INQUIRY` aus wie `MESSAGE`.
  - Kontext: Frage-Text, Hinweis und Optionen in `registration.language` (`option_labels(lang)`); Links: `choice` je Option `index`, `bool` „Ja“ `a=1` / „Nein“ `a=0`, bei `allow_other` „Sonstiges: …?q=<id>“; `multi`/`text` ein Link „Antworten“. Keine Anhänge.
  - Betreff „A question about %(title)s“ / „Eine Frage zu %(title)s“; Einleitung „The team of "%(title)s" has a question for you:“ / „Das Team von „%(title)s“ hat eine Frage an Sie:“.

- [ ] **Step 1: Tests:** Einfachauswahl-Mail enthält je Option `?q=<id>&a=0`, `&a=1`…, deutscher Betreff, kein Anhang; englische Anmeldung → englische Optionen; Ja/Nein `a=1`/`a=0`; `multi` ein „Antworten“-Link ohne `a=`; Antwort vor dem Versand gespeichert → kein `SentMail` (Review Focus 2); abgesagt → keine Mail; nach Beginn → keine Mail (Review Focus 3); `send_messages` verschickt Nachfrage-Einträge; zweiter Aufruf von `on_timeline` → kein zweites `SentMail`.
- [ ] **Step 2–4:** FAIL → implementieren, `.po`, `compilemessages` → `manage.py test mailing registrations` PASS.
- [ ] **Step 5:** Commit `feat: Nachfrage-Mail mit Antwort-Links`.

---

### Task 4: Öffentliche API – Fragen auf „Meine Anmeldung“ und Antworten speichern

**Files:**
- Modify: `backend/registrations/services.py`, `backend/registrations/serializers.py` (`my_registration`), `backend/registrations/api.py`, `backend/registrations/urls.py`
- Test: `backend/registrations/tests/test_api.py`, `backend/registrations/tests/test_inquiries.py`

**Interfaces:**
- Consumes: Task 1–2.
- Produces:
  - `services.answer_question(registration, question_id: int, value, *, now=None) -> Registration`: unter `_lock_event`, Anmeldung neu gelesen; `RegistrationError("not_answerable")` wenn Status nicht aktiv, `now >= starts_at` oder Frage für die Person nicht sichtbar (`in_form` oder in `asked_question_ids`); `RegistrationError("invalid_answers")` wenn Frage nicht zur Veranstaltung gehört, `_valid_answer` falsch, leerer Text/leere Liste, oder `value is None` bei Pflichtfrage. `None` entfernt den Schlüssel. Verlauf `ANSWERED` `{"question_id"}` (still).
  - `my_registration` ergänzt `"questions": [{"id", "label", "kind", "options", "option_labels", "hint", "required", "allow_other", "answer": value|null, "open": bool}]` (sichtbare Fragen in Reihenfolge; `open` = in `asked_question_ids`, unbeantwortet) und `"can_answer": bool` (Status aktiv, vor Beginn). Bestehendes `answers`-Feld bleibt.
  - `POST registrations/<token>/answers/` (`AnswerView`, Basis wie `CancelView`), Body `{"question_id", "value"}`, Antwort wie `CancelView`; `not_answerable` in `CONFLICT_CODES` (409); `invalid_answers` 400.

- [ ] **Step 1: Tests:** POST Antwort → 200, gespeichert, ein `ANSWERED`-Eintrag, kein `SentMail`; Ändern überschreibt; `null` bei freiwilliger Frage löscht, bei Pflichtfrage 400; fremde Frage-ID 400; Option nicht vorhanden 400; zwei Sonstiges-Texte 400; `""` 400 (Review Focus 5); abgesagt → 409; nach Beginn → 409; ausgeblendete, nicht gefragte Frage → 409, gefragte → 200 (Review Focus 4); GET mit `?q=1&a=0` ändert nichts; `my_registration.questions` enthält offene Nachfrage mit `open: true`, nach Antwort `false`.
- [ ] **Step 2–4:** FAIL → implementieren → `manage.py test registrations` PASS.
- [ ] **Step 5:** Commit `feat: Antworten auf „Meine Anmeldung“ speichern`.

---

### Task 5: Öffentliche Oberfläche

**Files:**
- Modify: `frontend/src/public/api.ts`, `frontend/src/public/components/QuestionField.tsx`, `RegistrationForm.tsx`, `frontend/src/public/pages/MyRegistration.tsx`, `frontend/src/public/locales/*`, `frontend/src/public/lib/errors.ts`
- Create: `frontend/src/public/lib/answers.ts`, `frontend/src/public/lib/answers.test.ts`

**Interfaces:**
- Consumes: Task 4 JSON.
- Produces:
  - `answer(token, lang, questionId: number, value: AnswerValue | null)` in `public/api.ts` (POST wie `cancel`).
  - `answers.ts`: `type AnswerValue = string | string[] | boolean`; `preselect(question, a: string | null): AnswerValue | null` (`choice`: Option per Index, `bool`: `"1"`→true/`"0"`→false, sonst null; ungültiger Index → null); `questionIntent(search: string): {questionId: number; a: string | null} | null`; `splitOther(question, value): {selected: …; other: string}` / `joinOther(...)` für die Anzeige von „Sonstiges“; `isEmptyAnswer(value): boolean`.
  - `QuestionField` zeigt bei `allow_other` die Wahl „Other:“ mit Textfeld (de „Sonstiges:“), auch im Anmeldeformular.
  - Seite: Block „Please answer“ (de „Bitte beantworten“) ganz oben mit offenen Fragen (je Frage `QuestionField` + „Submit“/„Absenden“); `?q=&a=` scrollt und wählt vor, ohne zu speichern; beantwortete Fragen unter den bestehenden Angaben mit „Change“/„Ändern“ (nur bei `can_answer`); Hinweis nach Speichern „Thank you, your answer has been saved.“ / „Danke, Ihre Antwort ist gespeichert.“; Fehler `not_answerable` mit Text.

- [ ] **Step 1: Tests** (`answers.test.ts`): `preselect` für `choice` Index 1 → zweite Option, Index 9 → null, `bool` `"1"`/`"0"`, `multi`/`text` → null; `questionIntent("?q=12&a=1")` → `{questionId: 12, a: "1"}`, `"?q=x"` → null; `splitOther` erkennt freien Text bei `choice` und `multi`; `isEmptyAnswer("  ")`, `[]` → true.
- [ ] **Step 2–4:** `npm test` FAIL → implementieren → PASS; `npx tsc -b`; `npm run check:bundle`; `npm run check:dialogs`.
- [ ] **Step 5:** Commit `feat: Nachfragen auf „Meine Anmeldung“ beantworten`.

---

### Task 6: Verwaltungs-API

**Files:**
- Create: `backend/manage/views/inquiries.py`
- Modify: `backend/manage/urls.py`, `backend/manage/views/registrations.py` (Sammelaktion), `backend/manage/views/events.py` (Frage löschen, Zählung in Fragenliste), `backend/manage/errors.py`
- Test: `backend/manage/tests/test_inquiries.py` (neu), `backend/manage/tests/test_questions.py`

**Interfaces:**
- Consumes: Task 2 (`send_inquiry`, `answered_count`), `messages.message_stats`-Muster für Versandzahlen.
- Produces:
  - `GET events/<pk>/questions/<qid>/inquiries/` → `[{id, created_at, author_name, audience, statuses, recipient_count, sent_count}]`; `POST` dort mit `{audience, statuses?, ids?}` → 201 `{inquiry, skipped}`; Fehler `no_recipients`, `event_started` (409), ungültige Statuswerte 400 wie bei Mitteilungen. Rechte: lesen wie Fragenliste, senden mit `get_writable_event`.
  - Fragenliste liefert je Frage `answered: int`, `answer_base: int` (aus `answered_count`).
  - Frage löschen mit Nachfrage → 409 `question_has_inquiries`.
  - Sammelaktion: `POST registrations/bulk/` mit `{"action": "inquiry", "question_id", "ids"}` → `send_inquiry(..., audience=SELECTED)`; Antwort `{sent, skipped}`.

- [ ] **Step 1: Tests:** Senden nach Status → 201, Einträge; Fremde → 404; Leserolle → 403 wie bei Mitteilungen; alle beantwortet → 409 `no_recipients`; nach Beginn → 409 `event_started`; Liste zeigt `recipient_count`; Fragenliste `answered`/`answer_base`; Löschen mit Nachfrage → 409; Sammelaktion mit drei IDs, eine beantwortet → `skipped == 1`.
- [ ] **Step 2–4:** FAIL → implementieren → `manage.py test manage` PASS.
- [ ] **Step 5:** Commit `feat: Nachfragen in der Verwaltungs-API`.

---

### Task 7: Verwaltungsoberfläche

**Files:**
- Create: `frontend/src/lib/inquiries.ts`, `frontend/src/lib/inquiries.test.ts`
- Modify: `frontend/src/api/types.ts`, `frontend/src/api/manage.ts`, `frontend/src/components/QuestionFields.tsx`, `frontend/src/pages/events/EventQuestions.tsx`, `EventParticipants.tsx`, `frontend/src/lib/timeline.ts`, `frontend/src/lib/errors.ts` (+Test), `frontend/src/locales/de/translation.json`

**Interfaces:**
- Consumes: Task 6 JSON, Task 1 Felder.
- Produces:
  - `inquiries.ts`: `answeredText(answered: number, base: number, t): string` („{{answered}} of {{base}} answered“ / „{{answered}} von {{base}} haben geantwortet“); `defaultInquiryStatuses(): Status[]` = `["confirmed", "waitlisted"]`; `canSendInquiry(event): boolean` (`now < starts_at`, nicht schreibgeschützt).
  - Fragen-Editor: Schalter „Show in registration form“ / „Im Anmeldeformular zeigen“ und „Allow 'Other' with free text“ / „„Sonstiges“ mit Freitext erlauben“ (nur bei `choice`/`multi`), auch für Fragenvorlagen.
  - Fragenseite: je Frage Stand, Knopf „Send as follow-up question“ / „Als Nachfrage senden“, Dialog mit Statusauswahl (Vorgabe `defaultInquiryStatuses`), Hinweis „People who already answered will not receive a mail.“ / „Wer schon geantwortet hat, bekommt keine Mail.“, Rückfrage `useConfirm()`; Liste bisheriger Nachfragen.
  - Teilnehmerliste: Sammelaktion „Send follow-up question“ / „Nachfrage senden“ mit Fragenauswahl.
  - `timeline.ts`: `inquiry` („Follow-up question sent“ / „Nachfrage gesendet“), `answered` („Answer given“ / „Antwort gegeben“), jeweils mit Fragetext, falls vorhanden; `errors.ts`: `no_recipients` (falls neu), `event_started`, `question_has_inquiries`, `allow_other_kind`.

- [ ] **Step 1: Tests:** `answeredText(34, 50)` de/en; `defaultInquiryStatuses`; `canSendInquiry` vor/nach Beginn; `errors.test.ts` für die neuen Codes ohne Rohcode.
- [ ] **Step 2–4:** FAIL → implementieren → `npm test`, `npx tsc -b`, `npm run check:dialogs` PASS.
- [ ] **Step 5:** Commit `feat: Nachfragen in der Verwaltung`.

---

### Abschluss

- [ ] Volle Prüfung: `manage.py test`, `ruff check .`, `npm test`, `npx tsc -b`, `npm run check:dialogs`, `npm run check:bundle`.
- [ ] Nachlese `docs/superpowers/plans/2026-12-02-ticketbar-plan-2d-nachlese.md`.
