# ticketBAR Plan 1c – Öffentliche Seiten, Embed, Löschfristen Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Teilnehmende melden sich über eine schlanke öffentliche Seite oder ein
in TYPO3 eingebettetes iframe an, sehen ihren Status auf „Meine Anmeldung“,
bestätigen und sagen per Knopfdruck ab; Personendaten werden nach einer
einstellbaren Frist gelöscht, die Statistik bleibt als Zahlen erhalten. Damit
ist Stufe 1 der Spec vollständig.

**Architecture:** Ein zweiter Vite-Einstieg `public.html` mit eigenem, kleinem
Bundle (`frontend/src/public/`) bedient `/e/<slug>` (Veranstaltung + Anmeldung),
`/r/<token>` („Meine Anmeldung“), `/embed` (iframe-Variante) sowie
`/datenschutz` und `/barrierefreiheit`. Das Bundle importiert nichts aus der
Verwaltungs-SPA (Import-Grenze per Test) und hat ein gzip-Budget. Nur `/embed`
ist einbettbar (CSP `frame-ancestors` aus `TICKETBAR_FRAME_ANCESTORS`), Höhe
über `postMessage` und `public/embed-resizer.js` nach dem Muster von
orientierBAR. Löschfristen laufen als `tick`-Schritt über einen Service, der
vor dem Löschen einen Statistik-Snapshot schreibt.

**Tech Stack:** Django/DRF (bestehende öffentliche API `registrations/api.py`),
React 18 + react-router 6 + Tailwind mit dem `@basicbar/ui`-Preset (nur
`base.css`, Theme, `RichText`), Vitest, Caddy.

**Spec:** `docs/superpowers/specs/2026-11-24-ticketbar-design.md` (§4.1, §6.3,
§6.4, §6.8, §7 Stufe 1). Vorarbeiten/offene Punkte:
`docs/superpowers/plans/2026-11-24-ticketbar-plan-1a-nachlese.md`,
`docs/superpowers/plans/2026-11-24-ticketbar-plan-1b-nachlese.md`.
Vorbild Embed: `/Users/rrolf/dev/orientierbar/docs/embedding.md`,
`/Users/rrolf/dev/orientierbar/frontend/{vite.config.ts,public/embed-resizer.js,src/embed/height.ts,scripts/check-bundle.mjs}`,
`/Users/rrolf/dev/orientierbar/Caddyfile`.

## Global Constraints

- Alle Konventionen aus `CLAUDE.md` gelten (SPDX, i18n de/en, `errorText`, `useConfirm`, keine Browser-Dialoge, `intro` am `PageHeader` bzw. erklärender Einleitungssatz auf öffentlichen Seiten).
- **Ein GET ändert nie Zustand.** Bestätigen und Absagen nur per POST nach einem Klick; `?verify=1` öffnet die Seite mit hervorgehobenem Knopf, bestätigt aber nicht.
- **Entscheidung der Nutzerin:** Bei doppelter Mailadresse bleibt `409 already_registered`; das Formular zeigt klar „Sie sind für diese Veranstaltung bereits angemeldet. Den Link zu Ihrer Anmeldung finden Sie in der Bestätigungsmail.“
- Der Link zu „Meine Anmeldung“ (Token) erscheint nur in Mails, nie in einer API-Antwort der Anmeldung.
- Das öffentliche Bundle (`src/public/`) importiert nie aus `src/pages`, `src/components`, `src/api/manage.ts` oder `src/session.ts` (Test `src/public/imports.test.ts`); gzip-Budget **120 KiB** für den Einstieg `public` (Skript `npm run check:bundle`).
- Nur `/embed` darf in fremden Seiten erscheinen: `Content-Security-Policy: frame-ancestors {TICKETBAR_FRAME_ANCESTORS}`; alle anderen Pfade `frame-ancestors 'none'`.
- Barrierefreiheit: Formulare mit `<label>`, Fehlermeldungen per `aria-describedby`, Statusänderungen in `aria-live`, Fokus nach dem Absenden auf die Ergebnismeldung; Tastaturbedienung vollständig.
- Keine Tracker, keine externen Schriften/Skripte auf öffentlichen Seiten; nur Session-freie Requests (`credentials: "omit"`).
- Befehle wie in `CLAUDE.md`; zusätzlich `docker compose exec -T frontend npm run check:bundle` (nach `npm run build`).
- Git: Branch `feature/plan-1c-oeffentlich` von `main`; Commit-Trailer `Co-Authored-By:` mit dem ausführenden Modell.

