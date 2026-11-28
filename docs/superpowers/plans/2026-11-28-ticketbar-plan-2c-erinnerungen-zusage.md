# ticketBAR Plan 2c – Erinnerungen, Teilnahme zusagen, Kalenderknöpfe – Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Bestätigte bekommen Erinnerungsmails; das Team kann je Veranstaltung „Teilnahme zusagen“ einschalten (Anfrage, Nachfassen, Frist, automatische Freigabe mit Nachrücken); Kalenderknöpfe (Google, Outlook, Kalenderdatei) auf „Meine Anmeldung“ und in Mails.

**Architecture:** Ansatz A des Designs: Status bleibt `confirmed`; die Anmeldung bekommt `attendance_requested_at`, `attendance_due_at`, `attendance_confirmed_at`. Reine Zeitrechnung in `registrations/attendance.py` (ohne Django-Modellzugriff), Zustandsänderungen in `services.py` unter `select_for_update()` der Veranstaltung, Erinnerungen in `registrations/reminders.py`. Neue `tick`-Schritte schreiben Verlaufseinträge; Mails entstehen daraus über `notify.on_timeline` (`tl:<id>`). Kalender-Links baut das Backend (`mailing/calendar_links.py`) für Mails und API.

**Tech Stack:** Django/DRF, PostgreSQL; React/Vite/TypeScript, `@basicbar/ui`, vitest.

**Spec:** `docs/superpowers/specs/2026-11-27-ticketbar-erinnerungen-zusage-design.md`

## Global Constraints

- Branch `feature/erinnerungen-zusage`, nie auf `main`. Commits mit Trailer `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`, Dateien einzeln stagen.
- SPDX-Header (`Apache-2.0`, `Copyright 2026 Universität Osnabrück (virtUOS)`) in jeder neuen Quelldatei.
- **Jede Mail entsteht aus einem Verlaufseintrag, Schlüssel `tl:<id>`** (höchstens einmal versendet).
- **Ein GET ändert nie Zustand.** Knöpfe in Mails öffnen „Meine Anmeldung“ (`?attend=1` / `?attend=0`), gespeichert wird per POST.
- **Platzentscheidungen (Freigabe, Nachrücken) und das Setzen von Fristen nur unter `select_for_update()` der Veranstaltung.** Platzvergabe-Kern (`registrations/engine/`) bleibt unverändert.
- „n Tage vor Beginn“ = `event.starts_at − timedelta(days=n)` (Beginn = erster Tag).
- Vorgaben: Erinnerungen `[7, 1]`; Zusage aus; Anfrage **5**, Frist **2** Tage vor Beginn.
- Regeln: Erinnerungen 0–3 verschiedene ganze Zahlen 1–60; Anfrage 1–60; Frist 1–59; Anfrage > Frist.
- Mindestfristen: verspätete Anfrage `now + 48 h`, nach Bestätigung durch Nachrücken/Team und nach Verschieben des Beginns `now + 24 h`; liegt die Frist nicht vor `starts_at`, ist keine Zusage nötig.
- Nachfassen 24 h vor Frist, nur wenn `attendance_requested_at <= attendance_due_at − 48 h`.
- Anfrage, Nachfassen, Erinnerungen nur bei Status `published`; Freigaben bei `published` und `paused`.
- Empfänger nur `confirmed` mit bestätigter Mail (bzw. `require_email_verification` aus).
- Kalenderdatei nur an Bestätigung/Änderung/Absage (wie heute), nicht an Erinnerung/Anfrage.
- Fehler als `{"code","fields"?}`, im UI nur über `errorText`/`errorMessage`; Rückfragen nur per `useConfirm()` (Verwaltung) bzw. bestehendem Dialog (öffentlich).
- UI-Texte: Englisch als i18n-Key, Deutsch in `src/locales/de/translation.json` (Sie-Form); öffentliches Bundle: `src/public/locales/`, Import-Grenze, Budget 120 KiB gzip; Links zu Google/Outlook nur als `<a>` (kein Aufruf vor Klick).
- Backend-Mailtexte Deutsch in `backend/locale/de/LC_MESSAGES/django.po` (+ `compilemessages`).

## Review Focus

