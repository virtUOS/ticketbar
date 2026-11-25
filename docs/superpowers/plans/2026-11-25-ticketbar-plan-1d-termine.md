# ticketBAR Plan 1d – Termine (Raster, Dauer, mehrere Tage, Ort) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Veranstaltungen bekommen 1–14 Tage mit Startzeit im 15-Minuten-Raster
(06:00–22:00, einstellbar) und Dauer statt Ende; eine Anmeldung gilt für alle
Tage. Der Ort wird ein mehrzeiliges Textfeld.

**Architecture:** Neues Modell `events.EventDay`; `Event.starts_at`/`ends_at`
bleiben als abgeleitete Spalten (erster Beginn, letztes Ende) und werden nur
über `events.schedule.set_days()` geschrieben – alles, was heute daran hängt
(Nachrücken, Löschfrist, öffentlicher Status), bleibt unverändert. Reine
Regeln/Ableitungen in `events/schedule.py` (ohne Datenbankzugriff, testbar).
Kalenderdatei mit einem VEVENT je Tag; öffentliche API und Mails listen die
Tage; Verwaltung bekommt einen Tage-Editor mit Auswahllisten.

**Tech Stack:** Django/DRF, modeltranslation, icalendar; React 18 + Tailwind,
Vitest; öffentliches Bundle `frontend/src/public/` (Import-Grenze, Budget).

**Spec:** `docs/superpowers/specs/2026-11-25-ticketbar-termine-design.md`
(Grundlage: `docs/superpowers/specs/2026-11-24-ticketbar-design.md`).

## Global Constraints

- Alle Konventionen aus `CLAUDE.md` (SPDX, i18n en-Key + de, `errorText`, `useConfirm`, keine Browser-Dialoge, GET ändert nie Zustand, `select_for_update` der Veranstaltung, jede Mail aus einem Verlaufseintrag).
- Startzeit: Minuten ∈ {0, 15, 30, 45}; Stunde von `TICKETBAR_START_HOUR_MIN` (Standard **6**) bis `TICKETBAR_START_HOUR_MAX` (Standard **22**); **22:00 erlaubt, 22:15 nicht**.
- Dauer: **15 bis 720 Minuten**, Vielfaches von 15.
- **1 bis 14 Tage**, paarweise verschiedene Daten; Zeitzone `Europe/Berlin`.
- Eine Anmeldung gilt für alle Tage; keine Kapazität/Anmeldung je Tag.
- Regeln gelten beim Speichern der Tage; Bestandsdaten außerhalb des Rasters bleiben lesbar und unverändert, bis jemand die Tage speichert.
- **Anti-Ziel:** Die Migration ändert `starts_at`/`ends_at` bestehender Veranstaltungen nicht (keine Änderungsmail, keine neue ICS-Sequenz).
- `location_text`: `TextField`, max. **2000** Zeichen, Zeilenumbrüche bleiben erhalten (öffentliche Seiten, Mails, ICS).
- Öffentliches Bundle: Datumsanzeige nur über `src/public/lib/format.ts`; Budget 120 KiB gzip; Import-Grenze unverändert.
- Git: Branch `feature/plan-1d-termine` (existiert, Spec committet); Commit-Trailer `Co-Authored-By:` mit dem ausführenden Modell.

## Review Focus

1. **Bestehende Veranstaltung mit krummer Zeit (14:07–16:52) wird nur im Titel geändert** – Tage bleiben, kein Rasterfehler, keine Änderungsmail. → Test in Task 2 (`test_patch_without_days_keeps_legacy_day`).
2. **Nur ein mittlerer Tag ändert die Startzeit** (Beginn/Ende der Veranstaltung gleich) – trotzdem neue ICS-Sequenz und Änderungsmail „Zeit“. → Test in Task 1 (`test_set_days_middle_change_bumps_sequence`) und Task 2.
3. **Tag über Mitternacht** (Start 22:00, Dauer 4 h) – Ende am Folgetag 02:00, Anzeige und ICS korrekt, nächster Tag ab 06:00 überschneidet nicht. → Tests in Task 1 (`test_bounds_over_midnight`) und Task 4 (`formatDays`).
4. **Sommer-/Winterzeitwechsel** zwischen zwei Tagen (25.10./26.10.2026) – lokale Startzeit bleibt 09:00, UTC verschiebt sich. → Test in Task 1 (`test_bounds_across_dst`).
5. **„Tag hinzufügen“ nach einem Samstag/Monatsende** – Folgetag korrekt (31.12. → 01.01.), keine doppelte Datumswahl möglich. → Test in Task 4 (`nextDay`).