## Review Focus

1. **Mail-Link wird von einem Link-Scanner geöffnet** (`/r/<token>?verify=1`) – nichts ändert sich; erst der Klick auf „Anmeldung bestätigen“ bestätigt. → Test in Task 7 (Vitest: Laden ruft nur GET) und Backend-Test in Task 1 (GET bleibt folgenlos, bereits vorhanden – erweitern um `?verify=1`).
2. **Embed in einer nicht freigegebenen Seite** – Browser blockiert (CSP); `/e/…` und `/r/…` lassen sich nirgends einbetten. → Prüfung in Task 4 (`scripts/check-caddy-headers.sh` gegen `caddy adapt`-Ausgabe bzw. Header-Test).
3. **Löschfrist erreicht, während eine Mail noch aussteht** – Anmeldung, Verlauf, Mails werden gelöscht, der Snapshot stimmt mit den Zahlen vor dem Löschen überein, ein zweiter Lauf ändert nichts. → Tests in Task 3.
4. **Anmeldung mit Code-Link einer anderen Veranstaltung oder abgelaufenem Code** – Meldung „Code unbekannt“ bzw. „abgelaufen“, keine Rückschlüsse auf andere Veranstaltungen. → Tests in Task 1 und Task 6.
5. **Formular wird doppelt abgeschickt** (Doppelklick, Zurück-Taste) – höchstens eine Anmeldung, die zweite Antwort zeigt die „bereits angemeldet“-Meldung. → Test in Task 6 (Knopf gesperrt während des Requests) und Backend-Duplikatschutz (vorhanden).

---

## Dateistruktur (neu bzw. wesentlich geändert)

```
backend/
  registrations/api.py, serializers.py   # Nachträge, Liste je Veranstalter, Fehlerform
  registrations/retention.py             # Löschfristen + Snapshot
  events/models.py                       # EventStats; Event.personal_data_deleted_at
  organizers/models.py                   # Organizer.retention_days
  common/management/commands/tick.py     # Schritt "retention"
  manage/serializers/organizers.py       # retention_days pflegbar
frontend/
  public.html                            # zweiter Einstieg
  vite.config.ts                         # Rewrite /e /r /embed /datenschutz /barrierefreiheit
  public/embed-resizer.js                # ES5, unverändert ausgeliefert
  scripts/check-bundle.mjs
  src/public/                            # main.tsx, router, api.ts, i18n, layout, pages, lib (mit Tests)
  src/legal/content/{datenschutz,barrierefreiheit}.{de,en}.md
  src/pages/events/EmbedCode.tsx         # Einbettungscode im Editor
Caddyfile, docker-compose.prod.yml, .env.prod.example
docs/embedding.md, docs/deployment.md
```

---

### Task 1: Öffentliche API – Nachträge aus 1a

**Files:**
- Modify: `backend/registrations/api.py`, `registrations/serializers.py`, `registrations/services.py`, `registrations/queries.py`, `common/throttling.py`, `config/settings.py`
- Test: `backend/registrations/tests/test_api.py`, `registrations/tests/test_transitions.py`