1. **Nachgerückt kurz vor Beginn** (Frist `now+24h` ≥ `starts_at`): keine Zusagepflicht, nie Freigabe. Test in Task 2.
2. **Doppelter oder überlappender `tick`**: keine zweite Erinnerung/Anfrage/Nachfass-Mail, keine doppelte Freigabe. Test in Task 3 und 4.
3. **Zusage eine Sekunde vor der Freigabe** (Zusage und `tick` parallel): Freigabe prüft unter Sperre erneut `attendance_confirmed_at`; zugesagte Plätze bleiben. Test in Task 3.
4. **Team schaltet Zusage aus, während Fristen offen sind**: offene Fristen weg, keine Freigabe, keine Nachfass-Mail. Test in Task 2.
5. **Unbestätigte Mail im Anfragefenster**: keine Anfrage; nach Bestätigung der Mail gilt die Person als zugesagt. Test in Task 2.

---

## Dateiübersicht

- Backend Modell/Logik: `events/models.py` (Felder), `registrations/models.py` (Felder, Verlaufsarten), Migrationen in beiden Apps, `registrations/attendance.py` (neu, rein), `registrations/services.py`, `registrations/reminders.py` (neu), `common/management/commands/tick.py`, `manage/serializers/events.py`.
- Mails: `mailing/calendar_links.py` (neu), `mailing/links.py`, `mailing/notify.py`, Templates `reminder.txt`, `attendance_request.txt`, `attendance_nudge.txt`, `attendance_released.txt`, `_calendar.txt`, `confirmed.txt`, `locale/de/LC_MESSAGES/django.po`.
- Öffentliche API: `registrations/serializers.py` (`my_registration`), `registrations/api.py`, `registrations/urls.py`.
- Verwaltungs-API: `manage/serializers/registrations.py`, `manage/views/registrations.py`, `manage/urls.py`, `manage/exports.py`.
- Frontend öffentlich: `public/api.ts`, `public/lib/registration.ts` (+Test), `public/pages/MyRegistration.tsx`, `public/locales/*`.
- Frontend Verwaltung: `api/types.ts`, `api/manage.ts`, `lib/attendance.ts` (neu, +Test), `lib/timeline.ts`, `lib/errors.ts`, `pages/events/EventSettings.tsx`, `EventParticipants.tsx`, `ParticipantDetail.tsx`, `locales/de/translation.json`.

---

### Task 1: Felder, reine Zeitrechnung, Einstellungen in der Verwaltungs-API

**Files:**
- Modify: `backend/events/models.py`, `backend/registrations/models.py`, `backend/registrations/services.py` (`EVENT_COPY_FIELDS`), `backend/manage/serializers/events.py`
- Create: `backend/registrations/attendance.py`, Migrationen `events/00xx_reminders_attendance.py`, `registrations/00xx_attendance.py`
- Test: `backend/registrations/tests/test_attendance.py` (neu), `backend/manage/tests/test_events.py`

**Interfaces:**
- Produces:
  - `Event.reminder_days = JSONField(default=default_reminder_days)` (Funktion liefert `[7, 1]`), `attendance_enabled = BooleanField(default=False)`, `attendance_request_days = PositiveSmallIntegerField(default=5)`, `attendance_deadline_days = PositiveSmallIntegerField(default=2)`; alle vier in `EVENT_COPY_FIELDS`.
  - `Registration.attendance_requested_at`, `attendance_due_at`, `attendance_confirmed_at`: `DateTimeField(null=True, blank=True)`.
  - `TimelineEntry.Kind`: `REMINDER="reminder"`, `ATTENDANCE_REQUESTED="attendance_requested"`, `ATTENDANCE_NUDGED="attendance_nudged"`, `ATTENDANCE_CONFIRMED="attendance_confirmed"`, `ATTENDANCE_RELEASED="attendance_released"` (Labels: „Reminder“, „Attendance requested“, „Attendance reminder“, „Attendance confirmed“, „Place released (no confirmation)“).
  - `attendance.py` (nur `datetime`-Rechnung, Argument `event` mit Attributen):
    - `request_time(event) -> datetime | None` (None wenn aus)
    - `event_deadline(event) -> datetime | None`
    - `late_due(event, now, min_hours: int) -> datetime | None` = `max(event_deadline, now + min_hours h)`, None wenn aus oder `>= starts_at`
    - `reminder_time(event, days: int) -> datetime`
    - `request_window_open(event, now) -> bool` = an und `request_time <= now < starts_at`
    - `deadline_after_promote_cutoff(event) -> bool` = `promote_until_hours_before` gesetzt und `deadline_days*24 < promote_until_hours_before`
  - `EventSerializer` Felder `reminder_days`, `attendance_enabled`, `attendance_request_days`, `attendance_deadline_days`; Fehlercodes je Feld: `reminder_days: ["invalid"]` (keine Liste, >3, Duplikat, außerhalb 1–60, kein int/bool), `attendance_request_days`/`attendance_deadline_days`: Bereich wie Global Constraints, `attendance_deadline_days: ["not_before_request"]` wenn Anfrage ≤ Frist (auch bei PATCH mit nur einem Feld gegen den gespeicherten Wert).

