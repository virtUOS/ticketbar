# ticketBAR Plan 2a – Mitteilungen an Teilnehmende – Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Das Team einer Veranstaltung schickt Mitteilungen (de, optional en) an Statusgruppen oder an Ausgewählte. Sie werden im Hintergrund gemailt, im Verlauf vermerkt und auf „Meine Anmeldung“ gezeigt, auch für Nachzügler.

**Architecture:** Ein neues Modell `registrations.Message` hält Text und Zielgruppe. Das Senden schreibt unter der Sperre der Veranstaltung je Empfänger einen `TimelineEntry(kind="message")`, **ohne** `on_commit`-Mail. Ein neuer `tick`-Schritt `messages` verschickt die offenen Einträge über `notify.on_timeline` (Schlüssel `tl:<id>`). Die Sichtbarkeit auf „Meine Anmeldung“ ergibt sich aus zugestellten Einträgen und aus Statusmitteilungen, die zum aktuellen Status passen.

**Tech Stack:** Django/DRF, modeltranslation, PostgreSQL; React/Vite/TypeScript, `@basicbar/ui` (`TranslatableField`), vitest.

**Spec:** `docs/superpowers/specs/2026-11-26-ticketbar-mitteilungen-design.md`

## Global Constraints

- Branch `feature/stufe2-mitteilungen`, nie auf `main`. Commits mit Trailer `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`, Dateien einzeln stagen.
- SPDX-Header (`Apache-2.0`, `Copyright 2026 Universität Osnabrück (virtUOS)`) in jeder neuen Quelldatei.
- **Jede Mail entsteht aus einem Verlaufseintrag, Schlüssel `tl:<id>`** (höchstens einmal versendet).
- **Ein GET ändert nie Zustand.** Senden nur per POST.
- **Platzentscheidungen und Empfängerermittlung unter `select_for_update()` der Veranstaltung.**
- Nur das Team der Veranstaltung (`get_managed_event` / `get_writable_event`), nie bloße Mitgliedschaft in der Einrichtung.
- Zielstatus: nur `confirmed`, `pending`, `waitlisted`. Bei `require_email_verification` nur Anmeldungen mit `email_verified_at`.
- Längen: Betreff max. **200**, Text max. **5000** Zeichen; Deutsch Pflicht; Englisch **beide oder keins**.
- Reiner Text: kein HTML in Mail und UI (Zeilenumbrüche via `whitespace-pre-wrap`), keine Anhänge, kein ICS.
- Kein Bearbeiten und kein Löschen von Mitteilungen über die API.
- Fehler als `{"code","fields"?}`, im UI nur über `errorText`/`ErrorNote`. Rückfragen nur per `useConfirm()`.
- UI-Texte: Englisch als i18n-Key, Deutsch in `src/locales/de/translation.json` (Sie-Form); öffentliches Bundle: eigene Locales unter `src/public/locales/`, Import-Grenze, Budget 120 KiB gzip.
- Jede Seite hat `intro` am `PageHeader`.

## Review Focus

1. **Statuswechsel nach dem Versand:** Wer eine Mitteilung bekommen hat und später absagt, sieht sie weiter. Eine Person von der Nachrückerliste, die auf Bestätigt nachrückt, sieht ab dann die Mitteilung an „Bestätigt“, aber ohne Mail. Test in Task 1.
2. **Abgesagt zwischen Senden und `tick`:** Kein Mailversand an eine inzwischen abgesagte Anmeldung, und der Eintrag blockiert den Lauf nicht dauerhaft. Test in Task 3.
3. **Doppelte `tick`-Läufe oder Absturz mitten im Versand:** Keine Doppelmail (`send_once`), der nächste Lauf macht weiter. Test in Task 3.
4. **Halb ausgefülltes Englisch** (nur Betreff oder nur Text) → Feldfehler, nichts gespeichert. **Null Empfänger** → `no_recipients`, nichts gespeichert. Test in Task 4.
5. **Fremde oder ungültige IDs bei „Ausgewählte“** (andere Veranstaltung, abgesagt, unbestätigt) werden übersprungen und gezählt, nie angeschrieben. Test in Task 2.