**Interfaces / Verhalten:**
- **Code-Prüfung:** `register` und `CodeView` lösen einen Code erst über die Veranstaltung auf; gehört er zu einer anderen oder nicht öffentlichen Veranstaltung → immer `code_unknown` (auch wenn abgelaufen/verbraucht). `CodeView` antwortet zusätzlich mit `event_slug`, `event_title` (übersetzt), `quota_name`.
- **Später Bestätigungsklick:** `verify` nach Ablauf von `verification_hours` (vor dem Verfallslauf) → Anmeldung wird sofort wie beim Verfall behandelt (`CANCELLED` + Verlauf `expired`, Nachrücken) und `RegistrationError("expired")`.
- **Wartelistenplatz** (`queries.waitlist_position(s)`): zählt alle berechtigten Wartenden, die laut Nachrück-Reihenfolge (`engine.allocation.promotions`: eigenes Kontingent zuerst, dann andere öffentliche) vor der Person liegen; für unbestätigte Wartende `None`. Signatur bleibt; Tests für zwei öffentliche Kontingente.
- **„Meine Anmeldung“ bei unbestätigter Mail:** `waitlist_position = null`; `calendar.ics` → 404.
- **Fehlerform öffentlich:** 429 → `{"code": "throttled", "retry_after": <sek>}`, ungültiges JSON → `{"code": "invalid_json"}`, 404 → `{"code": "not_found"}` (eigener Exception-Handler für die öffentlichen Views).
- **Drosselung:** Default `TICKETBAR_THROTTLE_WRITE = "60/hour"` (Campus-NAT), README-Tabelle anpassen.
- **Honeypot-Scheinantwort:** `{"status": "pending", "email_verification_required": event.require_email_verification}` statt immer `confirmed`.

- [ ] **Step 1: Failing tests:** `test_foreign_expired_code_reports_unknown` (register und CodeView); `test_code_view_returns_event_title`; `test_late_verify_expires_and_promotes`; `test_waitlist_position_across_public_quotas`; `test_unverified_has_no_position_and_no_ics`; `test_throttled_error_shape` (`code == "throttled"`, `retry_after` int); `test_invalid_json_shape`; `test_honeypot_reports_pending`; `test_get_with_verify_param_changes_nothing`.
- [ ] **Step 2:** → FAIL. **Step 3:** Implementieren. **Step 4:** Suite, ruff → grün.
- [ ] **Step 5:** Commit `fix(api): öffentliche API nachgeschärft`.

---

### Task 2: Öffentliche Veranstaltungsliste und Detail-Ergänzungen

**Files:**
- Modify: `registrations/api.py`, `registrations/serializers.py`, `registrations/urls.py`
- Test: `registrations/tests/test_api.py`

**Interfaces:**
- `GET /api/public/organizers/<slug>/events/?lang=` → `{organizer: {slug, name}, events: [{slug, title, summary, starts_at, ends_at, location_line, registration_open, state}]}` – nur `published`/`paused`, nicht gesperrt, `ends_at > now`, sortiert nach Beginn, max. 50. `state` ∈ `open|waitlist|full|closed|not_yet` aus den öffentlichen Kontingenten (`open` wenn irgendein offenes öffentliches Kontingent Platz hat, sonst `waitlist` wenn eines Nachrückerliste hat, sonst `full`; `closed` wenn `registration_open` false wegen Status/Zeitraum; `not_yet` wenn alle öffentlichen Kontingente erst später öffnen). Unbekannter Veranstalter → 404 `not_found`.
- `GET /api/public/events/<slug>/` ergänzt: `organizer {slug, name}`, `description` (HTML, bereits nh3-bereinigt), `contact_email`, `require_email_verification`, `state` wie oben, `questions[].options`, `max_companions`.
- Beide Endpunkte: `?lang=de|en` setzt die Sprache der übersetzten Felder (Fallback auf die andere Sprache bei leerem Feld – modeltranslation-Fallback ist bereits konfiguriert; Test).
- Lese-Drosselung wie bisher.