- [ ] **Step 1: Tests schreiben**
  - `test_attendance.py::TimeHelperTests` (ohne DB, Event-Stub): `starts_at=2026-12-10 10:00Z`, Anfrage 5, Frist 2 → `request_time == 2026-12-05 10:00Z`, `event_deadline == 2026-12-08 10:00Z`; `late_due(e, now=2026-12-07 10:00Z, 48) == 2026-12-09 10:00Z`; `late_due(e, now=2026-12-08 11:00Z, 48) is None`; `late_due(e, now=2026-12-04, 24) == event_deadline`; aus → alle None; `deadline_after_promote_cutoff` mit `promote_until_hours_before=72` → True, `=24` → False, None → False.
  - `test_events.py`: PATCH `reminder_days=[3,3]`, `[0]`, `[1,2,3,4]`, `"7"`, `[True]` → 400 `{"code":"invalid","fields":{"reminder_days":["invalid"]}}`; `[]` → 200; PATCH `attendance_request_days=2` bei gespeicherter Frist 2 → `fields.attendance_deadline_days == ["not_before_request"]`; neue Veranstaltung liefert Vorgaben `[7,1]`, `False`, `5`, `2`; `copy` übernimmt alle vier.
- [ ] **Step 2:** `docker compose exec backend python manage.py test registrations.tests.test_attendance manage.tests.test_events` → FAIL.
- [ ] **Step 3:** Felder, Migrationen (`makemigrations events registrations`), `attendance.py`, Serializer-Validierung (in `validate`, gespeicherte Werte aus `self.instance` bei partial), `EVENT_COPY_FIELDS` ergänzen.
- [ ] **Step 4:** Tests erneut → PASS; `migrate` in der Dev-DB ausführen.
- [ ] **Step 5:** Commit `feat: Felder für Erinnerungen und Teilnahme zusagen`.

---

### Task 2: Zusage beim Bestätigen, „Ich komme“, Ausschalten und Verschieben

**Files:**
- Modify: `backend/registrations/services.py`, `backend/mailing/notify.py` (`SILENT_KINDS`)
- Test: `backend/registrations/tests/test_attendance.py`

**Interfaces:**
- Consumes: Task 1.
- Produces:
  - `services._attendance_on_confirm(registration, event, now, *, by_participant: bool) -> None` (Sperre der Veranstaltung gehalten; nur wenn `attendance.request_window_open(event, now)`): `by_participant=True` → `attendance_confirmed_at=now`; sonst `attendance_requested_at=now`, `attendance_due_at=attendance.late_due(event, now, 24)` (None → nichts setzen). Aufrufe: `_set_status` bei Wechsel nach `confirmed` (by_participant=False), `register` bei direktem `confirmed` und Mail bestätigt/nicht nötig (True), `verify` wenn Status `confirmed` (True).
  - `services.confirm_attendance(registration, *, actor=None, now=None) -> Registration`: unter Sperre; Fehler `RegistrationError("not_confirmable")` wenn Status ≠ `confirmed`, Mail unbestätigt, `now >= starts_at` oder schon zugesagt; setzt `attendance_confirmed_at`, Verlauf `ATTENDANCE_CONFIRMED` (`actor` = Team oder None). `ATTENDANCE_CONFIRMED` in `SILENT_KINDS` (keine Mail).
  - In `update_event` (unter der bestehenden Sperre): wird `attendance_enabled` False → bei allen `confirmed` mit offener Frist (`attendance_due_at` gesetzt, `attendance_confirmed_at` None) `attendance_due_at=None`. Ändert sich `starts_at` und Zusage an → offene Fristen `= late_due(locked, now, 24)` (None → Frist weg).