---

## Dateistruktur

```
backend/
  events/schedule.py                 # neu: Regeln, Ableitung, set_days (eine Stelle)
  events/models.py                   # EventDay; location_text TextField; location_line()
  events/migrations/000X_…           # Schema + Datenmigration (ein Tag je Veranstaltung)
  events/testing.py                  # Fabrik legt einen Tag an
  config/settings.py                 # TICKETBAR_START_HOUR_MIN/MAX
  accounts/views.py                  # whoami: "schedule"
  manage/serializers/events.py       # days lesen/schreiben; starts_at/ends_at read-only
  registrations/services.py          # create/update/copy über set_days
  registrations/serializers.py       # öffentliche days
  mailing/ics.py, mailing/notify.py, mailing/invite_codes.py, templates/_details.txt, invite_code.txt
  events/management/commands/seed_demo.py
frontend/
  src/lib/schedule.ts (+ test)       # Optionen, nextDay, Ende, Payload
  src/components/DaysEditor.tsx      # Tage-Zeilen mit Auswahllisten
  src/pages/events/{EventNew,EventEditor}.tsx, src/lib/eventForms.ts, src/api/types.ts, src/session.ts
  src/public/lib/format.ts (+ test), src/public/pages/{EventPage,MyRegistration,OrganizerList}.tsx
```

---

### Task 1: Datenmodell, Regeln und `set_days`

**Files:**
- Create: `backend/events/schedule.py`, `backend/events/tests/test_schedule.py` (bzw. Testdatei im bestehenden Muster der App)
- Modify: `backend/events/models.py`, `backend/events/testing.py`, `backend/config/settings.py`, Migrationen (`makemigrations` + `RunPython`-Datenmigration)

**Interfaces:**
- Produces:
  - `events.models.EventDay(event FK→Event CASCADE related_name="days", date DateField, start_time TimeField, duration_minutes PositiveIntegerField)`, `Meta.ordering = ["date"]`, `UniqueConstraint(fields=["event","date"], name="eventday_unique_date")`.
  - `Event.location_text = TextField(blank=True, max_length=2000)`.
  - `Event.location_line() -> str`: Ort des Veranstaltungsorts (`venue.one_line()`) und, falls vorhanden, `location_text` in neuer Zeile darunter; ohne Ort nur `location_text`. (Heute wird `location_text` bei gewähltem Ort verschluckt, obwohl der Editor es „Ergänzende Ortsangabe“ nennt.)
  - `events.schedule.DayInput = TypedDict("DayInput", {"date": date, "start_time": time, "duration_minutes": int})`
  - `events.schedule.limits() -> dict` → `{"start_hour_min": int, "start_hour_max": int, "step_minutes": 15, "max_duration_minutes": 720, "max_days": 14}` (aus Settings).
  - `events.schedule.validate_days(days: list[DayInput]) -> list[str]` – Fehlercodes (leer = gültig), Reihenfolge der Prüfung: `required` (0 Tage), `too_many` (>14), `duplicate_date`, `start_grid`, `start_hours`, `duration_grid`, `duration_range`; jeder Code höchstens einmal.
  - `events.schedule.day_bounds(day: DayInput) -> tuple[datetime, datetime]` (aware, Europe/Berlin → Ende = Beginn + Dauer).
  - `events.schedule.event_bounds(days) -> tuple[datetime, datetime]` (frühester Beginn, spätestes Ende).
  - `events.schedule.set_days(event: Event, days: list[DayInput]) -> bool` – **innerhalb** einer offenen Transaktion mit gesperrter Veranstaltung aufzurufen; validiert (bei Fehlern `events.schedule.ScheduleError(codes: list[str])`; die Services in Task 2 übersetzen sie in `RegistrationError("invalid", {"days": codes})` – so importiert `events` nichts aus `registrations`), ersetzt die Tage, setzt `starts_at`/`ends_at`, speichert; gibt `True` zurück, wenn sich die Tage gegenüber vorher geändert haben. Bei Änderung der Tage, aber gleichem Beginn/Ende erhöht sie `ics_sequence` per `F()` selbst (sonst übernimmt das `Event.save()` über `ICS_FIELDS`).