- [ ] **Step 1: Failing tests:** `test_organizer_list_filters_and_orders`; `test_organizer_list_state_values`; `test_unknown_organizer_404`; `test_event_detail_has_description_and_organizer`; `test_lang_fallback_when_english_empty`.
- [ ] **Step 2–4.** **Step 5:** Commit `feat(api): öffentliche Veranstaltungsliste`.

---

### Task 3: Löschfristen mit Statistik-Snapshot

**Files:**
- Create: `backend/registrations/retention.py`, `registrations/tests/test_retention.py`
- Modify: `organizers/models.py` (`retention_days: PositiveIntegerField default 180, validators 30..3650`), `events/models.py` (`EventStats`, `Event.personal_data_deleted_at`), `common/management/commands/tick.py`, `manage/serializers/organizers.py`, `frontend/src/pages/admin/Organizers.tsx` (Feld „Löschfrist (Tage)“), Migrationen, README (Abschnitt Datenschutz)

**Interfaces:**
- `events.models.EventStats(event OneToOne CASCADE, created_at, registrations_total, seats_total, confirmed, pending, waitlisted, cancelled, rejected, expired, companions_total, verified_total)` – Zahlen zum Zeitpunkt des Snapshots (Status zum Löschzeitpunkt; `expired` = Anmeldungen mit Verlauf `expired`).
- `registrations.retention.due_events(now) -> QuerySet[Event]`: `ends_at + organizer.retention_days <= now` und `personal_data_deleted_at IS NULL`.
- `registrations.retention.purge_event(event, *, now) -> EventStats` – unter der Sperre der Veranstaltung: Snapshot schreiben (`update_or_create`), dann löschen: alle `Registration` (kaskadiert `TimelineEntry`, `SentMail`), `TeamInvitation` (alle), `InviteCode.email` leeren; `personal_data_deleted_at = now`. Idempotent.
- `registrations.retention.run(now=None) -> int` – je fällige Veranstaltung `purge_event` in eigener Transaktion; Anzahl.
- `tick` bekommt den Schritt `retention` (nach `catch_up`, vor `retry_pending`), gleiche Fehlerbehandlung.
- Verwaltung: Veranstalter-Admins pflegen `retention_days` (PATCH Veranstalter); die Teilnehmerliste einer gelöschten Veranstaltung zeigt einen Hinweis „Personendaten wurden am … gelöscht“ (API-Feld `personal_data_deleted_at` im Event-Serializer, Frontend-Hinweis in `EventParticipants.tsx`).

- [ ] **Step 1: Failing tests:** `test_due_events_respects_organizer_days`; `test_purge_writes_snapshot_then_deletes`; `test_purge_is_idempotent`; `test_purge_removes_sent_mails_and_invitations_and_code_emails`; `test_tick_runs_retention_step`; `test_retention_days_validation` (29 → 400, 3651 → 400); `test_event_serializer_exposes_deleted_at`.
- [ ] **Step 2–4.** **Step 5:** Commit `feat: Löschfristen mit Statistik-Snapshot`.

---

### Task 4: Auslieferung – Caddy, Compose, Header

**Files:**
- Modify: `Caddyfile` (nach dem Muster von orientierBAR: Konfiguration über `PUBLIC_BASE_URL`, `ACME_EMAIL`, `TICKETBAR_FRAME_ANCESTORS`; datensparsames Fehler-Log), `docker-compose.prod.yml` (Variablen an Caddy), `.env.prod.example`, `Dockerfile` (Build kopiert `public.html` + Assets mit), `docs/deployment.md` (neu, kurz)
- Create: `scripts/check-caddy-headers.sh` (startet `caddy:2` mit dem Caddyfile im HTTP-Testmodus, prüft per `curl -I` die Header der Pfade)