- [ ] **Step 1: Tests** (`ConfirmHookTests`, `ConfirmAttendanceTests`, `EventChangeTests`; Zeiten mit festem `now`):
  - Nachrücken (Warteliste → bestätigt) im Fenster: `attendance_due_at == event_deadline`, `requested_at == now`; 1 Tag vor Beginn (Frist `now+24h >= starts_at`) → `due is None` (Review Focus 1).
  - Nachrücken vor dem Fenster → alle drei Felder None.
  - Neue Anmeldung direkt bestätigt im Fenster (ohne Mailbestätigung) → `confirmed_at == now`; mit `require_email_verification` → erst None, nach `verify` im Fenster `confirmed_at` gesetzt (Review Focus 5).
  - `decide_pending(accept=True)` im Fenster → Frist gesetzt.
  - `confirm_attendance` setzt Feld + genau ein Verlaufseintrag, kein `SentMail`; zweiter Aufruf, abgesagte Anmeldung, nach Beginn → `not_confirmable`.
  - `update_event(attendance_enabled=False)` → offene Fristen None, zugesagte unverändert (Review Focus 4); Beginn um 3 Tage nach hinten → offene Frist = neue Veranstaltungsfrist.
- [ ] **Step 2:** Tests → FAIL.
- [ ] **Step 3:** Implementieren wie in Interfaces.
- [ ] **Step 4:** `docker compose exec backend python manage.py test registrations` → PASS.
- [ ] **Step 5:** Commit `feat: Zusage beim Bestätigen und „Ich komme“`.

---

### Task 3: Anfrage, Nachfassen, Freigabe im Hintergrundlauf

**Files:**
- Modify: `backend/registrations/services.py`, `backend/common/management/commands/tick.py`
- Test: `backend/registrations/tests/test_attendance.py`, `backend/common/tests/test_tick.py`

**Interfaces:**
- Consumes: Task 1–2.
- Produces (alle `now=None`, Rückgabe Anzahl, je Veranstaltung eine Transaktion mit `_lock_event`, Kandidaten per `select_for_update()` neu gelesen):
  - `request_attendance(now=None, limit=500) -> int`: Veranstaltungen `published`, Zusage an, `request_window_open`; Anmeldungen `confirmed`, Mail bestätigt/nicht nötig, `attendance_due_at` und `attendance_confirmed_at` None, `attendance_requested_at` None. Setzt `requested_at=now`, `due_at=late_due(event, now, 48)`; ist das None → nichts (keine Pflicht, kein Eintrag). Verlauf `ATTENDANCE_REQUESTED` `{"due_at": iso}`.
  - `nudge_attendance(now=None, limit=500) -> int`: `published`; offene Frist, `due_at − 24h <= now < due_at`, `requested_at <= due_at − 48h`, noch kein `ATTENDANCE_NUDGED`-Eintrag → Verlauf `ATTENDANCE_NUDGED`.
  - `release_overdue_attendance(now=None) -> int`: `published`/`paused`; `confirmed`, offene Frist `<= now`, `now < starts_at`. Unter Sperre erneut prüfen (Review Focus 3), dann `_return_personal_code`, `_set_status(..., CANCELLED, now, Kind.ATTENDANCE_RELEASED, {"from": "confirmed"})`, danach `_promote_locked`.
  - `tick`-Reihenfolge: `release_quotas`, `expire_unverified`, `release_attendance`, `promote`, `request_attendance`, `nudge_attendance`, `reminders` (Task 4), `messages`, `catch_up`, … (Rest unverändert).
  - `notify._status_template`: `Kind.ATTENDANCE_RELEASED` in die Liste späterer Statuswechsel.

