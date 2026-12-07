# Vorschau des Anmeldeformulars Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ein Knopf in der Verwaltung öffnet die echte öffentliche Veranstaltungsseite mit Anmeldeformular als Vorschau, auch für Entwürfe; Absenden ist gesperrt.

**Architecture:** Die Verwaltung stellt einen signierten, 1 Stunde gültigen Schlüssel aus (`django.core.signing`); eine neue öffentliche Lese-Adresse liefert damit `public_event(...)` für jeden Status; das öffentliche Bundle bekommt die Route `/vorschau/:token`, die `EventPage` im Vorschau-Modus nutzt.

**Tech Stack:** Django 5.2/DRF, React 18, react-router, vitest (ohne DOM), mkdocs.

**Spec:** `docs/superpowers/specs/2026-12-07-ticketbar-form-preview-design.md`

## Global Constraints

- Salt `ticketbar.form-preview`, Gültigkeit 3600 Sekunden; Inhalt nur die Veranstaltungs-ID.
- Ein GET ändert nie Zustand; Schlüssel ausstellen ist ein GET.
- Öffentliches Bundle: nie aus `src/pages`, `src/components`, `src/api/manage.ts`, `src/session.ts` importieren; Budget 120 KiB gzip; Fetch mit `credentials: "omit"`; eigene i18n in `src/public/locales/` (Deutsch in `de.json`).
- Die echte Seite `/e/:slug` und das Embed verhalten sich unverändert.
- UI-Texte: Englisch als Key; Verwaltung Deutsch in `frontend/src/locales/de/translation.json`; Fehler über `errorText`/`ErrorNote` bzw. `publicErrorText`; SPDX-Header in neuen Dateien; `package-lock.json` nicht umschreiben.

## Review Focus

1. Schlüssel einer anderen Veranstaltung oder manipuliert → 404, keine Daten (Task 1).
2. Abgelaufener Schlüssel → 404 `preview_expired`, die Seite zeigt den Hinweis zum Neu-Öffnen (Task 1, Task 2).
3. Jemand ohne Recht auf die Veranstaltung fordert einen Schlüssel an → 403/404 wie beim Lesen der Veranstaltung (Task 1).
4. Vorschau einer gelöschten Veranstaltung → 404 `not_found` (Task 1).
5. In der Vorschau wird nie `register` aufgerufen, auch nicht per Enter (Task 2).

---

### Task 1: Backend – Schlüssel und öffentliche Vorschau-Daten

**Files:**
- Modify: `backend/manage/urls.py`, `backend/manage/views/events.py` (neue View `EventPreviewTokenView`, Rechte wie `EventDetailView` GET)
- Create or Modify: `backend/registrations/preview.py` mit `make_preview_token(event_id: int) -> str` und `read_preview_token(token: str) -> int` (wirft `PreviewExpired` bzw. `PreviewInvalid`)
- Modify: `backend/registrations/urls.py` (`preview/<str:token>/`), `backend/registrations/api.py` (`PublicPreviewView(_PublicView)`)
- Test: `backend/manage/tests/test_events.py`, `backend/registrations/tests/test_api.py`

**Interfaces:**
- Produces API: `GET /api/manage/events/<pk>/preview-token/` → `200 {"token": str}`; `GET /api/public/preview/<token>/` → `200` = `public_event(event)` + `"preview": true` (Sprache wie `PublicEventView`); Fehler `404 {"code": "preview_expired"}` bzw. `404` mit dem bisherigen `NOT_FOUND`.

- [ ] **Step 1: Tests**
  - Teammitglied bekommt Schlüssel; Person ohne Zugriff bekommt denselben Status wie bei `GET /api/manage/events/<pk>/`.
  - Vorschau eines **Entwurfs** liefert 200 mit `title`, `questions` und `preview: true`.
  - Abgelaufen (`signing` mit `max_age`, Zeit per `unittest.mock.patch` auf `time.time` oder `freezegun`, falls schon im Projekt) → 404 `preview_expired`.
  - Manipulierter Schlüssel → 404 `not_found`; Schlüssel für gelöschte Veranstaltung → 404 `not_found`.
  - Der Vorschau-GET legt keine Anmeldung an und ändert die Veranstaltung nicht.