**Verhalten:**
- Routing: `/api/*`, `/admin/*`, `/oidc/*` → App; `/embed`, `/e/*`, `/r/*`, `/datenschutz`, `/barrierefreiheit` → `public.html` (`try_files {path} /public.html`); `/embed-resizer.js` statisch mit `Cache-Control: public, max-age=3600` und `Access-Control-Allow-Origin: *`; alles andere → `index.html`.
- Header: `/embed` → `Content-Security-Policy "frame-ancestors {$TICKETBAR_FRAME_ANCESTORS}"`; alle anderen Pfade → `Content-Security-Policy "frame-ancestors 'none'"` und `X-Frame-Options DENY`; überall `Referrer-Policy strict-origin-when-cross-origin`, `X-Content-Type-Options nosniff`, HSTS wie orientierBAR.
- Leeres `TICKETBAR_FRAME_ANCESTORS` → `'none'` (Embed aus).

- [ ] **Step 1:** `scripts/check-caddy-headers.sh` schreiben (erwartete Header je Pfad als Tabelle im Skript) → FAIL gegen das alte Caddyfile.
- [ ] **Step 2:** Caddyfile/Compose/Dockerfile/Doku umsetzen.
- [ ] **Step 3:** Skript → grün (Ausgabe im Report).
- [ ] **Step 4:** Commit `feat(deploy): öffentliche Seiten und Embed ausliefern`.

---

### Task 5: Öffentliches Bundle – Grundlage

**Files:**
- Create: `frontend/public.html`, `src/public/{main.tsx,router.tsx,api.ts,i18n.ts,layout.tsx,embed.ts}`, `src/public/lib/*.ts` + Tests, `src/public/imports.test.ts`, `scripts/check-bundle.mjs`, Übersetzungen `src/public/locales/{de,en}.json`
- Modify: `frontend/vite.config.ts` (zweiter Einstieg, Dev-/Preview-Rewrite wie orientierBAR für `/e/…`, `/r/…`, `/embed`, `/datenschutz`, `/barrierefreiheit`), `package.json` (`check:bundle`)

**Interfaces:**
- `src/public/api.ts`: `class PublicError { status; code; retryAfter? }`; `getEvent(slug, lang)`, `listOrganizerEvents(slug, lang)`, `checkCode(code)`, `register(slug, body)`, `getRegistration(token, lang)`, `verify(token)`, `cancel(token)`, `calendarUrl(token)`; `fetch` mit `credentials: "omit"`, Basis-URL wie `src/api/client.ts` (Dev: Backend-Port).
- `src/public/lib/errors.ts`: `publicErrorText(code, t)` für alle öffentlichen Codes (inkl. `already_registered` mit dem Text aus den Global Constraints, `throttled` mit Minuten aus `retry_after`).
- `src/public/lib/language.ts`: Sprache aus `?lang=`, sonst Browser, sonst `de`; Umschalter im Layout setzt `?lang`.
- `layout.tsx`: zwei Varianten – `page` (Kopf mit ticketBAR-Wortmarke und Veranstalter, Fußzeile mit Datenschutz/Barrierefreiheit) und `embed` (ohne Kopf, schmale Fußzeile, Links mit `target="_blank" rel="noopener"`).
- `embed.ts`: `startHeightReporting()` – `ResizeObserver` auf `document.body`, sendet `{type: "ticketbar:height", height}` an `window.parent` (Ziel `*`, nur Höhe), entprellt; `scrollParentTo(elementTop)` analog orientierBAR `height.ts`.
- `check-bundle.mjs`: liest `dist/.vite/manifest.json`, summiert gzip der JS/CSS-Dateien des Einstiegs `public.html` (inkl. Imports), Budget 120 KiB, Exit 1 bei Überschreitung.
- `imports.test.ts`: durchsucht `src/public/**` nach verbotenen Importpfaden (siehe Global Constraints).

- [ ] **Step 1: Failing tests:** `errors.test.ts`, `language.test.ts`, `api.test.ts` (Fehlerform, `credentials: "omit"`), `embed.test.ts` (Nachricht nur mit `type` und `height`), `imports.test.ts`.
- [ ] **Step 2:** → FAIL. **Step 3:** Implementieren (Routen zeigen vorerst Platzhalter). **Step 4:** `vitest`, `tsc -b`, `build`, `check:bundle`, `check:dialogs` → grün.
- [ ] **Step 5:** Commit `feat(public): Einstieg, API-Client und Layout`.

