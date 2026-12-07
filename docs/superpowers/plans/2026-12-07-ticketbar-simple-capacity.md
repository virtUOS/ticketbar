# Plätze insgesamt Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Die Übersicht einer Veranstaltung bekommt eine Karte „Teilnahme“ mit Plätzen insgesamt, Bestätigung und „Wenn voll“; dahinter steht still ein einziges Kontingent.

**Architecture:** Reine Logik in `frontend/src/lib/capacity.ts` (einfach oder aufgeteilt, Formularwerte, Kontingent-Eingabe); die Karte in `frontend/src/pages/events/CapacityCard.tsx`, eingebunden in das Formular von `EventOverview` (ein Speichern-Knopf). Server unverändert, genutzt wird die vorhandene Kontingent-API (`listQuotas`, `createQuota`, `patchQuota`).

**Tech Stack:** React 18, TypeScript, vitest (ohne DOM), react-i18next, mkdocs.

**Spec:** `docs/superpowers/specs/2026-12-07-ticketbar-simple-capacity-design.md`

## Global Constraints

- Keine Server-, Modell- oder Platzvergabe-Änderung.
- Die Karte überschreibt nie feinere Einstellungen: bearbeitbar nur bei 0 Kontingenten oder genau 1 „einfachen“ (öffentlich, `opens_at`/`closes_at` leer, `acceptance` `auto` oder `review`, `release_to` leer).
- Standard-Kontingent: Name `t("General")` (de „Allgemein“), `access: "public"`, ohne Zeitfenster, ohne Weitergabe, `position: 0`.
- UI-Texte: Englisch als Key, Deutsch in `frontend/src/locales/de/translation.json`; Fehler über `fieldError`/`ErrorNote`; SPDX-Header in neuen Dateien; `package-lock.json` nicht umschreiben.
- Neue Dateien unter `src/pages`/`src/lib` gehören nicht ins öffentliche Bundle (keine Importe aus `src/public`).

## Review Focus

1. Veranstaltung ohne Kontingent, Feld leer gelassen, anderes Feld geändert → Speichern legt **kein** Kontingent an (Task 1 `capacityInput` liefert `null`).
2. Plätze unter die vergebenen gesenkt → Fehler am Feld „Plätze insgesamt“, Veranstaltungsteil bleibt gespeichert (Task 2, Browser-Check).
3. Ein Kontingent mit Code-Zugang oder Zeitfenster → Karte nur Zusammenfassung, nichts wird überschrieben (Task 1 `isSimple`-Tests).
4. „Automatisch bis N“ zählt als nicht einfach (Task 1).
5. Nur-Lese-Ansicht (`readOnly`) → Felder gesperrt, kein Anlegen (Task 2).

---

### Task 1: Reine Logik `capacity.ts`

**Files:**
- Create: `frontend/src/lib/capacity.ts`, `frontend/src/lib/capacity.test.ts`

**Interfaces:**
- Produces:
  - `type CapacityForm = { seats: string; acceptance: "auto" | "review"; when_full: QuotaWhenFull }`
  - `isSimple(q: Quota): boolean`
  - `capacityMode(quotas: readonly Quota[]): { kind: "simple"; quota: Quota | null } | { kind: "split"; seats: number; count: number }`
  - `capacityForm(quota: Quota | null): CapacityForm` (ohne Kontingent: `seats: ""`, `acceptance: "auto"`, `when_full: "waitlist"`)
  - `sameCapacity(a: CapacityForm, b: CapacityForm): boolean` (Plätze getrimmt verglichen)
  - `capacityInput(form: CapacityForm, quota: Quota | null, name: string): QuotaInput | null` – ohne Kontingent und mit leeren Plätzen `null`; ohne Kontingent sonst volles Anlegen (`name`, `seats`, `access: "public"`, `acceptance`, `when_full`, `position: 0`); mit Kontingent nur `seats`, `acceptance`, `when_full`. Leere Plätze bei vorhandenem Kontingent werden als `""` geschickt (die API meldet das Feld, wie in `EventQuotas.toInput`).

- [ ] **Step 1: Tests** in `capacity.test.ts`:
  - `isSimple`: öffentlich+auto → true; `access: "code"`, `opens_at` gesetzt, `closes_at` gesetzt, `acceptance: "auto_until"`, `release_to` gesetzt → je false.
  - `capacityMode([])` → `{kind: "simple", quota: null}`; ein einfaches → `simple` mit diesem; zwei Kontingente (12 + 8) → `{kind: "split", seats: 20, count: 2}`; ein nicht einfaches mit 30 → `{kind: "split", seats: 30, count: 1}`.
  - `capacityForm(null)` → `{seats: "", acceptance: "auto", when_full: "waitlist"}`; mit Kontingent 30/review/closed → `{seats: "30", acceptance: "review", when_full: "closed"}`.
  - `capacityInput({seats: "", …}, null, "Allgemein")` → `null`; `capacityInput({seats: "30", acceptance: "auto", when_full: "waitlist"}, null, "Allgemein")` → `{name: "Allgemein", seats: 30, access: "public", acceptance: "auto", when_full: "waitlist", position: 0}`; mit Kontingent → genau `{seats, acceptance, when_full}`.
  - `sameCapacity({seats: " 30 "…}, {seats: "30"…})` → true.