- Settings: `TICKETBAR_START_HOUR_MIN = int(os.environ.get("TICKETBAR_START_HOUR_MIN", "6"))`, `TICKETBAR_START_HOUR_MAX = int(…"22")`.
- Datenmigration: je Veranstaltung genau ein `EventDay` mit `date = localdate(starts_at)`, `start_time = localtime(starts_at).time().replace(second=0, microsecond=0)`, `duration_minutes = ceil((ends_at - starts_at) / 60 s)`; `starts_at`/`ends_at`/`ics_sequence` unangetastet.
- `events/testing.py`: die Fabrik legt passend zu `starts_at`/`ends_at` einen `EventDay` an.

- [ ] **Step 1: Failing tests** in `test_schedule.py`:
  - `test_validate_accepts_grid` (`09:00`, 210 min → `[]`; `22:00` → `[]`; `06:00` → `[]`)
  - `test_validate_rejects` je Code: `[]`→`["required"]`; 15 Tage→`too_many`; zwei gleiche Daten→`duplicate_date`; `09:10`→`start_grid`; `22:15`/`05:45`→`start_hours`; 50 min→`duration_grid`; 0 und 735 min→`duration_range`
  - `test_limits_follow_settings` (`override_settings(TICKETBAR_START_HOUR_MIN=7, TICKETBAR_START_HOUR_MAX=20)` → `06:00` ⇒ `start_hours`)
  - `test_bounds_over_midnight` (2026-12-02 22:00 + 240 → Ende 2026-12-03 02:00 Europe/Berlin)
  - `test_bounds_across_dst` (2026-10-24 und 2026-10-25 je 09:00: UTC-Beginn 07:00 bzw. 08:00)
  - `test_set_days_derives_event_bounds` (zwei Tage → `starts_at`/`ends_at` = erster Beginn/letztes Ende; Tage in DB)
  - `test_set_days_middle_change_bumps_sequence` (drei Tage, nur Tag 2 von 09:00 auf 10:00 → Rückgabe `True`, `ics_sequence` +1, Beginn/Ende unverändert)
  - `test_set_days_unchanged_returns_false` (gleiche Tage → `False`, Sequenz gleich)
  - `test_location_line_combines_venue_and_text` (Ort + „Raum 2\nFoyer“ → zwei Zeilen; ohne Ort nur Text)
  - Migrationstest `test_migration_keeps_bounds` (Veranstaltung 14:07–16:52 vor der Migration → ein Tag 14:07/165 min, `starts_at`/`ends_at`/`ics_sequence` unverändert) – mit dem im Projekt üblichen Migrationstest-Muster oder durch direkten Aufruf der Migrationsfunktion mit `apps`.
- [ ] **Step 2:** `docker compose exec -T backend python manage.py test events` → FAIL.
- [ ] **Step 3:** Implementieren (Modell, Migrationen, `schedule.py`, Settings, Fabrik, `location_line`).
- [ ] **Step 4:** Gesamte Backend-Suite, `ruff check .`, `makemigrations --check` → grün.
- [ ] **Step 5:** Commit `feat(events): Tage je Veranstaltung mit Raster und Dauer`.

---

### Task 2: Verwaltungs-API und Services

**Files:**
- Modify: `backend/manage/serializers/events.py`, `backend/manage/views/events.py` (falls Create dort Daten zusammenstellt), `backend/registrations/services.py` (`create_event`, `update_event`, `copy_event`, `EVENT_COPY_FIELDS`), `backend/accounts/views.py`, `backend/events/management/commands/seed_demo.py`, `backend/manage/errors.py` (falls Codes registriert werden müssen)
- Test: `backend/manage/tests/test_events.py` (bestehende Datei der Event-API), `backend/accounts/tests.py`