---

### Task 6: Veranstaltungsseite und Anmeldeformular

**Files:**
- Create: `src/public/pages/EventPage.tsx`, `src/public/components/{RegistrationForm,QuestionField,ResultPanel}.tsx`, `src/public/lib/form.ts` + Test

**Verhalten:**
- `/e/:slug` (und `/embed?event=:slug`): Titel, Datum (`formatDateRange` – als reine Funktion nach `src/public/lib/format.ts` kopiert, nicht importiert), Ort mit Anfahrt/Barrierefreiheit/Kartenlink, Beschreibung (`RichText` aus `@basicbar/ui`), Veranstalter, Status des Angebots (`open` → Formular; `waitlist` → Formular mit Hinweis „Sie kommen auf die Nachrückerliste“; `full`/`closed`/`not_yet` → Hinweis ohne Formular, bei `not_yet` mit Öffnungsdatum, wenn bekannt).
- `?code=XXX`: `checkCode` beim Laden; gültig → Hinweis „Einladung für <Kontingent>“ und Code im Formular vorausgefüllt (auch wenn öffentlich voll); ungültig → Fehlermeldung, Formular ohne Code.
- Formular: Name, E-Mail, Begleitpersonen (nur wenn `max_companions > 0`, Zahl + Namen), Fragen je Typ (`choice` Radiogruppe, `multi` Checkboxen, `bool` Ja/Nein, `text` Textfeld), Pflichtfelder markiert, Honeypot `website` (visuell versteckt, `tabIndex=-1`, `autocomplete="off"`), Sprache = UI-Sprache. Client-Validierung in `lib/form.ts` (`validate(values, event) -> Record<string,string>`), Serverfehler `invalid` mit `fields` je Feld.
- Absenden: Knopf während des Requests gesperrt; Ergebnis ersetzt das Formular: je Status (`confirmed`/`pending`/`waitlisted`) und `email_verification_required` ein klarer Text („Bitte bestätigen Sie Ihre Mailadresse – wir haben Ihnen eine Mail geschickt.“ usw.); Fokus auf die Ergebnismeldung; im Embed `scrollParentTo`.
- `409 already_registered` → Text aus den Global Constraints.

- [ ] **Step 1: Failing tests:** `form.test.ts` (Pflichtfragen, Mehrfachauswahl, Begleitungen > max, ungültige Mail, Ergebnis-Text je Status/Bestätigungspflicht).
- [ ] **Step 2–3.** **Step 4:** `vitest`, `tsc -b`, `build`, `check:bundle` → grün.
- [ ] **Step 5:** Commit `feat(public): Veranstaltungsseite und Anmeldung`.

---

### Task 7: „Meine Anmeldung“

**Files:**
- Create: `src/public/pages/MyRegistration.tsx`, `src/public/lib/registration.ts` + Test

**Verhalten:**
- `/r/:token`: lädt per GET (nie mehr). Zeigt Status groß (Statusnamen §6.3, Wartelistenplatz wenn vorhanden), Veranstaltung mit Zeit, Ort (Anfahrt, Barrierefreiheit, Karte), Online-Link nur bei `confirmed`, Begleitungen, eigene Antworten, Kontaktadresse.
- Unbestätigte Mail: hervorgehobener Knopf „Anmeldung bestätigen“ (POST `verify`); bei `?verify=1` steht dieser Block oben und hat den Fokus – es wird **nicht** automatisch bestätigt. Fehler `expired` → Text „Die Frist zur Bestätigung ist abgelaufen …“ mit Hinweis, sich neu anzumelden (Link auf `/e/<slug>`).
- „Zum Kalender hinzufügen“ (Link auf `calendar.ics`) nur bei `confirmed`.
- „Anmeldung absagen“ nur bei `can_cancel`; Rückfrage in einem eigenen kleinen Bestätigungsdialog (kein Browser-Dialog; Fokus auf „Nicht absagen“), danach neuer Status und Hinweis, dass ein Platz frei wird.
- Unbekannter Token → „Diese Anmeldung gibt es nicht (mehr)“ – mit dem Hinweis, dass Daten nach der Löschfrist entfernt werden.
- Seite nie im iframe (CSP), `noindex` per `<meta name="robots">`.

