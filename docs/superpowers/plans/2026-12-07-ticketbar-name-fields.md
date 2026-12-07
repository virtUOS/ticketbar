# Namensfelder und geschlechtsneutrale Texte Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Die Anmeldung erfragt Titel, Vorname und Nachname statt eines Namens; die deutschen Texte sprechen von „Einrichtung“ statt „Veranstalter“ und sind geschlechtsneutral.

**Architecture:** `Registration` bekommt `title`/`first_name`/`last_name`; `name` bleibt als zusammengesetzter Anzeigename, damit alle Leser unverändert bleiben. Das öffentliche Formular schickt drei Felder; der Export hat drei Spalten. Die Sprachänderungen betreffen nur deutsche Übersetzungen und die Anleitung.

**Tech Stack:** Django 5.2/DRF, React 18, vitest (ohne DOM), gettext (`backend/locale/de/LC_MESSAGES/django.po` + `.mo`), mkdocs.

**Spec:** `docs/superpowers/specs/2026-12-07-ticketbar-name-fields-design.md`

## Global Constraints

- Feldgrenzen: `title` ≤ 50, `first_name` ≤ 70, `last_name` ≤ 70; `name` bleibt `max_length=200` (50+70+70+2 Leerzeichen passt).
- Zusammengesetzter Name: `" ".join(teil for teil in (title, first_name, last_name) if teil)`, jeweils getrimmt.
- Keine Anrede, kein Geschlechtsfeld; Begleitpersonen und Mitwirkende unverändert.
- Öffentliches Bundle: Import-Grenze (nie aus `src/pages`, `src/components`, `src/api/manage.ts`, `src/session.ts`), Budget 120 KiB gzip, eigene i18n in `src/public/locales/`.
- UI-Texte: Englisch als Key; Deutsch in `frontend/src/locales/de/translation.json` bzw. `frontend/src/public/locales/de.json`; Backend über `django.po` (danach `compilemessages`).
- SPDX-Header in neuen Dateien; `package-lock.json` nicht umschreiben lassen.

## Review Focus

1. Alte, noch geöffnete Formularseite schickt nur `name` → Anmeldung klappt, Name wird geteilt (Task 1, `test_legacy_name_only`).
2. Nur Leerzeichen in Vor- oder Nachname → Feldfehler `required`, nicht 500 (Task 1).
3. Titel leer → zusammengesetzter Name ohne führendes Leerzeichen (Task 1, `test_compose_name`).
4. Bestehender Name aus einem Wort oder mit mehreren Leerzeichen → Migration ohne Fehler (Task 1, Migrationstest).
5. Serverfehler `first_name`/`last_name`/`title` landen am richtigen Formularfeld, nicht nur in der Zusammenfassung (Task 2, `fieldErrorsFromServer`-Test).

---

### Task 1: Backend – Felder, Migration, Anmelde-API, Export

**Files:**
- Modify: `backend/registrations/models.py` (Felder; `compose_name(title, first_name, last_name) -> str` als Modulfunktion), Migration `backend/registrations/migrations/00xx_registration_name_parts.py` (Schema + Daten, Rückweg: nichts tun)
- Modify: `backend/registrations/serializers.py` (`RegistrationInputSerializer`), `backend/registrations/api.py`, `backend/registrations/services.py` (`register(..., title, first_name, last_name, ...)` statt `name=`; setzt `name=compose_name(...)`)
- Modify: `backend/manage/exports.py` (Spalten `pgettext("export column", "Title")`, `"First name"`, `"Last name"` statt `"Name"`), `backend/mailing/management/commands/mail_samples.py` (Beispiel mit Titel „Dr.“), `backend/events/management/commands/seed_demo.py` falls dort Anmeldungen mit `name=` entstehen
- Modify: alle Tests und Aufrufer von `services.register(name=…)` (grep)
- Modify: `backend/locale/de/LC_MESSAGES/django.po` (neue Exportspalten „Titel“, „Vorname“, „Nachname“), dann `compilemessages`

**Interfaces:**
- Produces API: `POST` Anmeldung nimmt `title` (optional, Standard `""`), `first_name`, `last_name`; Fehler `{"code": "invalid", "fields": {"first_name": ["required"], ...}}`, Codes `required`/`max_length` (Feldfehler-Codes wie bei den übrigen Feldern dieses Serializers). Ein Body mit `name` und ohne `first_name`/`last_name` wird per `split_name(name) -> tuple[str, str]` (`rpartition(" ")` nach Trimmen und Zusammenfassen mehrfacher Leerzeichen; ein Wort → `("", wort)`) angenommen.
- Produces: `registrations.models.compose_name`, `registrations.models.split_name` (Migration nutzt eine eigene Kopie der Teilung, nicht den Import).

- [ ] **Step 1: Tests schreiben**
  - `test_compose_name`: `compose_name(" Dr. ", "Kim", "Muster") == "Dr. Kim Muster"`; `compose_name("", "Kim", "Muster") == "Kim Muster"`.
  - `test_split_name`: `"Kim  Lou Muster"` → `("Kim Lou", "Muster")`; `"Muster"` → `("", "Muster")`.
  - API: Anmeldung mit `title: "Prof. Dr.", first_name: "Kim", last_name: "Muster"` → gespeichert, `name == "Prof. Dr. Kim Muster"`, Bestätigungsmail beginnt mit „Hallo Prof. Dr. Kim Muster,“ (deutsch).
  - API: `first_name: "  "` → 400 `fields.first_name == ["required"]`; `title` mit 51 Zeichen → `fields.title == ["max_length"]`.
  - `test_legacy_name_only`: Body nur mit `name: "Kim Muster"` → 201, `first_name == "Kim"`, `last_name == "Muster"`.
  - Export: Kopfzeile enthält „Titel“, „Vorname“, „Nachname“ (deutsch) und nicht mehr „Name“; Zeile enthält die drei Werte.
  - Migrationstest: Anmeldungen „Kim Muster“, „Muster“, „Anna Lena  Muster“ → (`Kim`,`Muster`), (`""`,`Muster`), (`Anna Lena`,`Muster`); `name` unverändert.