**Interfaces:**
- Consumes: `events.schedule.set_days`, `validate_days`, `limits` (Task 1).
- Produces:
  - `EventSerializer.days`: Liste `[{"date": "YYYY-MM-DD", "start_time": "HH:MM", "duration_minutes": int}]`, lesend sortiert nach Datum; schreibend optional; `starts_at`/`ends_at` werden **read-only**.
  - Create: Body enthält `days` (Pflicht, ≥ 1) statt `starts_at`/`ends_at`.
  - Fehler: `400 {"code": "invalid", "fields": {"days": ["start_hours", …]}}` (Codes aus Task 1).
  - `update_event(event, data, *, actor)`: `data` darf `days` enthalten; Aufruf von `set_days` unter derselben Sperre; Änderungsmail mit `"time"`, wenn `set_days` `True` liefert; `"place"` wie bisher bei `venue_id`/`location_text`. Ein PATCH ohne `days` prüft keine Tage.
  - `copy_event` kopiert die Tage (ohne Neuvalidierung).
  - `whoami` liefert zusätzlich `"schedule": events.schedule.limits()`.
  - Seed: Demo-Veranstaltung über `set_days` mit einem Tag (14:00, 180 min); zusätzlich eine zweitägige Demo-Veranstaltung „Design Sprint“ (Slug `design-sprint`, zwei Folgetage 09:00/450 min, ein öffentliches Kontingent mit 12 Plätzen), idempotent.

- [ ] **Step 1: Failing tests:**
  - `test_create_with_days` (201; `starts_at`/`ends_at` abgeleitet; `days` in Antwort)
  - `test_create_without_days_400` (`fields.days == ["required"]`)
  - `test_create_rejects_off_grid` (`09:10` → `start_grid`)
  - `test_patch_days_sends_change_mail` (veröffentlichte Veranstaltung mit bestätigter Anmeldung; Tag 2 verschoben → Verlauf `event_changed` mit `"time"`)
  - `test_patch_without_days_keeps_legacy_day` (Bestandstag 14:07/165 min; PATCH nur Titel → 200, Tag unverändert, kein `event_changed`)
  - `test_starts_at_is_read_only` (PATCH `starts_at` ignoriert oder 400 – an das bestehende Verhalten read-only Felder anpassen und im Test festhalten)
  - `test_copy_copies_days`
  - `test_whoami_exposes_schedule_limits` (`{"start_hour_min": 6, "start_hour_max": 22, "step_minutes": 15, "max_duration_minutes": 720, "max_days": 14}`)
  - `test_location_text_2000` (2000 Zeichen ok, 2001 → 400)
  - Bestehende Tests, die `starts_at`/`ends_at` beim Anlegen/Ändern senden, auf `days` umstellen.
- [ ] **Step 2:** → FAIL. **Step 3:** Implementieren. **Step 4:** Suite, ruff, `makemigrations --check` → grün; `seed_demo` zweimal laufen lassen (idempotent).
- [ ] **Step 5:** Commit `feat(manage): Tage in der Verwaltungs-API`.

---

### Task 3: Kalender, Mails und öffentliche API

**Files:**
- Modify: `backend/mailing/ics.py`, `backend/mailing/notify.py`, `backend/mailing/invite_codes.py`, `backend/mailing/templates/mailing/_details.txt`, `…/invite_code.txt`, `backend/registrations/serializers.py`, Übersetzungen (`locale/de/LC_MESSAGES/django.po` + `compilemessages`, falls neue Strings)
- Test: `backend/mailing/tests/…` (bestehende ICS-/Mail-Tests), `backend/registrations/tests/test_api.py`

**Interfaces:**
- Consumes: `EventDay`, `events.schedule.day_bounds` (Task 1).
- Produces:
  - ICS: ein `VEVENT` je Tag; UID `f"{event.uuid}-{n}@{host}"` mit `n` = 1-basierter Index in Datumsreihenfolge – **bei genau einem Tag bleibt die bisherige UID `f"{event.uuid}@{host}"`**, damit vorhandene Kalendereinträge aktualisiert statt verdoppelt werden; gemeinsame `SEQUENCE`; `cancelled=True` setzt `STATUS:CANCELLED` auf allen.
  - Mail-Kontext `days`: Liste von `{"starts_at", "ends_at", "same_day"}` (lokal); `_details.txt` zeigt bei einem Tag die bisherige Zeile „Wann: …“, bei mehreren je Tag eine Zeile unter „Termine:“ (de) / „Dates:“ (en). `location` mit Zeilenumbrüchen.
  - Öffentliche API: Event-Detail, Veranstalterliste und „Meine Anmeldung“ (`event`) liefern zusätzlich `days: [{"starts_at": iso, "ends_at": iso}]` (sortiert).