- [ ] **Step 2: Fehlschlag prüfen** – `docker compose exec backend python manage.py test manage.tests.test_events registrations.tests.test_api`
- [ ] **Step 3: Implementieren**
- [ ] **Step 4: Prüfen** – volle Backend-Tests und ruff (Befehle aus `CLAUDE.md`)
- [ ] **Step 5: Commit** – `feat: Vorschau-Schlüssel und öffentliche Vorschau-Daten`

---

### Task 2: Öffentliche Seite `/vorschau/:token`

**Files:**
- Modify: `frontend/src/public/api.ts` (`getPreview<T>(token: string, lang: Lang)`), `frontend/src/public/router.tsx` (Route `/vorschau/:token`), `frontend/src/public/pages/EventPage.tsx` (Vorschau-Modus), `frontend/src/public/components/RegistrationForm.tsx` (Prop `preview?: boolean`), `frontend/src/public/lib/errors.ts` (Text für `preview_expired`), `frontend/src/public/locales/de.json`
- Test: vorhandene Tests unter `frontend/src/public/` ergänzen (Route in `routes` vorhanden, `publicErrorText("preview_expired")`, reine Hilfsfunktion für „Formular zeigen?“ falls ausgelagert)

**Interfaces:**
- Consumes: API aus Task 1.

- [ ] **Step 1: Tests** – Route `/vorschau/:token` existiert; `publicErrorText("preview_expired", t)` liefert „The preview has expired. Please open it again in the management area.“; falls die Entscheidung „Formular zeigen“ in eine reine Funktion wandert: im Vorschau-Modus `true` auch bei `registration_open: false`.
- [ ] **Step 2: Fehlschlag prüfen**, dann implementieren:
  - Vorschau-Modus lädt über `getPreview`, zeigt das Formular immer, blendet `EventTabs` aus, zeigt oben das Band „Preview – this is how the registration form looks. Registering is not possible here.“ (de: „Vorschau – so sieht das Anmeldeformular aus. Anmelden ist hier nicht möglich.“), setzt `<meta name="robots" content="noindex">` solange die Seite offen ist.
  - `RegistrationForm` mit `preview`: Prüfung der Pflichtfelder läuft, aber `register` wird nie aufgerufen; der Absenden-Knopf ist gesperrt mit Hinweis „Not possible in the preview“ (de: „In der Vorschau nicht möglich“).
  - Codes (`?code=`) im Vorschau-Modus ignorieren.
- [ ] **Step 3: Prüfen** – `npx tsc -b`, `npm test` (inkl. `imports.test.ts`, `locales.test.ts`), `npm run check:bundle`
- [ ] **Step 4: Commit** – `feat: öffentliche Vorschau des Anmeldeformulars`

---

### Task 3: Knöpfe in der Verwaltung, Anleitung

**Files:**
- Modify: `frontend/src/api/manage.ts` (`getPreviewToken(eventId: number): Promise<{ token: string }>`), `frontend/src/pages/events/EventQuestions.tsx` (Knopf neben „Neue Frage“), `frontend/src/pages/events/EmbedCode.tsx` (Knopf für alle Status), `frontend/src/locales/de/translation.json`, `website/anleitung/fragen.md`
- Create (falls sinnvoll): `frontend/src/components/FormPreviewButton.tsx`

- [ ] **Step 1: Implementieren** – Link im Knopf-Stil „View registration form“ (de „Anmeldeformular ansehen“) als echtes `<a href="/vorschau/<token>" target="_blank" rel="noopener">`, damit kein Popup-Blocker greift: den Schlüssel beim Anzeigen holen und ihn erneuern, wenn er älter als 50 Minuten ist (beim Fokus/Überfahren des Links oder per Intervall); solange kein Schlüssel da ist, ist der Link deaktiviert dargestellt. Das Alter-Prüfen als reine Funktion (`previewTokenStale(fetchedAt: number, now: number): boolean`, Grenze 50 min) mit vitest-Test. Screenreader-Zusatz „opens in a new tab“ wie in `EmbedCode`. Fehler über `ErrorNote`.
- [ ] **Step 2: Prüfen** – `npx tsc -b`, `npm test`, `npm run check:dialogs`; `mkdocs build --strict -f website/mkdocs.yml`.
- [ ] **Step 3: Commit** – `feat: Knopf Anmeldeformular ansehen`