- [ ] **Step 1: Failing tests:** `registration.test.ts` (`actionsFor(reg)` → welche Knöpfe; Statusüberschrift inkl. Warteliste/„Mail unbestätigt“) und ein Test, dass `loadRegistration` nur GET aufruft (gemocktes `fetch`, auch mit `?verify=1`).
- [ ] **Step 2–3.** **Step 4:** `vitest`, `tsc -b`, `build`, `check:bundle` → grün.
- [ ] **Step 5:** Commit `feat(public): Meine Anmeldung`.

---

### Task 8: Embed, Einbettungscode und Anleitung

**Files:**
- Create: `frontend/public/embed-resizer.js` (ES5; nach `/Users/rrolf/dev/orientierbar/frontend/public/embed-resizer.js`, Nachrichtentyp `ticketbar:height`, akzeptiert nur Nachrichten vom Ursprung des eigenen Skripts und nur vom passenden iframe), `src/public/pages/EmbedPage.tsx`, `src/public/pages/OrganizerList.tsx`, `src/pages/events/EmbedCode.tsx`, `docs/embedding.md`
- Modify: `src/pages/events/EventEditor.tsx` (Karte „Einbinden“ im Reiter Übersicht), Verwaltungs-Übersetzungen

**Verhalten:**
- `/embed?event=<slug>` → Veranstaltung + Formular im Embed-Layout; `/embed?organizer=<slug>` → Liste kommender Veranstaltungen (Karten mit Datum, Titel, Status; Klick öffnet die Veranstaltung **im iframe** über `?event=`); ohne Parameter → Hinweis für Redaktionen.
- Höhe: `startHeightReporting()` beim Start; nach Absenden `scrollParentTo`.
- `EmbedCode` zeigt zwei kopierbare Schnipsel (diese Veranstaltung / alle Veranstaltungen des Veranstalters) im Format von orientierBAR (`<iframe src="https://<host>/embed?event=…&lang=de" title="Anmeldung: <Titel>" style="width:100%;border:0;min-height:640px" loading="lazy"></iframe><script src="https://<host>/embed-resizer.js" async></script>`), Host aus `window.location.origin`, Hinweis auf die Freigabe der TYPO3-Domain durch den Betrieb, Link „Vorschau öffnen“ (`/e/<slug>`). Kopieren mit Bestätigungs-Toast.
- `docs/embedding.md` für die TYPO3-Redaktion nach dem Muster von orientierBAR (Einbettungscode, `lang`, `title`, Freigabe über `TICKETBAR_FRAME_ANCESTORS`, CSP der TYPO3-Seite, `sandbox`-Hinweise: `allow-scripts allow-same-origin allow-forms allow-popups allow-popups-to-escape-sandbox`).

- [ ] **Step 1: Failing tests:** `embed-resizer.test.ts` (lädt das Skript in jsdom, prüft: Nachricht eines fremden Ursprungs oder eines anderen iframes wird ignoriert; passende Nachricht setzt `style.height`); `embedCode.test.ts` (Schnipsel-Erzeugung, HTML-Escaping des Titels).
- [ ] **Step 2–3.** **Step 4:** `vitest`, `tsc -b`, `build`, `check:bundle`, `check:dialogs` → grün.
- [ ] **Step 5:** Commit `feat(public): Embed und Einbettungscode`.

---