- [ ] **Step 1: Failing tests:** `test_ics_one_vevent_per_day` (zwei Tage → zwei VEVENT, UIDs `…-1@`, `…-2@`, gleiche SEQUENCE); `test_ics_single_day_keeps_uid`; `test_ics_cancelled_all_days`; `test_details_lists_days` (Mailtext enthält beide Tage); `test_public_detail_has_days`; `test_public_list_has_days`; `test_my_registration_has_days`.
- [ ] **Step 2–4:** → FAIL, implementieren, Suite + ruff grün.
- [ ] **Step 5:** Commit `feat: Tage in Kalender, Mails und öffentlicher API`.

---

### Task 4: Verwaltung – Tage-Editor, Neue Veranstaltung, Ort

**Files:**
- Create: `frontend/src/lib/schedule.ts`, `frontend/src/lib/schedule.test.ts`, `frontend/src/components/DaysEditor.tsx`
- Modify: `frontend/src/api/types.ts` (`EventDay`, `Event.days`, whoami `schedule`), `frontend/src/session.ts` (Grenzen bereitstellen), `frontend/src/lib/eventForms.ts` (+ Test), `frontend/src/pages/events/EventNew.tsx`, `frontend/src/pages/events/EventEditor.tsx`, `frontend/src/lib/events.ts` (Fehlertexte `days:<code>`), `src/locales/de/translation.json`

**Interfaces:**
- Consumes: API aus Task 2 (`days`, whoami `schedule`).
- Produces (`src/lib/schedule.ts`, rein, getestet):
  - `type DayForm = { date: string /* YYYY-MM-DD */; start_time: string /* HH:MM */; duration_minutes: number }`
  - `timeOptions(limits) -> string[]` (`"06:00"…"22:00"`, 65 Einträge bei 6/22)
  - `durationOptions(limits) -> number[]` (15…720, 48 Einträge)
  - `formatDuration(min) -> string` (`210` → `"3:30"`)
  - `endTime(day) -> { time: string; nextDay: boolean }` (`22:00`+240 → `{time:"02:00", nextDay:true}`)
  - `nextDay(days: DayForm[]) -> DayForm` (Folgetag des **spätesten** Datums, Startzeit/Dauer des letzten Tages; über Monats-/Jahresgrenze)
  - `validateDays(days, limits) -> string[]` (gleiche Codes wie Backend, für sofortige Anzeige)
  - `DaysEditor({ days, onChange, limits, disabled, allowAdd })`: je Tag Datum (`type="date"`), Start (`<select>` aus `timeOptions`), Dauer (`<select>` aus `durationOptions`, Anzeige `formatDuration`), Text „bis HH:MM“ (bzw. „bis HH:MM (Folgetag)“), Entfernen-Knopf (nicht beim letzten Tag; mit `aria-label`), „Tag hinzufügen“ nur bei `allowAdd` und < `max_days`. Ein Bestandswert außerhalb des Rasters (z. B. `14:07`) erscheint als zusätzliche, markierte Option, damit nichts still verändert wird.
- EventNew: ein Tag (Datum, Start, Dauer; Vorgabe Start 10:00, Dauer 2:00), `allowAdd=false`; sendet `days`.
- EventEditor (Übersicht): Abschnitt „Termine“ mit `DaysEditor allowAdd`; die bisherigen Felder Beginn/Ende entfallen; `eventForms` sendet `days` nur, wenn geändert. `location_text` als `<textarea rows={3} maxLength={2000}>`; Label bleibt „Ergänzende Ortsangabe“.
- Fehlertexte (en-Key → de): `required` „Bitte mindestens einen Tag angeben.“, `too_many` „Höchstens 14 Tage.“, `duplicate_date` „Jedes Datum nur einmal.“, `start_grid` „Startzeit bitte im 15-Minuten-Raster.“, `start_hours` „Startzeit zwischen {{min}} und {{max}} Uhr.“, `duration_grid` „Dauer bitte in 15-Minuten-Schritten.“, `duration_range` „Dauer zwischen 15 Minuten und 12 Stunden.“
- [ ] **Step 1: Failing tests** `schedule.test.ts`: Optionsanzahl/-grenzen (6/22 und 7/20); `formatDuration`; `endTime` über Mitternacht; `nextDay` (normal, 31.12.→01.01., unsortierte Eingabe nimmt spätestes Datum); `validateDays` je Code. `eventForms.test.ts`: Patch enthält `days` nur bei Änderung.
- [ ] **Step 2–3.** **Step 4:** `tsc -b`, `npm test`, `npm run check:dialogs`, `npm run build` → grün.
- [ ] **Step 5:** Commit `feat(ui): Tage-Editor mit Raster und Dauer`.