- [ ] **Step 2: Fehlschlag prüfen** – `docker compose exec frontend npx vitest run src/lib/capacity.test.ts`
- [ ] **Step 3: Implementieren**
- [ ] **Step 4: Prüfen** – derselbe Befehl grün, `docker compose exec frontend npx tsc -b`
- [ ] **Step 5: Commit** – `feat: Logik für Plätze insgesamt`

---

### Task 2: Karte „Teilnahme“, Texte, Anleitung

**Files:**
- Create: `frontend/src/pages/events/CapacityCard.tsx`
- Modify: `frontend/src/pages/events/EventEditor.tsx` (`EventOverview`), `frontend/src/pages/events/EventQuotas.tsx` (Einleitung), `frontend/src/lib/events.ts` (`PUBLISH_PROBLEMS["quotas:required"]`) + Test, `frontend/src/locales/de/translation.json`, `website/anleitung/` (Seite der Übersicht und `kontingente.md`)

**Interfaces:**
- Consumes: Task 1.
- `CapacityCard` ist präsentational: Props `{ quotas: Quota[] | null; form: CapacityForm; onChange(p: Partial<CapacityForm>): void; error?: string; readOnly: boolean; eventId: number }`; Link zum Reiter `kontingente` (relativer `Link` wie die übrige Editor-Navigation).

- [ ] **Step 1: Test** in `events.test.ts`: `publishProblems({quotas: ["required"]}, t)` → `["Enter the total number of seats in the overview."]`.
- [ ] **Step 2: Fehlschlag prüfen**, dann implementieren:
  - `EventOverview` lädt `listQuotas(event.id)`; Grundlinie und Formular der Karte aus `capacityForm(mode.quota)`; `dirty` berücksichtigt `!sameCapacity(...)` (nur im Modus `simple`).
  - Speichern: erst `patchEvent` (falls Event-Patch nicht leer), dann `capacityInput(...)` → `createQuota`/`patchQuota` (falls nicht `null` und geändert), dann Kontingente neu laden und Editor-Kontext `reload()` (Auslastung im Kopf). Fehler des Kontingents: `error` setzen; `fieldError(fields, "seats", t)` erscheint am Feld „Plätze insgesamt“; `OVERVIEW_FIELDS` um `seats` ergänzen, damit die Zusammenfassung ihn nicht doppelt zeigt.
  - Karte (Überschrift `t("Participation")`, nach „Zeit und Ort“): Felder `t("Total seats")` (Zahl, `min=0`, schmal), `t("Confirm registrations")` (`Automatic` / `After review by the team`), `t("When all seats are taken")` (`Waiting list` / `No further registrations`), mit den Hinweisen aus `EventQuotas` (`ACCEPTANCE_HINT`/`WHEN_FULL_HINT` dafür exportieren, nicht kopieren). Darunter `t("Need early-bird seats or a reserve with invitation codes?")` + Link `t("Split into quotas")`.
  - Modus `split`: Text `t("{{seats}} seats in {{count}} quotas", …)` bzw. bei `count === 1` `t("{{seats}} seats in one quota with its own rules")`, Link `t("Edit quotas")`.
  - Solange `quotas === null` (lädt/Fehler): Karte zeigt „Loading…“ bzw. `ErrorNote`, keine Felder.
  - Einleitung in `EventQuotas`: neuer Key `"Optional: quotas split the total seats, e.g. early bird, general and a reserve by invitation code. The total is the sum of all quotas."` (alter Key entfernen).
  - Deutsch: Teilnahme; Plätze insgesamt; Anmeldungen bestätigen; Wenn alle Plätze vergeben sind; Keine weiteren Anmeldungen; Brauchen Sie Frühbuchung oder eine Reserve mit Einladungscodes?; In Kontingente aufteilen; Kontingente bearbeiten; „{{seats}} Plätze in {{count}} Kontingenten“; „{{seats}} Plätze in einem Kontingent mit eigenen Regeln“; Allgemein; „Geben Sie in der Übersicht die Plätze insgesamt an.“; Einleitung „Optional: Kontingente teilen die Plätze insgesamt auf, z. B. Frühbuchung, allgemein und eine Reserve mit Einladungscode. Die Gesamtzahl ist die Summe aller Kontingente.“ Verwaiste Keys entfernen.
  - Anleitung: Abschnitt „Teilnahme“ auf der Seite zur Übersicht; `kontingente.md` beginnt mit dem Hinweis, dass Kontingente optional sind.
- [ ] **Step 3: Prüfen** – `npx tsc -b`, `npm test`, `npm run check:dialogs`, `npm run check:bundle`; `mkdocs build --strict -f website/mkdocs.yml`; im Browser (localhost:5181): neue Veranstaltung → 20 Plätze speichern → Reiter zeigt „Allgemein“ mit 20; zweites Kontingent anlegen → Karte zeigt Zusammenfassung.
- [ ] **Step 4: Commit** – `feat: Karte Teilnahme mit Plätzen insgesamt`