- [ ] **Step 1: Tests:**
  - Anfrage am Tag 5 vorher: Frist = Veranstaltungsfrist, ein Eintrag; zweiter Lauf → 0 (Review Focus 2); Zusage nach Fristbeginn eingeschaltet (Tag 2,5 vorher) → Frist `now+48h`; Tag 1 vorher eingeschaltet → keine Anfrage. Entwurf/pausiert → keine Anfrage. Unbestätigte Mail → keine.
  - Nachfassen genau einmal 24 h vor Frist; keine bei `requested_at > due − 48h`; keine nach Zusage.
  - Freigabe nach Frist: Status `cancelled`, Eintrag `ATTENDANCE_RELEASED`, Wartende rückt nach (bestätigt); zugesagt kurz vor Lauf → bleibt; pausierte Veranstaltung → Freigabe läuft; abgesagte Veranstaltung → nichts.
  - `test_tick.py`: Schrittnamen in der neuen Reihenfolge.
- [ ] **Step 2:** FAIL. **Step 3:** implementieren. **Step 4:** `manage.py test registrations common` → PASS.
- [ ] **Step 5:** Commit `feat: Anfrage, Nachfassen und Freigabe der Zusage`.

---

### Task 4: Erinnerungen

**Files:**
- Create: `backend/registrations/reminders.py`
- Modify: `backend/common/management/commands/tick.py`
- Test: `backend/registrations/tests/test_reminders.py` (neu)

**Interfaces:**
- Consumes: Task 1 (`reminder_time`), `services.lock_event`, `services._add_timeline`.
- Produces:
  - `reminders.due_reminder(registration, event, now) -> int | None` (rein, Tests ohne Tick): fällige Tage `d` mit `reminder_time(event, d) <= now < starts_at`; Kandidat = kleinstes fälliges `d`. None, wenn: kein Kandidat; schon `REMINDER`-Eintrag mit `data["days"] == d` (Prüfung per Abfrage, Aufrufer hält Sperre); „bestätigt seit“ (`max(status_changed_at, email_verified_at or min)`) `> reminder_time`; Zusage offen zur Erinnerungszeit (`attendance_requested_at <= reminder_time` und (`attendance_confirmed_at` None oder `> reminder_time`)).
  - `reminders.send_reminders(now=None, limit=500) -> int`: Veranstaltungen `published`, `starts_at > now`, `reminder_days` nicht leer, frühestes `reminder_time <= now`; je Veranstaltung unter `lock_event` Anmeldungen `confirmed` + Mail bestätigt/nicht nötig; je Treffer Verlauf `REMINDER` `{"days": d}`. `tick`-Schritt `reminders`.

- [ ] **Step 1: Tests** (Vorgabe `[7,1]`, Beginn fest):
  - Tag 7 vorher → 7er-Erinnerung, zweiter Lauf → 0 (Review Focus 2); Tag 1 → 1er.
  - `tick` war 7 Tage aus, Lauf am Tag 1 → nur 1er, danach keine 7er mehr.
  - Anmeldung Tag 3 vorher bestätigt → keine 7er, am Tag 1 die 1er.
  - Zusage an, Anfrage Tag 5, Erinnerung `[3,1]`: offene Zusage am Tag 3 → keine 3er; zugesagt am Tag 4 → 3er kommt; zugesagt am Tag 2 → 3er entfällt, 1er kommt.
  - `reminder_days=[]`, Entwurf, Warteliste, abgesagt, unbestätigte Mail → nichts.
  - Beginn nach 7er-Erinnerung um eine Woche verschoben → keine zweite 7er.
- [ ] **Step 2:** FAIL. **Step 3:** implementieren. **Step 4:** PASS.
- [ ] **Step 5:** Commit `feat: Erinnerungsmails`.

---

### Task 5: Kalender-Links und Mails

**Files:**
- Create: `backend/mailing/calendar_links.py`, Templates `backend/mailing/templates/mailing/{reminder,attendance_request,attendance_nudge,attendance_released,_calendar}.txt`
- Modify: `backend/mailing/notify.py`, `backend/mailing/links.py`, `backend/mailing/templates/mailing/confirmed.txt`, `backend/locale/de/LC_MESSAGES/django.po` (+`.mo`)
- Test: `backend/mailing/tests/test_attendance_mails.py` (neu)