---

### Task 5: Öffentliche Seiten zeigen die Tage

**Files:**
- Modify: `frontend/src/public/lib/format.ts` (+ `format.test.ts`), `frontend/src/public/lib/registration.ts` (Typ), `frontend/src/public/pages/{EventPage,MyRegistration,OrganizerList}.tsx`, `frontend/src/public/locales/de.json`

**Interfaces:**
- Consumes: `days` aus Task 3.
- Produces:
  - `formatDays(days, lang) -> string[]` – je Tag eine Zeile („Di, 02.12.2026, 09:00–12:30“; über Mitternacht „Di, 02.12.2026, 22:00 – Mi, 03.12.2026, 02:00“).
  - `formatEventWhen(event, lang)` – ein Tag: wie bisher; mehrere: die Zeilen von `formatDays` (Rückgabe `string[]`, Aufrufer rendern als Liste).
  - `formatEventShort(event, lang) -> string` für Listen: ein Tag wie bisher; mehrere „02.–03.12.2026“ bzw. „30.12.2026–02.01.2027“ plus „(2 Tage)“.
  - Ort mit `whitespace-pre-line` auf Veranstaltungsseite, „Meine Anmeldung“ und Liste.
  - Fehlt `days` in einer Antwort (alte API), fällt alles auf `starts_at`/`ends_at` zurück.
- [ ] **Step 1: Failing tests** `format.test.ts`: zwei Tage → zwei Zeilen; über Mitternacht; Kurzform gleicher Monat/Jahreswechsel; Fallback ohne `days`; Sommerzeitwechsel (25.10.2026 09:00 bleibt „09:00“).
- [ ] **Step 2–3.** **Step 4:** `tsc -b`, `npm test`, `build`, `check:bundle` → grün.
- [ ] **Step 5:** Commit `feat(public): mehrtägige Veranstaltungen anzeigen`.

---

### Task 6: Abschluss

**Files:**
- Modify: `README.md` (Abschnitt Veranstaltungen: Tage, Raster, `TICKETBAR_START_HOUR_MIN/MAX`), `.env.prod.example`, `docker-compose.prod.yml` (Variablen durchreichen), `docs/superpowers/plans/2026-11-25-ticketbar-plan-1c-nachlese.md` (nichts abzuhaken, nur Verweis), neue `…-plan-1d-nachlese.md` entsteht erst am Ende der Ausführung.

- [ ] **Step 1:** Doku und Compose-Variablen.
- [ ] **Step 2:** Gesamtlauf: Backend-Suite, ruff, `makemigrations --check`; Frontend `tsc -b`, `npm test`, `build`, `check:bundle`, `check:dialogs`; `seed_demo` zweimal.
- [ ] **Step 3:** Commit `docs: Termine`.

---

## Abdeckung

| Spec (Termine) | Task |
|---|---|
| 15-Minuten-Raster, 06–22 Uhr einstellbar | 1, 2, 4 |
| Dauer statt Ende, 15-Minuten-Schritte, max. 12 h | 1, 4 |
| Mehrere Tage, eine Anmeldung, max. 14 | 1, 2, 3, 5 |
| Tag hinzufügen = Folgetag, erst im Editor | 4 |
| Ort als Textfeld, 2000 Zeichen, Umbrüche | 1, 2, 3, 4, 5 |
| Bestand unverändert (Anti-Ziel) | 1, 2 |
| ICS je Tag, Änderungsmail bei Tagesänderung | 1, 2, 3 |
| Konfiguration ans Frontend über vorhandenen Endpunkt | 2, 4 |
