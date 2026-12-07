# Editor-Navigation, Anlegen-Dialog, Datum offen, Dauer – Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Editor in drei Bereiche gliedern (mit gemerktem Reiter), Anlegen auf Veranstalter + Titel verschlanken („Datum offen“), Dauer als Stunden/Minuten, Datum im Kopf hervorheben.

**Architecture:** Server: `Event.starts_at/ends_at` nullbar, Anlegen ohne Tage, Veröffentlichen verlangt Tage. Frontend: reine Hilfsfunktionen in `lib/` (Navigation, Dauer, gemerkter Reiter) mit vitest-Tests; Komponenten nutzen sie. Keine neuen Pakete.

**Tech Stack:** Django 5.2/DRF, React 18 + react-router, Tailwind, vitest (ohne DOM).

**Spec:** `docs/superpowers/specs/2026-12-07-ticketbar-editor-navigation-design.md`

## Global Constraints

- SPDX-Header (`// SPDX-License-Identifier: Apache-2.0` + Copyright-Zeile wie in Nachbardateien) in jeder neuen Quelldatei.
- UI-Texte: Englisch als i18n-Key, Deutsch in `frontend/src/locales/de/translation.json`; Englisch-Datei nur, wo Nachbarschlüssel dort stehen.
- Bereichsnamen exakt: „Einrichten“ / „Informieren“ / „Durchführen“ (Keys `Set up`, `Inform`, `Run`).
- Fehler im UI über `errorText`/`errorMessage`/`ErrorNote`; Rückfragen nur `useConfirm()`; kein `window.confirm/alert/prompt`.
- Jede Seite hat `intro` am `PageHeader`.
- Ein GET ändert nie Zustand. Platzentscheidungen unter `select_for_update()`.
- `package-lock.json` nicht umschreiben lassen; keine neuen Abhängigkeiten.
- `localStorage` nur in try/catch; ohne Speicher funktioniert alles außer dem Merken.
- Commits enden mit `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Prüfbefehle: `docker compose exec backend python manage.py test`, `docker compose exec backend sh -c "pip install -q ruff==0.14.14 && ruff check ."`, `docker compose exec frontend npx tsc -b`, `docker compose exec frontend npm test`, `docker compose exec frontend npm run check:dialogs`.

## Review Focus

- Entwurf ohne Termin in Verwaltungsliste, Editor-Kopf, Übersicht, Programm-Reiter, Team-Einladung, Kopieren: kein Absturz, „Datum offen“ bzw. leeres Tage-Feld (Tests in Task 1 und Task 3).
- Veröffentlichen ohne Termin: 400/409 `not_publishable` mit `days: ["required"]`, nicht 500 (Task 1).
- Einmal gesetzte Tage per PATCH auf `[]` leeren: weiterhin `invalid` `days: ["required"]` (Task 1).
- Gemerkter Reiter zeigt auf einen Pfad, der nicht (mehr) existiert, oder Speicher wirft: Übersicht öffnet (Task 4).
- Altwert der Dauer außerhalb des Rasters (z. B. 50 Min.) bleibt sichtbar und unverändert speicherbar (Task 2).

---

### Task 1: Server – „Datum offen“

**Files:**
- Modify: `backend/events/models.py` (starts_at/ends_at `null=True, blank=True`), neue Migration `backend/events/migrations/0015_event_dates_nullable.py`
- Modify: `backend/manage/views/events.py` (POST ohne `days`; Liste `order_by(F("starts_at").asc(nulls_last=True), "pk")`)
- Modify: `backend/registrations/services.py` (`create_event` ohne Tage; `change_event_status` publish; `copy_event`)
- Modify, wo ein Entwurf ohne Termin hinkommen kann: `mailing/invite_codes.py`, Serializer der Verwaltung, Programm-/Planungs-Views (prüfen, ob sie `starts_at` lesen)
- Test: `backend/manage/tests/test_events.py`, ggf. `test_team.py`, `test_program.py`

**Interfaces:**
- Produces: `POST /api/manage/events/` mit `{"organizer", "title_de"}` (ohne `days`) → 201, Event mit `starts_at: null`, `ends_at: null`, `days: []`.
- Produces: Publish ohne Tage → `not_publishable`, `fields` enthält `"days": ["required"]` (statt `starts_at`-Prüfung, die bei vorhandenen Tagen bleibt).

- [ ] **Step 1: Failing tests** in `test_events.py`:
  - `test_create_without_days_is_dateless_draft`: POST `{organizer, title_de:"X"}` → 201, `starts_at is None`, `days == []`, Status `draft`.
  - `test_create_with_days_still_works` (bestehender Fall bleibt grün).
  - `test_publish_dateless_draft_is_not_publishable`: mit Kontingent, ohne Tage → Fehlercode `not_publishable`, `fields["days"] == ["required"]`.
  - `test_patch_days_empty_after_set_is_invalid`: Event mit Tagen, PATCH `days: []` → `invalid`, `fields.days` enthält `required`.
  - `test_patch_first_days_on_dateless_draft_sets_bounds`: PATCH mit einem Tag → `starts_at` gesetzt.
  - `test_list_puts_dateless_drafts_last`.
  - `test_copy_dateless_draft`: Kopie gelingt und ist ebenfalls ohne Termin.
  - Team-Einladung / Einladungscode-Mail eines Entwurfs ohne Termin: kein Fehler (Test in der jeweils passenden Testdatei; Mail-Kontext ohne Datum).
- [ ] **Step 2:** Tests laufen lassen → FAIL.
- [ ] **Step 3:** Implementieren. `create_event`: ohne Tage `starts_at/ends_at = None`, `_apply_days` nur mit Tagen. Leere `days` beim Anlegen = wie fehlend. Model-`clean` toleriert `None` bereits. Jede Stelle, die `starts_at` vergleicht und einen Entwurf sehen kann, gegen `None` absichern; Stellen, die nur veröffentlichte/angemeldete Veranstaltungen sehen, bleiben unverändert (im Report auflisten, welche geprüft wurden).
- [ ] **Step 4:** Backend-Tests und ruff → PASS/clean; `makemigrations --check` ohne offene Änderungen.
- [ ] **Step 5:** Commit `feat: Entwürfe ohne Termin („Datum offen“)`.

### Task 2: Dauer als Stunden und Minuten

**Files:**
- Modify: `frontend/src/lib/schedule.ts`, Test `frontend/src/lib/schedule.test.ts`
- Modify: `frontend/src/components/DaysEditor.tsx`
- Modify: `frontend/src/locales/de/translation.json` (`Hours` → „Stunden“, `Minutes` → „Minuten“)

**Interfaces:**
- Produces: `hourOptions(limits: ScheduleLimits): number[]` → `0..floor(max/60)` (heute 0–12).
- Produces: `minuteOptions(limits: ScheduleLimits, hours: number): number[]` → Vielfache von `step_minutes` unter 60, so dass `step ≤ hours*60+m ≤ max` (bei 0 h ohne 0, bei 12 h nur 0).
- Produces: `combineDuration(limits, hours, minutes): number` → klemmt auf die nächste zulässige Dauer (Stundenwechsel auf 12 setzt Minuten 0; Wechsel auf 0 h mit 0 Min. → `step`).

- [ ] **Step 1: Failing tests** (Limits `{step_minutes:15, max_duration_minutes:720, …}`):
  - `hourOptions` → `[0,1,…,12]`.
  - `minuteOptions(l,0)` → `[15,30,45]`; `minuteOptions(l,5)` → `[0,15,30,45]`; `minuteOptions(l,12)` → `[0]`.
  - `combineDuration(l,12,30)` → `720`; `combineDuration(l,0,0)` → `15`; `combineDuration(l,2,30)` → `150`.
- [ ] **Step 2:** `npm test` → FAIL.
- [ ] **Step 3:** Helfer implementieren; im `DaysEditor` das eine Dauer-Select durch zwei Selects (`Stunden`, `Minuten`, je mit eigenem Label, innerhalb eines `role="group"` mit Namen „Dauer“) ersetzen. Altwert außerhalb des Rasters: wie heute als einzelne Option „h:mm (bisher)“ erhalten – beide Selects zeigen ihn, solange nicht geändert (z. B. eine „(bisher)“-Option im Minuten-Select mit dem Restwert); Speichern ohne Änderung schickt den Altwert unverändert.
- [ ] **Step 4:** tsc, vitest → PASS.
- [ ] **Step 5:** Commit `feat: Dauer in Stunden und Minuten`.

### Task 3: Schlanker Anlegen-Dialog und „Datum offen“ in der Oberfläche

**Files:**
- Create: `frontend/src/components/QuickCreateEvent.tsx`
- Modify: `frontend/src/pages/events/EventList.tsx` (Knopf klappt das Feld darunter auf; Termin-Spalte „Datum offen“)
- Delete: `frontend/src/pages/events/EventNew.tsx`; `frontend/src/main.tsx`: `veranstaltungen/neu` → `<Navigate to="/veranstaltungen" replace />`
- Modify: `frontend/src/api/types.ts` (`starts_at: string | null`, `ends_at: string | null`; `EventInput.days` optional), `frontend/src/lib/events.ts` (+ Test), `frontend/src/pages/events/EventEditor.tsx` (Übersicht: leeres Tage-Feld mit „Tag hinzufügen“), `ParticipantDetail.tsx`/`lib/inquiries.ts` nur falls Typfehler
- Modify: `frontend/src/lib/schedule.ts` (`validateDays` / `sameDays` mit leerer Liste), DaysEditor: „Tag hinzufügen“ auch bei 0 Tagen
- Modify: Übersetzungen

**Interfaces:**
- Consumes: Task 1 (POST ohne `days`, `starts_at: null`, `days: ["required"]` bei Publish).
- Produces: `eventDateLabel(event: {starts_at: string|null; ends_at: string|null}, lang: string, t): string` in `lib/events.ts` → `formatDateRange(...)` oder `t("Date open")` („Datum offen“). Task 4 nutzt sie im Kopf.
- Produces: `publishProblems` kennt `days: ["required"]` → „Legen Sie Datum und Uhrzeit fest.“ (Key `Set the date and time.`).

- [ ] **Step 1: Failing tests** in `lib/events.test.ts`: `eventDateLabel` mit `null` → „Datum offen“ (tDe); mit Daten → wie `formatDateRange`. `publishProblems({days:["required"]}, tDe)` → `["Legen Sie Datum und Uhrzeit fest."]`.
- [ ] **Step 2:** FAIL.
- [ ] **Step 3:** Implementieren. `QuickCreateEvent`: Props `organizers: OrganizerRef[]`, `onCancel()`; Felder Veranstalter (nur bei >1, sonst fest), Titel (Pflicht, `maxLength=200`, Autofokus), Knöpfe **Anlegen** (primär, deaktiviert ohne Titel/Veranstalter oder während des Speicherns) und **Abbrechen**; Escape bricht ab, Fokus geht zurück auf den Knopf **Neue Veranstaltung**; Fehler per `ErrorNote`. Nach Erfolg `navigate(\`/veranstaltungen/${id}\`)` (Task 4 sorgt für Einrichten › Übersicht bei neuer Veranstaltung ohne gemerkten Reiter). Der Knopf hat `aria-expanded`. Keine Hinweise auf „später“.
- [ ] **Step 4:** tsc, vitest, check:dialogs → PASS. Im Browser: anlegen mit einem und mit mehreren Veranstaltern (Systemadmin), Liste zeigt „Datum offen“, Übersicht zeigt leeres Tage-Feld, Veröffentlichen nennt das fehlende Datum.
- [ ] **Step 5:** Commit `feat: Neue Veranstaltung mit Titel und Veranstalter; Datum offen`.

### Task 4: Zwei Menüebenen, gemerkter Reiter, Datum im Kopf

**Files:**
- Create: `frontend/src/lib/eventNav.ts`, Test `frontend/src/lib/eventNav.test.ts`
- Modify: `frontend/src/pages/events/EventEditor.tsx` (Navigation, Kopf), `frontend/src/pages/events/EventList.tsx` und weitere Links auf Veranstaltungen (`eventHref`), Übersetzungen

**Interfaces:**
- Consumes: `eventDateLabel` (Task 3).
- Produces in `lib/eventNav.ts`:
  - `EVENT_SECTIONS: readonly { key: "setup" | "inform" | "run"; label: string; tabs: readonly { path: string; label: string }[] }[]` – Reihenfolge exakt wie in der Spec (Übersicht = `""`, `kontingente`, `fragen`, `team`, `einstellungen` | `seiten`, `mitteilungen` | `teilnehmende`, `beitraege`, `programm`).
  - `sectionOf(subpath: string): "setup" | "inform" | "run"` – erstes Pfadsegment nach `/veranstaltungen/:id/` (`teilnehmende/12` → `run`; unbekannt/leer → `setup`).
  - `rememberTab(eventId: number, tab: string, storage?: Pick<Storage,"getItem"|"setItem">): void` und `rememberedTab(eventId: number, storage?): string | null` – nur bekannte Reiterpfade (`""` zählt als bekannt), Schlüssel `ticketbar:event-tab:<id>`, Fehler des Speichers schlucken.
  - `eventHref(eventId: number, storage?): string` → `/veranstaltungen/<id>` plus `/<gemerkter Reiter>`, falls einer gemerkt ist.

- [ ] **Step 1: Failing tests** in `eventNav.test.ts`: `sectionOf("")`→`setup`, `sectionOf("kontingente")`→`setup`, `sectionOf("mitteilungen/3")`→`inform`, `sectionOf("teilnehmende/12")`→`run`, `sectionOf("quatsch")`→`setup`; `rememberTab`/`rememberedTab` mit Fake-Storage-Rundlauf; unbekannter gespeicherter Pfad → `null`; Storage, dessen Methoden werfen → kein Fehler, `null`; `eventHref(7, leer)` → `/veranstaltungen/7`, nach `rememberTab(7,"programm")` → `/veranstaltungen/7/programm`; Reihenfolge und Inhalt von `EVENT_SECTIONS` (alle zehn bisherigen Pfade genau einmal).
- [ ] **Step 2:** FAIL.
- [ ] **Step 3:** Implementieren.
  - Editor: obere `nav` (Name „Bereiche“) mit drei Links; Ziel = erster Reiter des Bereichs; aktiv = `sectionOf`. Untere `nav` (Name = Bereichsname) mit den Reitern des aktiven Bereichs im bisherigen Reiterstil; die obere Ebene deutlich davon unterscheidbar (z. B. größere, fette Schrift oder Pillen). `aria-current="page"` setzt NavLink.
  - Merken: bei jedem Wechsel des ersten Pfadsegments `rememberTab` mit dem Reiterpfad (ohne Unterseiten-ID).
  - Einstieg: keine Umleitung im Editor. Links, die eine Veranstaltung öffnen (Verwaltungsliste `EventList`, und jede weitere Stelle in `src/pages`/`src/components`, die auf `/veranstaltungen/${id}` ohne Reiter verlinkt – per grep finden), nutzen `eventHref(id)`. So bleibt ein Klick auf „Übersicht“ im Editor die Übersicht.
  - Kopf: unter dem Titel eine Zeile mit `eventDateLabel` in `text-base font-semibold text-slate-900 dark:text-slate-100` (oder vergleichbar deutlich), daneben kleiner Status-Badge und Veranstalter.
  - Intro des Editors an die Bereiche anpassen: „Richten Sie die Veranstaltung ein, informieren Sie die Teilnehmenden und führen Sie sie durch. Änderungen gelten, sobald Sie speichern.“ (Key englisch, Deutsch exakt so).
- [ ] **Step 4:** tsc, vitest, check:dialogs → PASS; im Browser: Bereichswechsel, Unterseite eines Teilnehmenden markiert „Durchführen“, Wiederöffnen aus der Liste landet auf dem gemerkten Reiter, schmale Breite (375 px) ohne waagerechtes Scrollen der Seite, Dunkelmodus lesbar.
- [ ] **Step 5:** Commit `feat: Editor in Bereiche gegliedert, Reiter gemerkt, Datum im Kopf`.

### Task 5: Anleitung

**Files:**
- Modify: `website/anleitung/veranstaltung.md` (Anlegen: Veranstalter + Titel, „Datum offen“, Veröffentlichen verlangt Datum; Dauer als Stunden/Minuten; die drei Bereiche mit ihren Reitern; gemerkter Reiter)
- Modify: übrige Seiten unter `website/anleitung/`, die „Reiter **X**“ nennen – wo nötig als „Bereich › Reiter“, z. B. „**Durchführen › Programm**“; nur Fundstellen, die sonst missverständlich wären.

- [ ] **Step 1:** `grep -rn "Reiter" website/anleitung` und anpassen.
- [ ] **Step 2:** `mkdocs build --strict` (wie im Projekt üblich, siehe README/CI) → OK.
- [ ] **Step 3:** Commit `docs: Anleitung zu Bereichen, Anlegen und Datum offen`.