---

## Dateiübersicht

- `backend/registrations/models.py`: `Message`, `TimelineEntry.Kind.MESSAGE`; neue Datei `backend/registrations/translation.py`; Migration.
- `backend/registrations/messages.py` (neu, reine Abfragen und Service): `eligible_registrations`, `visible_messages`, `send_message`, `sent_count`.
- `backend/registrations/retention.py`: Mitteilungen beim Löschen mit entfernen.
- `backend/mailing/notify.py`, `backend/mailing/templates/mailing/message.txt`, `_messages_hint.txt`, `confirmed.txt`/`pending.txt`/`waitlisted.txt`, `common/management/commands/tick.py`, `backend/locale/de/LC_MESSAGES/django.po` (+ `.mo`).
- `backend/manage/views/messages.py`, `backend/manage/serializers/messages.py` (neu), `backend/manage/urls.py`.
- `backend/registrations/serializers.py` (`my_registration`).
- Frontend: `api/types.ts`, `api/manage.ts`, `pages/events/EventMessages.tsx` (neu), `EventEditor.tsx` (Reiter), `main.tsx` (Route), `EventParticipants.tsx` (Sammelaktion), `lib/timeline.ts`, `lib/messages.ts` (neu, mit Test), `lib/errors.ts`, `locales/de/translation.json`; öffentlich: `public/lib/registration.ts`, `public/pages/MyRegistration.tsx`, `public/locales/*`.

---

### Task 1: Modell, Sichtbarkeit, Löschfrist

**Files:**
- Modify: `backend/registrations/models.py`, `backend/registrations/retention.py`
- Create: `backend/registrations/translation.py`, `backend/registrations/messages.py`, Migration `backend/registrations/migrations/00xx_message.py`
- Test: `backend/registrations/tests/test_messages.py` (neu), `backend/registrations/tests/test_retention.py`

**Interfaces:**
- Produces:
  - `registrations.models.Message(event FK Event CASCADE related_name="messages", subject CharField(200), body TextField, audience CharField choices Audience{STATUSES="statuses", SELECTED="selected"}, statuses JSONField(default=list), author FK User SET_NULL null related_name="+", recipient_count PositiveIntegerField(default=0), created_at DateTimeField(default=timezone.now))`, `Meta.ordering = ["-created_at", "-id"]`. modeltranslation: `subject`, `body` → `subject_de/_en`, `body_de/_en`.
  - `Message.text(lang) -> tuple[str, str]`: `(subject, body)` in `lang`; wenn `lang != "de"` und `subject_<lang>` leer, die deutsche Fassung.
  - `TimelineEntry.Kind.MESSAGE = "message"` (Label „Message“), `data = {"message_id": int}`.
  - `MESSAGE_STATUSES = (CONFIRMED, PENDING, WAITLISTED)` in `registrations/messages.py`.
  - `eligible_registrations(event) -> QuerySet[Registration]`: Status in `MESSAGE_STATUSES`, bei `event.require_email_verification` nur `email_verified_at__isnull=False`.
  - `visible_messages(registration) -> QuerySet[Message]`: Mitteilungen der Veranstaltung mit `MESSAGE`-Eintrag dieser Anmeldung **oder** (`audience == statuses` und `registration.status` in `statuses` und die Anmeldung gehört zu `eligible_registrations`); neueste zuerst, ohne Duplikate.