### Task 9: Datenschutz- und Barrierefreiheitserklärung

**Files:**
- Create: `src/legal/content/{datenschutz,barrierefreiheit}.{de,en}.md`, `src/public/pages/LegalPage.tsx`
- Modify: `src/public/router.tsx`, Layout-Fußzeilen, Verwaltungs-SPA-Fußzeile (Links)

**Verhalten:**
- Inhalte als Markdown-**Entwürfe** mit klar markierten Platzhaltern (`[[VERANTWORTLICHE STELLE]]`, `[[DSB-KONTAKT]]`, `[[LÖSCHFRIST]]` …) und erster Zeile `Entwurf – vor Veröffentlichung durch Datenschutz/Barrierefreiheit prüfen lassen.`; beschreibt sachlich: welche Daten (Name, Mail, Antworten, Begleitungen, Verlauf, versendete Mails), Zweck, Rechtsgrundlage-Platzhalter, Empfänger (Team der Veranstaltung), Löschfrist je Veranstalter (Standard 180 Tage nach Veranstaltungsende), Einwilligungen (Stufe 3), keine Tracker, Server-Logs ohne IP (Caddy-Filter).
- Darstellung: einfacher Markdown-Renderer ohne Fremdbibliothek (Überschriften, Absätze, Listen, Links) in `src/public/lib/markdown.ts` mit Tests, oder Vorab-Konvertierung zur Build-Zeit – Hauptsache kein großes Paket im Budget.

- [ ] **Step 1: Failing tests:** `markdown.test.ts` (Überschriften, Listen, Links nur `http(s)`/`mailto`, HTML wird escaped).
- [ ] **Step 2–3.** **Step 4:** `vitest`, `tsc -b`, `build`, `check:bundle` → grün.
- [ ] **Step 5:** Commit `feat(public): Datenschutz- und Barrierefreiheitsseiten (Entwürfe)`.

---

### Task 10: Abschluss

**Files:**
- Modify: `README.md`, `CLAUDE.md`, `docs/superpowers/plans/2026-11-24-ticketbar-plan-1a-nachlese.md`, `…-1b-nachlese.md`, `backend/events/management/commands/seed_demo.py` (Demo-Veranstalter `retention_days` gesetzt, Ausgabe der Demo-Links `/e/design-thinking-basics` und `/embed?organizer=hoi`)

**Verhalten:**
- README: Abschnitt „Öffentliche Seiten und Einbettung“ (Pfade, Verweis auf `docs/embedding.md`, `TICKETBAR_FRAME_ANCESTORS`), Datenschutz/Löschfristen.
- CLAUDE.md: öffentliches Bundle, Import-Grenze, Budget, Befehle `check:bundle`, `scripts/check-caddy-headers.sh`.
- Nachlesen: erledigte Punkte abhaken.

- [ ] **Step 1:** Doku und Seed.
- [ ] **Step 2:** Gesamtlauf: Backend-Suite, ruff, `makemigrations --check`; Frontend `tsc -b`, `vitest`, `build`, `check:bundle`, `check:dialogs`; `scripts/check-caddy-headers.sh`.
- [ ] **Step 3:** Commit `docs: Abschluss Stufe 1`.

---

## Abdeckung

| Spec | Task |
|---|---|
| §4.1 iframe-Embed, Freigabe, Anleitung | 4, 5, 8 |
| §6.3 Status für Teilnehmende | 6, 7 |
| §6.4 Anmeldung, „Meine Anmeldung“, Kalender | 1, 2, 6, 7 |
| §6.5 GET-Regel bei Bestätigen/Absagen | 1, 7 |
| §6.8 Löschfristen, Statistik bleibt, Erklärungen | 3, 9 |
| §7 Stufe 1 vollständig | 1–10 |
| Nachlese 1a: Code-Prüfung, später Bestätigungsklick, Wartelistenplatz, unbestätigt ohne ICS, Drosselung, Fehlerform, Honeypot | 1 |