**Interfaces:**
- Produces:
  - `calendar_links.links_for(registration) -> list[dict]`: je Tag `{"day": n (1-basiert) | None bei eintägig, "google": url, "outlook": url}`. Google: `https://calendar.google.com/calendar/render?action=TEMPLATE&text=…&dates=YYYYMMDDTHHMMSSZ/YYYYMMDDTHHMMSSZ&details=…&location=…`; Outlook: `https://outlook.office.com/calendar/0/deeplink/compose?path=%2Fcalendar%2Faction%2Fcompose&rru=addevent&subject=…&startdt=…Z&enddt=…Z&body=…&location=…` (UTC, `urllib.parse.urlencode(quote_via=quote)`). Beschreibung = `manage_url(registration)`, Ort = `event.location_line()` bzw. `online_url` nur wenn bestätigt und Mail bestätigt.
  - `links.attend_url(registration, yes: bool) -> str` = `manage_url + "?attend=1"` / `"?attend=0"`; `links.calendar_file_url(registration)` = öffentliche `calendar.ics`-URL.
  - Templates: `REMINDER="reminder"`, `ATTENDANCE_REQUEST="attendance_request"`, `ATTENDANCE_NUDGE="attendance_nudge"`, `ATTENDANCE_RELEASED="attendance_released"`. `choose_template`: `REMINDER` nur wenn Status `confirmed`; Anfrage/Nachfassen nur wenn `confirmed` und noch nicht zugesagt und Frist offen; Freigabe immer.
  - Betreffzeilen (en-Keys / de): „Reminder: %(title)s“ / „Erinnerung: %(title)s“; „Are you still coming? %(title)s“ / „Kommen Sie noch? %(title)s“; „Please confirm your attendance: %(title)s“ / „Bitte Teilnahme bestätigen: %(title)s“; „Place released: %(title)s“ / „Platz freigegeben: %(title)s“.
  - `_calendar.txt`: eintägig Google- und Outlook-Link plus Kalenderdatei-Link; mehrtägig nur Kalenderdatei-Link und „Alle Tage einzeln: <manage_url>“. In `confirmed.txt`, `reminder.txt`, `attendance_request.txt`. `confirmed.txt` zusätzlich bei offener Frist: „Bitte sagen Sie bis <Datum> zu: <attend_url yes>“ und „Ich komme nicht: <attend_url no>“.
  - Erinnerung enthält den Satz „Sie können nicht? Bitte sagen Sie ab, damit jemand nachrücken kann.“ (en-Key: „Can't make it? Please cancel so someone else can take your place.“) mit `manage_url`.
  - Freigabe-Mail: „Ihr Platz wurde freigegeben, weil bis <Frist> keine Zusage kam.“ ohne Kalenderdatei.
  - `notify.status_line(registration)` hängt bei `confirmed` an: „ – please confirm your attendance by %(date)s“ / „ – Zusage ausstehend bis %(date)s“ bzw. „ – attendance confirmed“ / „ – Teilnahme zugesagt“.

- [ ] **Step 1: Tests:** `links_for` eintägig → 1 Eintrag `day None`, `dates=20261210T090000Z/20261210T110000Z` (bei Beginn 10:00 Europe/Berlin), Titel mit Umlaut und `&` korrekt kodiert; zweitägig → `day` 1 und 2. Mails über `on_timeline`: Betreff deutsch, Anfrage enthält `?attend=1` und `?attend=0`, keine Anhänge bei Erinnerung/Anfrage; Bestätigung mit offener Frist enthält Zusage-Hinweis und hat weiter die `.ics`; Erinnerung an inzwischen abgesagte Anmeldung → kein `SentMail`; Anfrage nach Zusage → keine Mail; mehrtägige Erinnerung ohne Google-Link.
- [ ] **Step 2:** FAIL. **Step 3:** implementieren, `.po` ergänzen, `compilemessages`. **Step 4:** `manage.py test mailing registrations` → PASS.
- [ ] **Step 5:** Commit `feat: Mails für Erinnerung und Zusage, Kalender-Links`.

---

### Task 6: Öffentliche API

**Files:**
- Modify: `backend/registrations/serializers.py`, `backend/registrations/api.py`, `backend/registrations/urls.py`
- Test: `backend/registrations/tests/test_api.py`

**Interfaces:**
- Consumes: `services.confirm_attendance`, `calendar_links.links_for`.
- Produces:
  - `my_registration` ergänzt `"attendance": {"due_at": iso|null, "confirmed_at": iso|null, "can_confirm": bool}` (`can_confirm` = Status `confirmed`, Mail bestätigt/nicht nötig, vor Beginn, nicht zugesagt, Frist gesetzt) und `"calendar_links": [...]` (nur bei `confirmed` und Mail bestätigt/nicht nötig, sonst `[]`).
  - `POST registrations/<token>/attend/` (`AttendView`, gleiche Basis/Drosselung wie `CancelView`) → `services.confirm_attendance`; Antwort wie `CancelView`; Fehler über `error_response` (`not_confirmable` → 409 wie andere Zustandsfehler).

- [ ] **Step 1: Tests:** GET liefert `attendance` und zwei Links-Felder für Bestätigte; Warteliste → `calendar_links == []`, `can_confirm False`; GET mit `?attend=1` ändert nichts; POST `attend` → 200, `confirmed_at` gesetzt, zweiter POST → 409 `not_confirmable`; unbekanntes Token → 404; `AttendView` erbt von derselben Basisklasse wie `CancelView` (gleiche CSRF- und Drosselungsregeln).
- [ ] **Step 2–4:** FAIL → implementieren → `manage.py test registrations` PASS.
- [ ] **Step 5:** Commit `feat: Zusage und Kalender-Links in der öffentlichen API`.

---

### Task 7: „Meine Anmeldung“ – Zusage-Block und Kalenderknöpfe

**Files:**
- Modify: `frontend/src/public/api.ts`, `frontend/src/public/lib/registration.ts`, `frontend/src/public/lib/registration.test.ts`, `frontend/src/public/pages/MyRegistration.tsx`, `frontend/src/public/locales/{de,en}.json`

**Interfaces:**
- Consumes: Task 6 JSON.
- Produces:
  - `attend<T>(token, lang)` in `public/api.ts` (POST wie `cancel`).
  - `MyRegistration`-Typ: `attendance: {due_at: string|null; confirmed_at: string|null; can_confirm: boolean}`, `calendar_links: {day: number|null; google: string; outlook: string}[]`.
  - `actionsFor(reg)` liefert zusätzlich `attend: reg.attendance.can_confirm`; `statusHeading` liefert bei offener Frist Key „Confirmed – please confirm your attendance by {{date}}“ und bei Zusage „Confirmed – attendance confirmed“.
  - Seite: Block „Kommen Sie noch?“ (Knöpfe „Ich komme“ → `attend`, „Ich komme nicht“ → bestehender Absage-Dialog); `?attend=1` fokussiert den Block, `?attend=0` öffnet den Absage-Dialog (beides ohne Zustandsänderung). Kalenderbereich: „Google Kalender“, „Outlook / Microsoft 365“ (je Tag „Tag n“ bei mehrtägig), „Kalenderdatei (Apple, SOGo, Thunderbird …)“ (bestehende `calendarUrl`); Links `target="_blank" rel="noopener noreferrer"`.

- [ ] **Step 1: Tests** in `registration.test.ts`: `actionsFor` mit `can_confirm` true/false; `statusHeading` für offene Frist (Key + `date`) und zugesagt.
- [ ] **Step 2–4:** `docker compose exec frontend npm test` FAIL → implementieren → PASS; `npx tsc -b`; `npm run check:bundle` unter 120 KiB.
- [ ] **Step 5:** Commit `feat: Zusage und Kalenderknöpfe auf „Meine Anmeldung“`.

---

### Task 8: Verwaltungs-API – Liste, Filter, Aktion, Export

**Files:**
- Modify: `backend/manage/serializers/registrations.py`, `backend/manage/views/registrations.py`, `backend/manage/urls.py`, `backend/manage/exports.py`, `backend/locale/de/LC_MESSAGES/django.po`
- Test: `backend/manage/tests/test_registrations.py`, `backend/manage/tests/test_export.py`

**Interfaces:**
- Produces:
  - `list_entry` und `detail_entry` ergänzen `attendance_due_at`, `attendance_confirmed_at` (ISO oder null).
  - Listenfilter `?attendance=open|confirmed` (open = Frist gesetzt, nicht zugesagt, Status `confirmed`; confirmed = zugesagt); anderer Wert → ignoriert wie bestehende Filter.
  - Aktion `confirm_attendance` in `ACTIONS` (nicht in `BULK_ACTIONS`) → `services.confirm_attendance(registration, actor=user)`; Fehler `not_confirmable` → 409 `{"code":"not_confirmable"}`. Route wie die übrigen Aktionen.
  - Export-Spalte „Attendance“ (`pgettext("export column", …)`, de „Zusage“) nach „Status“: „confirmed <Datum>“/„zugesagt <Datum>“, „open until <Datum>“/„offen bis <Datum>“, sonst leer.

- [ ] **Step 1: Tests:** Liste mit Filter `open` liefert nur offene; Aktion durch Team → 200 und Verlaufseintrag mit `actor`; durch Fremde → 404; bereits zugesagt → 409; Export-Kopf enthält „Zusage“ an Position 4, Zellen wie oben.
- [ ] **Step 2–4:** FAIL → implementieren → `manage.py test manage` PASS.
- [ ] **Step 5:** Commit `feat: Zusage in Teilnehmerliste, Aktion und Export`.

---

### Task 9: Verwaltungsoberfläche

**Files:**
- Create: `frontend/src/lib/attendance.ts`, `frontend/src/lib/attendance.test.ts`
- Modify: `frontend/src/api/types.ts`, `frontend/src/api/manage.ts`, `frontend/src/lib/timeline.ts`, `frontend/src/lib/errors.ts` (+Test), `frontend/src/pages/events/EventSettings.tsx`, `EventParticipants.tsx`, `ParticipantDetail.tsx`, `frontend/src/locales/de/translation.json`

**Interfaces:**
- Consumes: Task 1 Felder, Task 8 JSON/Aktion.
- Produces:
  - `parseReminderDays(text: string): number[] | null` („7, 1“ → `[7,1]`, „“ → `[]`, ungültig/doppelt/außerhalb 1–60/>3 → null); `formatReminderDays(days: number[]): string`; `showsPromoteWarning(form: {attendance_enabled: boolean; attendance_deadline_days: number|string; promote_until_hours_before: number|string|null}): boolean`; `attendanceLabel(entry: {status; attendance_due_at; attendance_confirmed_at}, t, formatDate): string` („Attendance confirmed“ / „Attendance open until {{date}}“ / „“).
  - Einstellungen: Abschnitt „Reminders“ (Textfeld Tage, Hilfe „Days before start, comma-separated, max. 3“) und „Confirm attendance“ (Schalter, zwei Zahlenfelder, Hinweis bei `showsPromoteWarning`: „Places released after this deadline are no longer filled automatically from the waiting list.“).
  - Teilnehmerliste: Zusage-Angabe neben dem Status, Filter „Attendance: open / confirmed“; Detail: Knopf „Record attendance confirmation“ (nur bei `confirmed` ohne Zusage, Rückfrage per `useConfirm()`), Fehler über `errorText`.
  - `timeline.ts`: Labels für die fünf neuen Verlaufsarten; `errors.ts`: `not_confirmable`.

- [ ] **Step 1: Tests** in `attendance.test.ts` (Fälle oben, inkl. `"1, 1"` → null, `"0"` → null, `"61"` → null, `"1,2,3,4"` → null) und `errors.test.ts` (`not_confirmable` ohne Rohcode).
- [ ] **Step 2–4:** FAIL → implementieren → `npm test`, `npx tsc -b`, `npm run check:dialogs` PASS.
- [ ] **Step 5:** Commit `feat: Erinnerungen und Zusage in der Verwaltung`.

---

### Abschluss

- [ ] Volle Prüfung: `manage.py test`, `ruff check .`, `npm test`, `npx tsc -b`, `npm run check:dialogs`, `npm run check:bundle`.
- [ ] Nachlese `docs/superpowers/plans/2026-11-28-ticketbar-plan-2c-nachlese.md` (was gebaut, Abweichungen, Offenes).