- [ ] **Step 1: Failing tests** in `test_messages.py`:
  - `test_text_falls_back_to_german`: `Message(subject_de="Hallo", body_de="Text")` → `text("en") == ("Hallo", "Text")`; mit `subject_en="Hi", body_en="Body"` → `("Hi", "Body")`.
  - `test_eligible_excludes_cancelled_rejected_unverified`: Event mit `require_email_verification=True`; bestätigte verifizierte, vorläufige verifizierte, Nachrücker verifiziert, bestätigte unverifizierte, abgesagte, abgelehnte → genau die drei verifizierten.
  - `test_visible_status_message_for_latecomer`: Statusmitteilung an `["confirmed"]` vor der Anmeldung angelegt (ohne Eintrag) → für eine später bestätigte Anmeldung sichtbar; für eine Nachrücker-Anmeldung nicht; nach Statuswechsel auf `confirmed` sichtbar.
  - `test_visible_selected_only_for_recipients`: `audience="selected"` mit Eintrag für A → sichtbar für A, nicht für B (gleicher Status).
  - `test_delivered_message_stays_after_cancel`: A hat Eintrag, Status danach `cancelled` → weiter sichtbar; eine reine Statusmitteilung ohne Eintrag für A → nicht mehr sichtbar.
  - `test_visible_newest_first_no_duplicates`: Statusmitteilung mit Eintrag für A erscheint genau einmal; zwei Mitteilungen in der Reihenfolge neueste zuerst.
- [ ] **Step 2:** `docker compose exec backend python manage.py test registrations.tests.test_messages` → FAIL (Import).
- [ ] **Step 3:** Modell, `translation.py` (`@register(Message)` mit `fields = ("subject", "body")`), Kind, Migration (`makemigrations registrations`), `messages.py` mit den beiden Abfragen.
- [ ] **Step 4:** Test in `test_retention.py`: `test_purge_deletes_messages`: nach `purge_event` hat die Veranstaltung keine `Message` mehr. In `purge_event` `Message.objects.filter(event=event).delete()` ergänzen.
- [ ] **Step 5:** Tests grün; `docker compose exec backend python manage.py makemigrations --check` sauber.
- [ ] **Step 6: Commit** `feat(registrations): Mitteilungen – Modell und Sichtbarkeit`.

### Task 2: Senden (Service)

**Files:**
- Modify: `backend/registrations/messages.py`
- Test: `backend/registrations/tests/test_messages.py`

**Interfaces:**
- Consumes: Task 1.
- Produces:
  - `send_message(event, *, author, texts: dict[str, str], audience: str, statuses: list[str] | None = None, ids: list[int] | None = None) -> tuple[Message, int]` (Mitteilung, Zahl der übersprungenen IDs). `texts` hat die Schlüssel `subject_de`, `body_de`, `subject_en`, `body_en` (validiert durch den Aufrufer).
  - Wirft `registrations.services.RegistrationError("no_recipients")`, wenn niemand übrig bleibt; dann wird nichts gespeichert.
  - Ablauf: `transaction.atomic()` → Sperre der Veranstaltung (`_lock_event` aus `services`) → Empfänger = `eligible_registrations(event)` gefiltert nach `status__in=statuses` bzw. `pk__in=ids` → `Message` anlegen mit `recipient_count` → je Empfänger `TimelineEntry.objects.create(kind=MESSAGE, actor=author, data={"message_id": m.pk})`, **ohne** `on_commit`-Versand (nicht `_add_timeline` benutzen) → `skipped = len(set(ids)) - Empfängerzahl` (bei `statuses` 0).
  - `sent_count(message) -> int`: Zahl der `SentMail` mit `sent_at` nicht leer und Schlüssel `tl:<id>` der `MESSAGE`-Einträge dieser Mitteilung.

- [ ] **Step 1: Failing tests:**
  - `test_send_to_statuses_creates_entries_no_mail`: 2 bestätigt, 1 vorläufig, 1 Nachrücker; `statuses=["confirmed","pending"]` → `recipient_count == 3`, 3 Einträge `kind="message"` mit `data["message_id"]`, `actor == author`, `len(mail.outbox) == 0` auch nach `self.captureOnCommitCallbacks(execute=True)`.
  - `test_send_selected_skips_foreign_and_inactive`: IDs = [aktiv A, abgesagt B, Anmeldung einer anderen Veranstaltung C, nicht existierend 999999, A doppelt] → 1 Empfänger, `skipped == 3`.
  - `test_send_no_recipients_saves_nothing`: Nur abgesagte Anmeldungen → `RegistrationError` mit `code == "no_recipients"`, `Message.objects.count() == 0`.
  - `test_sent_count`: nach Senden 0; nach `SentMail`-Zeile mit `sent_at` für einen Eintrag → 1.