- [ ] **Step 2: Laufen lassen, scheitern** – `docker compose exec backend python manage.py test registrations manage.tests.test_export mailing`
- [ ] **Step 3: Implementieren**
- [ ] **Step 4: Prüfen** – `docker compose exec backend python manage.py compilemessages -l de`, volle Backend-Tests, ruff (Befehle aus `CLAUDE.md`); `python manage.py migrate`; `python manage.py mail_samples`.
- [ ] **Step 5: Commit** – `git commit -m "feat: Anmeldung mit Titel, Vorname und Nachname"`

---

### Task 2: Öffentliches Formular

**Files:**
- Modify: `frontend/src/public/lib/form.ts` (+ Test): `FormValues` bekommt `title`, `firstName`, `lastName` statt `name`; `validate` mit Keys `firstName` („Please enter your first name.“), `lastName` („Please enter your last name.“); `buildBody` schickt `title`, `first_name`, `last_name` (getrimmt); `SERVER_FIELDS` ergänzt `title: "title"`, `first_name: "firstName"`, `last_name: "lastName"`.
- Modify: die Formular-Komponente unter `frontend/src/public/` (dort, wo heute `values.name` gebunden ist): Felder „Title“ (Hinweis „Optional, e.g. “Dr.”“, `datalist` mit „Dr.“, „Prof.“, „Prof. Dr.“, `autoComplete="honorific-prefix"`), „First name“ (`given-name`), „Last name“ (`family-name`); Titel schmal, Vor- und Nachname ab `sm` nebeneinander.
- Modify: `frontend/src/public/locales/de.json` (Titel, Vorname, Nachname, Hinweis, beide Fehlermeldungen; alte Keys von „name“ entfernen, falls verwaist).

**Interfaces:**
- Consumes: API aus Task 1.

- [ ] **Step 1: Tests** (`form.test.ts`): leerer Vorname → `errors.firstName`; leerer Titel ist kein Fehler; `buildBody` liefert `{title: "Dr.", first_name: "Kim", last_name: "Muster"}` und kein `name`; `fieldErrorsFromServer({first_name: ["required"]})` → `{fields: {firstName: …}, general: false}`.
- [ ] **Step 2: Laufen lassen, scheitern** – `docker compose exec frontend npm test`
- [ ] **Step 3: Implementieren**
- [ ] **Step 4: Prüfen** – `npx tsc -b`, `npm test`, `npm run check:bundle`; im Browser eine Anmeldung auf einer veröffentlichten Demo-Veranstaltung mit Titel absenden, Mail in Mailpit (8025) zeigt „Hallo Dr. … ,“.
- [ ] **Step 5: Commit** – `git commit -m "feat: Anmeldeformular mit Titel, Vorname und Nachname"`

---

### Task 3: Geschlechtsneutrale deutsche Texte

**Files:**
- Modify: `frontend/src/locales/de/translation.json`, `frontend/src/public/locales/de.json`, `backend/locale/de/LC_MESSAGES/django.po` (+ `compilemessages`), `website/**/*.md`, ggf. deutsche Texte in Backend-Code außerhalb von gettext (grep)

- [ ] **Step 1: Bestandsaufnahme** – `grep -rn -E "Veranstalter|Benutzer|Teilnehmer[^i]|Teilnehmern|Nutzer|Ansprechpartner|Mitarbeiter|Organisator|Einrichtung" <Dateien>`; jede Fundstelle einordnen.
- [ ] **Step 2: Ersetzen** nach diesen Regeln:
  - „Veranstalter“ (Rolle/Objekt, alle Kasus) → „Einrichtung“ mit angepasstem Artikel und Kongruenz („des Veranstalters“ → „der Einrichtung“, „für diesen Veranstalter“ → „für diese Einrichtung“, „Veranstalter wählen“ → „Einrichtung wählen“).
  - Der Verwaltungsbereich (Navigation `Setup`, Seite `/einrichtung`, Hinweise „Einrichtung → Orte“, „Einrichtung › Mitglieder“, Überschrift „Einrichtung“) → „Verwaltung“. Achtung: erst den Bereich umbenennen, dann „Veranstalter“, sonst entstehen Doppeldeutigkeiten.
  - „Benutzername“ → „Kennung“, „Benutzermenü“ → „Kontomenü“, übrige generische Maskulina neutral („Teilnehmer“ → „Teilnehmende“, „Nutzer“ → „Personen“ o. ä.).
  - Englische Texte und Keys unverändert; Code, Adressen und API-Felder unverändert.
- [ ] **Step 3: Prüfen** – erneuter grep zeigt nur bewusst belassene Treffer (in der Commit-Nachricht aufzählen); Frontend `npm test` (Key-Tests), `npx tsc -b`, `check:bundle`; Backend `compilemessages` und volle Tests (Tests, die deutsche Texte prüfen, anpassen); `mkdocs build --strict` wie im Repo üblich.
- [ ] **Step 4: Commit** – `git commit -m "docs/i18n: Einrichtung statt Veranstalter, Verwaltung, neutrale Texte"`