- [ ] **Step 2:** Tests laufen lassen → FAIL.
- [ ] **Step 3:** `send_message` und `sent_count` implementieren.
- [ ] **Step 4:** Tests grün.
- [ ] **Step 5: Commit** `feat(registrations): Mitteilungen senden`.

### Task 3: Mail und Hintergrundversand

**Files:**
- Modify: `backend/mailing/notify.py`, `backend/common/management/commands/tick.py`, `backend/mailing/templates/mailing/{confirmed,pending,waitlisted}.txt`, `backend/locale/de/LC_MESSAGES/django.po` (+ `.mo`, wie im Projekt üblich mit `makemessages`/`compilemessages`)
- Create: `backend/mailing/templates/mailing/message.txt`, `backend/mailing/templates/mailing/_messages_hint.txt`
- Test: `backend/mailing/tests/test_messages.py` (neu)

**Interfaces:**
- Consumes: `Message.text`, `visible_messages`, `send_message` (Tasks 1–2).
- Produces:
  - `choose_template`: `Kind.MESSAGE` → `"message"`, wenn `registration.status in ACTIVE`, sonst `None`.
  - `on_timeline` für `"message"`: Betreff `f"{event.title}: {subject}"`, Kontext zusätzlich `message_body`. Kein ICS. Für die Vorlagen `confirmed`/`pending`/`waitlisted` Kontext `has_messages = visible_messages(registration).exists()`.
  - `catch_up` schließt `Kind.MESSAGE` aus (eigener Schritt).
  - `send_messages(days=30, limit=500) -> int`: `MESSAGE`-Einträge der letzten `days` Tage ohne `SentMail` (Schlüssel `tl:<id>`), älteste zuerst, höchstens `limit`, je Eintrag `on_timeline_id`; zählt versendete wie `catch_up`. Einträge, die `None` liefern (Anmeldung nicht mehr aktiv), werden nur übersprungen.
  - `tick`: neuer Schritt `("messages", lambda: notify.send_messages())` direkt vor `catch_up`.
- Mailtexte (Englisch als msgid, Deutsch in `django.po`):
  - `message.txt`: `Hello {{ name }},` / Leerzeile / `{{ message_body }}` / Leerzeile / `This message comes from the team of the event "{{ title }}".` (de: `Diese Mitteilung kommt vom Team der Veranstaltung „{{ title }}“.`) / Footer.
  - `_messages_hint.txt` (nur wenn `has_messages`): `The team has posted notes about this event; see "My registration".` (de: `Das Team hat Hinweise zu dieser Veranstaltung veröffentlicht, siehe „Meine Anmeldung“.`), eingebunden vor dem Footer.

- [ ] **Step 1: Failing tests** (`mailing/tests/test_messages.py`):
  - `test_tick_step_sends_message_in_language`: Anmeldungen de und en; Mitteilung mit en-Fassung; `send_messages()` → 2 Mails; die englische hat Betreff `"<Titel>: Hi"` und `Body` im Text; die deutsche `"<Titel>: Hallo"`; `reply_to == [Kontaktadresse]`; keine Anlage.
  - `test_message_without_english_uses_german`: en-Anmeldung, nur de → deutscher Betreff und Text.
  - `test_send_messages_idempotent`: `send_messages()` zweimal → Mails nur einmal; Rückgabe beim zweiten Mal 0.
  - `test_cancelled_before_tick_gets_no_mail`: nach `send_message` Anmeldung absagen (Service), dann `send_messages()` → keine Mitteilungsmail an sie; ein dritter Lauf wirft keinen Fehler.
  - `test_catch_up_skips_messages`: `catch_up()` verschickt keine `MESSAGE`-Einträge.
  - `test_confirmation_mentions_messages`: Statusmitteilung an `confirmed` vorhanden; neue Anmeldung (bestätigt) → Bestätigungsmail enthält den Hinweissatz; ohne Mitteilung nicht.
- [ ] **Step 2:** Tests → FAIL.
- [ ] **Step 3:** Implementieren, Übersetzungen ergänzen.
- [ ] **Step 4:** Tests grün; vorhandene Mailtests (`mailing`, `registrations`) weiter grün.
- [ ] **Step 5: Commit** `feat(mailing): Mitteilungen im Hintergrund versenden`.

### Task 4: Verwaltungs-API

**Files:**
- Create: `backend/manage/views/messages.py`, `backend/manage/serializers/messages.py`
- Modify: `backend/manage/urls.py`
- Test: `backend/manage/tests/test_messages.py` (neu)

**Interfaces:**
- Consumes: `send_message`, `sent_count`, `eligible_registrations`, `MESSAGE_STATUSES`; `TranslatedColumnsMixin` aus `manage/serializers/events.py`.
- Produces (alle unter `/api/manage/`):
  - `GET events/<pk>/messages/` (`get_managed_event`) → `{"counts": {"confirmed": n, "pending": n, "waitlisted": n}, "messages": [ListEntry]}`. `counts` = Empfangsberechtigte je Status (`eligible_registrations`).
    `ListEntry = {id, created_at, subject_de, audience, statuses, recipient_count, sent_count, author_name}`.
  - `GET events/<pk>/messages/<mid>/` → `ListEntry` + `subject_en, body_de, body_en, recipients: [{registration_id, name, status, mailed: bool}]` (Empfänger = Anmeldungen mit `MESSAGE`-Eintrag dieser Mitteilung, nach Name).
  - `POST events/<pk>/messages/` (`get_writable_event`) mit `{subject_de, body_de, subject_en?, body_en?, audience, statuses?, ids?}` → 201 `{"message": ListEntry, "skipped": n}`.
  - Validierung (`MessageInputSerializer`): `subject_*` max 200, `body_*` max 5000, de Pflicht (Fehlercode `required`), en: genau eines gefüllt → `{"subject_en": ["required"]}` bzw. `{"body_en": ["required"]}`; `audience` ∉ {statuses, selected} → `{"audience": ["invalid"]}`; bei `statuses`: nichtleere Liste ⊆ `MESSAGE_STATUSES`, sonst `{"statuses": ["invalid"]}`; bei `selected`: `ids` wie `RegistrationBulkView` (1..`BULK_MAX` Ganzzahlen), sonst `{"ids": ["invalid"]}`.
  - `RegistrationError("no_recipients")` → `ApiError("no_recipients", status=409)`.
  - Keine PUT/PATCH/DELETE-Methode (405).

- [ ] **Step 1: Failing tests** (Basis `manage/tests/base.py`):
  - `test_team_sends_and_lists`: Teammitglied POST an `["confirmed"]` → 201, `recipient_count`; GET Liste enthält Eintrag mit `sent_count == 0`, `author_name`; `counts` stimmen.
  - `test_member_of_organizer_without_team_gets_404`: Mitglied der Einrichtung, nicht im Team → GET und POST 404.
  - `test_partial_english_rejected`: nur `subject_en` → 400, `fields == {"body_en": ["required"]}`, keine `Message`.
  - `test_no_recipients_409`: keine Empfänger → 409 `{"code": "no_recipients"}`.
  - `test_invalid_status_and_audience`: `statuses=["cancelled"]` → `fields.statuses`; `audience="all"` → `fields.audience`; `statuses=[]` → `fields.statuses`.
  - `test_selected_reports_skipped`: IDs [aktiv, abgesagt] → `skipped == 1`.
  - `test_detail_shows_recipients_and_texts`; `test_cancelled_event_409` (`event_cancelled`); `test_no_patch_or_delete` (405).
- [ ] **Step 2:** → FAIL.
- [ ] **Step 3:** Views, Serializer, URLs.
- [ ] **Step 4:** Tests grün; `ruff check .` sauber.
- [ ] **Step 5: Commit** `feat(manage): API für Mitteilungen`.

### Task 5: Mitteilungen auf „Meine Anmeldung“

**Files:**
- Modify: `backend/registrations/serializers.py`, `frontend/src/public/lib/registration.ts`, `frontend/src/public/pages/MyRegistration.tsx`, `frontend/src/public/locales/de/*.json` (und `en`, falls dort Keys gepflegt werden)
- Test: `backend/registrations/tests/test_api.py`, `frontend/src/public/pages/MyRegistration.test.tsx` (neu, falls noch kein Test existiert; sonst ergänzen)

**Interfaces:**
- Consumes: `visible_messages`, `Message.text`.
- Produces: `my_registration(...)["messages"] = [{"id", "subject", "body", "created_at"}]` in `registration.language`, neueste zuerst. Kein Autor. Typ `MyRegistration.messages: { id: number; subject: string; body: string; created_at: string }[]`.

- [ ] **Step 1: Failing tests:**
  - Backend `test_my_registration_lists_messages`: en-Anmeldung, zwei Mitteilungen (eine nur de) → zwei Einträge, neueste zuerst, englischer bzw. deutscher Text, kein Schlüssel `author`.
  - Frontend: mit `messages` → Überschrift „Mitteilungen“ (de) bzw. „Messages“ und Text mit Zeilenumbruch; mit leerer Liste → kein Abschnitt.
- [ ] **Step 2:** → FAIL.
- [ ] **Step 3:** Feld ergänzen. Abschnitt `<section aria-labelledby="messages-h">` zwischen Veranstaltung und „Your details“; je Mitteilung Datum (`time`), Betreff fett, Text `whitespace-pre-wrap break-words`. Kein HTML-Rendering.
- [ ] **Step 4:** Backend- und Frontend-Tests grün; `npm run check:bundle` unter Budget.
- [ ] **Step 5: Commit** `feat(public): Mitteilungen auf Meine Anmeldung`.

### Task 6: Reiter „Mitteilungen“ im Editor

**Files:**
- Create: `frontend/src/pages/events/EventMessages.tsx`, `frontend/src/lib/messages.ts`, `frontend/src/lib/messages.test.ts`
- Modify: `frontend/src/api/types.ts`, `frontend/src/api/manage.ts`, `frontend/src/pages/events/EventEditor.tsx` (`TABS`: `{ path: "mitteilungen", label: "Messages" }` nach „Participants“), `frontend/src/main.tsx` (Route `mitteilungen`), `frontend/src/lib/errors.ts` (`no_recipients`), `frontend/src/locales/de/translation.json`

**Interfaces:**
- Consumes: API aus Task 4.
- Produces:
  - `manage.ts`: `listMessages(eventId) -> Promise<MessageList>`, `getMessage(eventId, id) -> Promise<MessageDetail>`, `sendMessage(eventId, input: MessageInput) -> Promise<{ message: MessageEntry; skipped: number }>`.
  - Typen `MessageEntry`, `MessageDetail`, `MessageList = { counts: Record<"confirmed"|"pending"|"waitlisted", number>; messages: MessageEntry[] }`, `MessageInput`.
  - `lib/messages.ts`: `recipientTotal(counts, statuses: string[]) -> number`; `englishIncomplete(form) -> "subject_en" | "body_en" | null`; `progressLabel(entry, t) -> string | null` (z. B. „wird verschickt (12 von 23)“ solange `sent_count < recipient_count`, sonst `null`).
  - Formular-Komponente `MessageForm({ eventId, target: { kind: "statuses"; counts } | { kind: "selected"; ids: number[] }, onSent, onCancel })`, exportiert für Task 7.
- Texte (en-Key → de):
  - `intro`: „Send a note to the people registered for this event. Everyone who later registers in a chosen group sees it on “My registration”.“ → „Schicken Sie den Angemeldeten einen Hinweis. Wer sich später in einer gewählten Gruppe anmeldet, sieht ihn auf „Meine Anmeldung“.“
  - Bestätigung: Titel „Send message?“ → „Mitteilung senden?“; Text „The message goes to {{count}} people by e-mail and cannot be withdrawn.“ → „Die Mitteilung geht per Mail an {{count}} Personen und lässt sich nicht zurückholen.“
  - Nach dem Senden: „Will be sent to {{count}} people within the next few minutes.“ → „Wird in den nächsten Minuten an {{count}} Personen verschickt.“; bei `skipped > 0` zusätzlich „{{count}} selected people were skipped (cancelled, declined or e-mail not confirmed).“ → „{{count}} ausgewählte Personen wurden übersprungen (abgesagt, abgelehnt oder Mail nicht bestätigt).“
  - `no_recipients` → „Nobody in the chosen groups can receive this message.“ → „In den gewählten Gruppen kann niemand diese Mitteilung erhalten.“

- [ ] **Step 1: Failing tests** `lib/messages.test.ts`: `recipientTotal({confirmed:21,pending:2,waitlisted:4}, ["confirmed","pending"]) === 23`; `englishIncomplete` für (nur Betreff → `"body_en"`, nur Text → `"subject_en"`, beide/keins → `null`, Leerzeichen zählt als leer); `progressLabel` für 12/23 → enthält „12“ und „23“, für 23/23 → `null`.
- [ ] **Step 2:** → FAIL.
- [ ] **Step 3:** Hilfsfunktionen, API, Seite: Liste (Datum, Betreff, Zielgruppe bzw. „an n Ausgewählte“, Empfängerzahl, Autor, Fortschritt), „Neue Mitteilung“ öffnet `MessageForm` mit Status-Checkboxen inkl. Zahlen (Bestätigt und Vorläufig vorausgewählt) und dem Satz „Auch wer später dazukommt, sieht die Mitteilung auf „Meine Anmeldung“.“, zwei `TranslatableField` (Betreff, Text mehrzeilig), Button „An {{count}} Personen senden“ (deaktiviert bei 0 oder unvollständigem Deutsch/Englisch), `useConfirm()` vor dem Senden; Klick auf eine Zeile zeigt das Detail (beide Fassungen, Empfänger mit Status und „verschickt“). Bei gesperrter oder abgesagter Veranstaltung kein „Neue Mitteilung“.
- [ ] **Step 4:** `npx tsc -b`, `npm test`, `npm run check:dialogs` grün.
- [ ] **Step 5: Commit** `feat(frontend): Reiter Mitteilungen`.

### Task 7: Teilnehmerliste und Verlauf

**Files:**
- Modify: `frontend/src/pages/events/EventParticipants.tsx`, `frontend/src/lib/timeline.ts`, `frontend/src/lib/timeline.test.ts`, `backend/manage/serializers/registrations.py` (`timeline_entry`), `frontend/src/locales/de/translation.json`
- Test: `backend/manage/tests/test_registrations.py`, `frontend/src/lib/timeline.test.ts`

**Interfaces:**
- Consumes: `MessageForm` (Task 6).
- Produces: `timeline_entry` ergänzt bei `kind == "message"` `data.subject` (deutscher Betreff, leer wenn die Mitteilung fehlt); `describeTimeline` → Titel „Message“ → „Mitteilung“ mit Detail = Betreff.

- [ ] **Step 1: Failing tests:** Backend `test_detail_timeline_shows_message_subject`; Frontend `describeTimeline({kind:"message", data:{message_id:1, subject:"Laptop"}})` → Titel „Message“, Details `["Laptop"]`.
- [ ] **Step 2:** → FAIL.
- [ ] **Step 3:** Serializer und `describeTimeline`. In der Sammelleiste der Teilnehmerliste neuer Knopf „Message to selected“ → „Mitteilung an Ausgewählte“; er öffnet `MessageForm` mit `target={kind:"selected", ids}` (Zeile „An: {{count}} ausgewählte Personen“). Nach dem Senden Meldung wie in Task 6, Auswahl bleibt.
- [ ] **Step 4:** Alle Tests grün (`manage.py test`, `npm test`, `tsc -b`, `check:dialogs`, `ruff`).
- [ ] **Step 5: Commit** `feat(frontend): Mitteilung an Ausgewählte, Verlauf`.
