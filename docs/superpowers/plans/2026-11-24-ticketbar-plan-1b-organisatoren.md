# ticketBAR Plan 1b – Organisatoren-Backend Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** HOI-Mitarbeitende betreiben Veranstaltungen ohne Entwickler: anlegen,
Kontingente/Fragen/Codes pflegen, veröffentlichen, pausieren, Team verwalten,
Teilnehmende annehmen/ablehnen/absagen, Notizen führen, exportieren – und
Admins pflegen Veranstalter, Orte und Gruppenrechte.

**Architecture:** Neue Django-App `manage` mit der Verwaltungs-API unter
`/api/manage/` (DRF, Session-Auth + CSRF, Rechte aus `accounts/roles.py`). Sie
ruft ausschließlich die bestehenden Services (`registrations.services`,
`events.codes`, `mailing.send`) – keine Statuslogik in Views. Die SPA aus dem
Template wächst um Router, Seiten und eine kleine UI-Bibliothek nach dem
Muster von kalkulierBAR (`components/ui.tsx`, `ConfirmProvider`, `RowActions`).

**Tech Stack:** Django/DRF, `openpyxl` (XLSX), React 18 + react-router 6 +
Tailwind mit `@basicbar/ui` (inkl. `@basicbar/ui/rich-text-editor`), Vitest für
reine TS-Helfer.

**Spec:** `docs/superpowers/specs/2026-11-24-ticketbar-design.md` (§5, §6.1,
§6.2, §6.5 Notizen, §6.10, §6.11). Offene Punkte aus 1a:
`docs/superpowers/plans/2026-11-24-ticketbar-plan-1a-nachlese.md`.

## Global Constraints

- Paketcode von basicbar wird nie lokal gepatcht; Komponenten, die auch kalkulierBAR hat, werden **kopiert** (Rule of Two: Extraktion nach `@basicbar/ui` ist ein späterer basicbar-PR, nicht Teil dieses Plans).
- Apache-2.0, SPDX-Header in jeder Quelldatei (Python `#`, TS/TSX `//`).
- Backend-Texte: englische msgids mit `gettext`, Deutsch in `backend/locale/de/LC_MESSAGES/django.po` (+ `.mo`). UI-Texte: Englisch als i18n-Key, Deutsch in `frontend/src/locales/de/translation.json`.
- Kein Django-Admin für Fachdaten; jede Pflegemaske im Frontend.
- **Ein GET ändert nie Zustand.** Alle Verwaltungs-Schreibwege per POST/PATCH/DELETE mit CSRF.
- Statuswechsel nur über `registrations.services` (Sperre der Veranstaltung, Verlauf, Mail). Views schreiben nie `status` direkt.
- Teilnehmerdaten sieht nur, wer die Veranstaltung verwalten darf (`can_manage_event`); Veranstalter-Admins nur für ihren Veranstalter.
- Nie Browser-Dialoge (`window.confirm/alert/prompt`): Rückfragen per `useConfirm()`, Fokus auf „Abbrechen“ (Selbsttest `scripts/check-no-browser-dialogs.mjs`).
- Jede Seite erklärt sich mit `intro` am `PageHeader` (kurz, Sie-Form).
- Fehlerantworten der Verwaltungs-API: `{"code": "<code>", "fields"?: {...}}`; 403 bei fehlendem Recht, 404 wenn das Objekt für den User nicht sichtbar ist.
- Befehle: Backend `docker compose exec -T backend python manage.py test`; Lint `docker compose exec -T backend sh -c "pip install -q ruff==0.14.14 && ruff check ."`; Frontend `docker compose exec -T frontend npx tsc -b`, `docker compose exec -T frontend npx vitest run`, `docker compose exec -T frontend node scripts/check-no-browser-dialogs.mjs`.
- Git: Branch `feature/plan-1b-organisatoren` von `main`; Commit-Trailer `Co-Authored-By:` mit dem ausführenden Modell.

## Review Focus

1. **Ein Organisator einer anderen Einrichtung errät eine Veranstaltungs-ID** – er bekommt 404 auf Veranstaltung, Teilnehmende, Export, Codes, Team. → Test in Task 3 und Task 6 (`test_foreign_organizer_gets_404_everywhere`).
2. **Kontingent verkleinern unter die belegten Plätze oder löschen, obwohl Anmeldungen daran hängen** – 409 `seats_below_held` bzw. `quota_in_use`, nichts wird überbucht. → Tests in Task 3.
3. **Zeit oder Ort einer veröffentlichten Veranstaltung ändert sich** – alle Bestätigten bekommen genau eine Änderungsmail mit aktualisiertem Kalendereintrag (gleiche UID, höhere SEQUENCE); Titeländerung löst nichts aus. → Test in Task 7.
4. **Sammelaktion „annehmen“ über gemischte Auswahl** (vorläufig, wartend, unbestätigt) – nur passende werden angenommen, die Antwort nennt je ID das Ergebnis, nichts bricht ab. → Test in Task 6.
5. **Export mit Sonderzeichen und Formelanfang** (`=SUMME(...)`, Umlaute) – CSV öffnet in deutschem Excel korrekt (UTF-8 mit BOM, `;`), Zellen mit `= + - @` werden neutralisiert. → Test in Task 6.

---

## Dateistruktur (neu bzw. wesentlich geändert)

```
backend/
  accounts/roles.py              # + can_manage_event, managed_events, visible_organizers
  accounts/views.py              # whoami + Rechte-Flags
  manage/                        # neue App: Verwaltungs-API
    permissions.py               # DRF-Permissions auf Basis von roles
    errors.py                    # RegistrationError/CodeError/ValidationError → {"code"}
    serializers/{organizers,venues,events,registrations}.py
    views/{organizers,venues,events,team,codes,registrations,export,users}.py
    exports.py                   # CSV/XLSX
    urls.py
    tests/
  events/models.py               # TeamInvitation; Validierungs-Nachträge
  registrations/services.py      # + promote_manually, add_note, event_changed
  mailing/templates/mailing/     # + team_invitation, invite_code, event_changed
frontend/src/
  main.tsx                       # Router
  api/                           # client.ts (Fehler mit code), manage.ts (Endpunkte), types.ts
  components/ui.tsx, ConfirmProvider.tsx, Dialog.tsx, RowActions.tsx, KebabMenu.tsx,
             StatusBadge.tsx, Nav.tsx, RequireRole.tsx, UserPicker.tsx
  lib/status.ts, lib/format.ts   # reine Helfer (Vitest)
  pages/events/{EventList,EventEditor,EventParticipants,ParticipantDetail,EventTeam,EventCodes}.tsx
  pages/setup/{Venues,Groups,OrganizerAdmins}.tsx, pages/admin/Organizers.tsx, pages/AcceptInvitation.tsx
  scripts/check-no-browser-dialogs.mjs
```

---

### Task 1: Rechte, whoami und Nachträge aus 1a

**Files:**
- Modify: `backend/accounts/roles.py`, `backend/accounts/views.py`, `backend/organizers/models.py`, `backend/events/models.py`, `backend/events/validation.py`, `backend/events/codes.py`, `backend/registrations/services.py`
- Test: `backend/accounts/test_roles.py`, `backend/events/tests/test_models.py`, `backend/events/tests/test_codes.py`, `backend/registrations/tests/test_transitions.py`, `backend/accounts/tests.py`

**Interfaces:**
- Produces (`accounts.roles`):
  - `can_manage_event(user, event) -> bool` – Systemadmin, Veranstalter-Admin von `event.organizer` oder `TeamMember`.
  - `managed_events(user) -> QuerySet[Event]` – alle Veranstaltungen, für die `can_manage_event` gilt (eine Query, `distinct()`).
  - `admin_organizers(user) -> QuerySet[Organizer]` – Systemadmin: alle; sonst über `OrganizerAdmin`.
- whoami ergänzt: `can_create_events: bool` (`creatable_organizers(user).exists()`), `is_system_admin: bool`, `admin_organizers: [{"slug", "name"}]`, `creatable_organizers: [{"slug", "name"}]`.
- Nachträge (Nachlese 1a):
  - `GroupGrant.save()` normalisiert `group` (`strip().strip("/")`); `Organizer.Meta.ordering = ["name"]`; `groups_of` ignoriert Claims, die weder `str` noch Liste/Tupel sind.
  - `Event.clean()`: `ends_at > starts_at` sonst Code `ends_before_start`; `ics_sequence`-Erhöhung per `F("ics_sequence") + 1` mit `refresh_from_db(fields=["ics_sequence"])`.
  - `Quota.Meta.constraints`: `CheckConstraint(check=Q(auto_limit__isnull=True) | Q(auto_limit__lte=F("seats")), name="events_quota_auto_limit_lte_seats")`.
  - `codes._create_one`: höchstens 10 Versuche, danach `RuntimeError`; andere `IntegrityError` sofort weiterreichen (Prüfung auf den Constraint-Namen der `code`-Spalte). `generate()`: `kind` muss gültig sein, `1 ≤ count ≤ 500`, sonst `ValueError`.
  - `cancel_event`: nur aus `draft|published|paused`, sonst `RegistrationError("not_cancellable")`.
  - **Entscheidung:** Absage (durch Person oder Team) einer Anmeldung mit *persönlichem* Code gibt den Code zurück (`uses = F("uses") - 1`, nicht unter 0); Sammelcodes nicht. Verlaufsdaten `{"code_returned": true}`.

- [ ] **Step 1: Failing tests:** `test_can_manage_event_matrix` (Team ja, Veranstalter-Admin ja, Admin anderer Veranstalter nein, Teilnehmer-OIDC nein, Systemadmin ja); `test_managed_events_distinct`; `test_whoami_flags` (Organisator mit Grant: `can_create_events` true, `creatable_organizers` enthält HOI); `test_group_grant_normalized`; `test_ends_before_start`; `test_auto_limit_check_constraint` (`IntegrityError` bei `objects.create(auto_limit=11, seats=10)`); `test_generate_validates_count_and_kind`; `test_cancel_event_on_ended_not_allowed`; `test_cancel_returns_personal_code` (Code wieder einlösbar, Sammelcode nicht).
- [ ] **Step 2:** Tests → FAIL.
- [ ] **Step 3:** Implementieren, Migrationen.
- [ ] **Step 4:** Volle Suite + ruff + `makemigrations --check` → grün.
- [ ] **Step 5:** Commit `feat: Verwaltungsrechte, whoami-Flags und Nachträge aus Plan 1a`.

---

### Task 2: Verwaltungs-API – Veranstalter, Admins, Gruppen, Orte

**Files:**
- Create: `backend/manage/` (App, `permissions.py`, `errors.py`, `serializers/organizers.py`, `serializers/venues.py`, `views/organizers.py`, `views/venues.py`, `views/users.py`, `urls.py`, `tests/test_organizers.py`, `tests/test_venues.py`)
- Modify: `backend/config/settings.py` (`INSTALLED_APPS`), `backend/config/urls.py` (`path("api/manage/", include("manage.urls"))`)

**Interfaces:**
- `manage.errors.handle(exc) -> Response | None` – mappt `RegistrationError`/`CodeError` → 409 (Statuskonflikte) bzw. 400, Django-`ValidationError` → 400 `{"code": "invalid", "fields": {feld: [code, …]}}`; als DRF `EXCEPTION_HANDLER` nur für Views der App (Mixin `ManageAPIView` mit `handle_exception`).
- Endpunkte:

| Pfad | Methoden | Wer |
|---|---|---|
| `/api/manage/organizers/` | GET (sichtbare: Admin-Veranstalter ∪ anlegbare), POST | GET: angemeldet; POST: Systemadmin |
| `/api/manage/organizers/<slug>/` | GET, PATCH, DELETE (409 `organizer_in_use`, wenn Veranstaltungen existieren) | Veranstalter-Admin (DELETE: Systemadmin) |
| `/api/manage/organizers/<slug>/admins/` | GET, POST `{user_id}`, DELETE `…/<user_id>/` (letzten Admin entfernen nur Systemadmin) | Veranstalter-Admin |
| `/api/manage/organizers/<slug>/grants/` | GET, POST `{group}`, DELETE `…/<id>/` | Veranstalter-Admin |
| `/api/manage/venues/?organizer=<slug>` | GET, POST | GET: wer für den Veranstalter anlegen darf oder Admin ist; POST: Veranstalter-Admin |
| `/api/manage/venues/<id>/` | GET, PATCH, DELETE (409 `venue_in_use` → stattdessen `is_active=false` setzen) | Veranstalter-Admin |
| `/api/manage/users/?q=` | GET – User mit `subject` (OIDC), Suche in Name/Benutzername/E-Mail, min. 3 Zeichen, max. 20 Treffer, Felder `id, name, email` | wer irgendeine Veranstaltung verwalten oder anlegen darf |

  Übersetzbare Felder (`name`, `directions`, `accessibility`) werden als `name_de`/`name_en` usw. gelesen und geschrieben (modeltranslation-Spalten).

- [ ] **Step 1: Failing tests:** Rechte-Matrix je Endpunkt (anonym 403, Organisator ohne Admin 403 auf Schreibwege, fremder Veranstalter-Admin 404); `test_grant_wildcard_and_normalization`; `test_cannot_remove_last_admin`; `test_venue_in_use_cannot_be_deleted`; `test_user_search_requires_3_chars_and_only_oidc`; `test_validation_error_shape`.
- [ ] **Step 2:** → FAIL. **Step 3:** Implementieren. **Step 4:** → grün (Suite, ruff).
- [ ] **Step 5:** Commit `feat(manage): Veranstalter, Gruppen und Orte`.

---

### Task 3: Verwaltungs-API – Veranstaltungen, Kontingente, Fragen

**Files:**
- Create: `manage/serializers/events.py`, `manage/views/events.py`, `manage/tests/test_events.py`
- Modify: `manage/urls.py`, `registrations/services.py` (Kopieren), `events/models.py` falls nötig

**Interfaces:**

| Pfad | Methoden | Hinweise |
|---|---|---|
| `/api/manage/events/` | GET (`managed_events`, Filter `status`, `organizer`, `q`; je Eintrag Auslastung je Kontingent `{name, seats, held, confirmed, pending, waitlisted}`), POST | POST: `organizer` muss in `creatable_organizers`; Ersteller wird `TeamMember`; Status `draft`; Slug aus Titel (`slugify`, eindeutig mit `-2`, `-3`) |
| `/api/manage/events/<id>/` | GET, PATCH, DELETE | DELETE nur Veranstalter-/Systemadmin; bei Anmeldungen zusätzlich Body `{"confirm_title": <title_de>}` sonst 409 `confirmation_required` |
| `…/<id>/publish/`, `pause/`, `resume/`, `end/` | POST | Übergänge: draft→published, published→paused, paused→published, published/paused→ended; sonst 409 `invalid_transition`; `publish` verlangt ≥ 1 Kontingent und `starts_at` in der Zukunft (409 `not_publishable` mit `fields`) |
| `…/<id>/cancel/` | POST | `services.cancel_event` |
| `…/<id>/lock/`, `unlock/` | POST | nur Veranstalter-/Systemadmin; setzt `locked_by_admin` |
| `…/<id>/copy/` | POST | `services.copy_event(event, *, actor) -> Event`: Kopie als `draft` mit Grunddaten, Kontingenten (ohne `released_at`, Codes nicht), Fragen, Team; Titel unverändert, neuer Slug; Zeitfelder bleiben (Organisator passt sie an) |
| `…/<id>/quotas/`, `…/quotas/<qid>/` | GET, POST, PATCH, DELETE | PATCH `seats` < belegte Plätze → 409 `seats_below_held`; DELETE mit Anmeldungen → 409 `quota_in_use`; nach Vergrößerung `services.promote(event)` |
| `…/<id>/questions/`, `…/questions/<qid>/` | GET, POST, PATCH, DELETE | Neue Frage an veröffentlichter Veranstaltung ist erlaubt (wird in Stufe 2 zur Nachfrage); Löschen entfernt Antworten nicht aus `answers`, der Export ignoriert unbekannte Schlüssel |

  Die Rich-Text-Beschreibung läuft durch `Event.save()` (nh3). Datumsfelder ISO 8601 mit Zeitzone.

- [ ] **Step 1: Failing tests:** `test_create_requires_creatable_organizer`; `test_creator_becomes_team_member`; `test_list_shows_only_managed_with_utilisation`; `test_foreign_organizer_gets_404_everywhere` (Detail, Kontingente, Fragen, Aktionen); `test_publish_requires_quota_and_future_start`; `test_transitions_matrix`; `test_seats_below_held_409`; `test_quota_in_use_409`; `test_quota_growth_promotes_waiting`; `test_copy_event`; `test_delete_with_registrations_requires_title`; `test_lock_only_admin`.
- [ ] **Step 2–4** wie oben.
- [ ] **Step 5:** Commit `feat(manage): Veranstaltungen, Kontingente und Fragen`.

---

### Task 4: Team und Team-Einladungen

**Files:**
- Modify: `events/models.py` (`TeamInvitation`), `manage/views/team.py`, `manage/urls.py`, `mailing/templates/mailing/team_invitation.txt`
- Create: `manage/tests/test_team.py`

**Interfaces:**
- `events.models.TeamInvitation(event FK CASCADE, email, token unique (token_urlsafe(32)), invited_by FK user SET_NULL, created_at, expires_at (=created_at + 14 Tage), accepted_at null, accepted_by FK user null)`.
- Endpunkte (`can_manage_event`):
  - `GET …/events/<id>/team/` → `{members: [{user_id, name, email}], invitations: [{id, email, expires_at}]}` (offene, nicht abgelaufene).
  - `POST …/team/` `{user_id}` → Mitglied; `{email}` → Einladung + Mail (Schlüssel `team-invite:<id>`, Link `<PUBLIC_BASE_URL>/einladung/<token>`, Reply-To = Mailadresse des Einladenden).
  - `DELETE …/team/<user_id>/` (das letzte Mitglied nur durch Admins, sonst 409 `last_member`); `DELETE …/team/invitations/<id>/`.
  - `POST /api/manage/invitations/<token>/accept/` (angemeldet per OIDC) → Mitgliedschaft, 200 `{event_id}`; abgelaufen 410 `invitation_expired`; bereits angenommen → 200 idempotent für denselben User, 409 für andere.
  - `GET /api/manage/invitations/<token>/` → `{event_title, organizer, expired}` (nur lesen, auch ohne Login, damit die Seite erklären kann, worum es geht).

- [ ] **Step 1: Failing tests:** Einladen per User-ID und per Mail (Mail in `outbox`, Link enthält Token); `test_accept_requires_login`; `test_accept_expired_410`; `test_accept_idempotent_same_user`; `test_last_member_409`; `test_get_invitation_is_readonly`.
- [ ] **Step 2–4.** **Step 5:** Commit `feat(manage): Team und Einladungen`.

---

### Task 5: Einladungscodes verwalten

**Files:**
- Create: `manage/views/codes.py`, `manage/tests/test_codes.py`, `mailing/templates/mailing/invite_code.txt`
- Modify: `manage/urls.py`

**Interfaces:**
- `GET …/events/<id>/codes/?quota=<qid>` → `[{id, quota_id, code, kind, email, uses, max_uses, expires_at, link, sent_at}]`; `link = <PUBLIC_BASE_URL>/e/<slug>?code=<code>` (Seite folgt in 1c).
- `POST …/codes/` `{quota_id, kind, count?, max_uses?, emails?: [..], expires_at?}` – bei `kind=personal` mit `emails` je Adresse ein Code mit `email`; nur für Kontingente mit `access=code` (sonst 400 `quota_not_code`).
- `POST …/codes/send/` `{ids: [...]}` – Mail an `email` persönlicher Codes (Schlüssel `invite-code:<id>`; erneutes Senden mit `{resend: true}` → Schlüssel `invite-code:<id>:<n>`); Feld `InviteCode.sent_at` (neu, Migration).
- `DELETE …/codes/<cid>/` – unbenutzt: löschen; benutzt: `expires_at = now` (409 wäre unnötig hart).

- [ ] **Step 1: Failing tests:** `test_generate_personal_for_emails`; `test_only_code_quotas`; `test_send_mails_once_and_resend`; `test_delete_used_code_expires_instead`; `test_codes_404_for_foreign_event`.
- [ ] **Step 2–4.** **Step 5:** Commit `feat(manage): Einladungscodes verwalten und versenden`.

---

### Task 6: Teilnehmende, Notizen, Sammelaktionen, Export

**Files:**
- Create: `manage/serializers/registrations.py`, `manage/views/registrations.py`, `manage/exports.py`, `manage/tests/test_registrations.py`, `manage/tests/test_export.py`
- Modify: `registrations/services.py` (`add_note`, `promote_manually`), `backend/requirements.txt` (`openpyxl>=3.1,<4`)

**Interfaces:**
- `registrations.services.add_note(registration, *, text: str, actor) -> TimelineEntry` – `kind=note`, `data={"text": …}` (1–2000 Zeichen), keine Mail (bereits so gemappt).
- `registrations.services.promote_manually(registration, *, actor, now=None) -> Registration` – nur aus `WAITLISTED`; ignoriert `promote_until_hours_before`, nicht aber die Plätze: passt die Anmeldung nicht in ihr Kontingent → `RegistrationError("no_seat")`; Status nach `decide`-Regel; unbestätigte Mail → `RegistrationError("unverified")`.
- Endpunkte (`can_manage_event`):
  - `GET …/events/<id>/registrations/?status=&quota=&q=&page=` – Liste mit `id, name, email, status, email_unverified, quota{id,name}, companions, created_at, waitlist_position`; Suche in Name/E-Mail.
  - `GET …/registrations/<rid>/` – Detail inkl. `answers` mit Fragetext, `companion_names`, `timeline: [{kind, data, actor_name, created_at}]` (Notiztext nur hier).
  - `POST …/registrations/<rid>/accept|reject|cancel|offer/` – `decide_pending`, `cancel(by_participant=False)`, `promote_manually`.
  - `POST …/registrations/<rid>/notes/` `{text}`.
  - `POST …/registrations/bulk/` `{action: accept|reject|cancel, ids: [...]}` → 200 `{results: {id: "ok" | <code>}}`; jede ID einzeln über den Service, Fehler je ID.
  - `GET …/events/<id>/export.csv` und `export.xlsx` – Spalten: Name, E-Mail, Status (Statusnamen §6.3, Sprache der UI), Kontingent, Begleitungen, Namen der Begleitungen, je Frage eine Spalte (Fragetext; Mehrfachauswahl mit „, “), Angemeldet am, Mail bestätigt. Sortierung: Status-Reihenfolge confirmed, pending, waitlisted, dann Rest; innerhalb nach Anmeldezeit.
- `manage.exports.rows(event, language) -> tuple[list[str], list[list[str]]]`; `to_csv(header, rows) -> bytes` (UTF-8 mit BOM, Trennzeichen `;`, `csv.QUOTE_MINIMAL`); `to_xlsx(header, rows) -> bytes` (openpyxl, Kopfzeile fett, Spaltenbreite grob nach Inhalt); `safe_cell(value) -> str` stellt Werten mit Anfang `= + - @` ein `'` voran.
- Dateiname: `<slug>-teilnehmende-<YYYY-MM-DD>.csv|xlsx`.

- [ ] **Step 1: Failing tests:** `test_list_filters_and_search`; `test_detail_contains_timeline_and_notes`; `test_accept_reject_cancel_go_through_services` (Verlauf + Mail); `test_offer_ignores_cutoff_but_not_seats`; `test_bulk_mixed_results`; `test_note_no_mail`; `test_export_csv_bom_semicolon_umlauts`; `test_export_neutralizes_formulas`; `test_export_xlsx_opens` (openpyxl lädt, Kopfzeile stimmt); `test_export_404_for_foreign_event`.
- [ ] **Step 2–4.** **Step 5:** Commit `feat(manage): Teilnehmende, Notizen, Sammelaktionen und Export`.

---

### Task 7: Änderungsmail bei Zeit oder Ort

**Files:**
- Modify: `registrations/models.py` (Kind `event_changed`), `registrations/services.py`, `manage/views/events.py`, `mailing/notify.py`, `mailing/templates/mailing/event_changed.txt`
- Test: `mailing/tests/test_event_changed.py`

**Interfaces:**
- `registrations.services.notify_event_changed(event, *, actor, changes: list[str]) -> int` – für jede `CONFIRMED`- und `PENDING`-Anmeldung ein Verlaufseintrag `event_changed` mit `data={"changes": [...], "sequence": event.ics_sequence}`; Rückgabe Anzahl. Aufgerufen aus PATCH der Veranstaltung, wenn `ics_sequence` gestiegen ist **und** die Veranstaltung `published`/`paused` ist; `changes` ⊂ `{"time", "place"}`.
- `notify`: `event_changed` → Vorlage `event_changed` (alte und neue Werte stehen nicht im Verlauf; die Mail nennt die **aktuellen** Daten und welche Art sich geändert hat), ICS nur für `CONFIRMED`.

- [ ] **Step 1: Failing tests:** `test_time_change_mails_confirmed_with_new_sequence`; `test_title_change_sends_nothing`; `test_draft_event_change_sends_nothing`; `test_pending_gets_mail_without_ics`; `test_waitlisted_gets_nothing`.
- [ ] **Step 2–4.** **Step 5:** Commit `feat: Änderungsmail mit aktualisiertem Kalendereintrag`.

---

### Task 8: Frontend-Grundlage

**Files:**
- Modify: `frontend/package.json` (Vitest, `"test": "vitest run"`), `frontend/src/main.tsx`, `frontend/src/App.tsx`, `frontend/src/api.ts` → `frontend/src/api/client.ts` (+ Re-Export)
- Create: `src/api/types.ts`, `src/api/manage.ts`, `src/components/{ui,ConfirmProvider,Dialog,RowActions,KebabMenu,StatusBadge,Nav,RequireRole}.tsx`, `src/lib/status.ts`, `src/lib/format.ts`, `src/lib/*.test.ts`, `scripts/check-no-browser-dialogs.mjs`, Übersetzungen

**Interfaces:**
- `api/client.ts`: `class ApiError extends Error { status: number; code: string; fields?: Record<string, string[]> }` – liest `{code}` oder DRF-`{detail}` (dann `code = "http_<status>"`); `request<T>(path, init)`, `download(path) -> Promise<Blob>`.
- `api/manage.ts`: typisierte Funktionen je Endpunkt aus Task 2–6 (Namen = Ressource + Verb, z. B. `listEvents`, `createEvent`, `patchQuota`, `bulkRegistrations`).
- `lib/status.ts`: `statusLabel(status, emailUnverified, t) -> string` (§6.3-Namen), `statusTone(status) -> "brand" | "ok" | "warn" | "muted" | "danger"`; `lib/format.ts`: `formatDateRange(starts, ends, lang) -> string` (gleicher Tag: nur Endzeit).
- `components/ui.tsx` – kopiert aus `/Users/rrolf/dev/kalkulierbar/frontend/src/components/ui.tsx` (Button, TextInput, TextArea, Select, Field, Card, PageHeader mit `intro`, Badge, ErrorNote, EmptyState, Table, Segmented, Narrow); `ConfirmProvider`/`useConfirm`, `Dialog`, `RowActions`, `KebabMenu` ebenso aus kalkulierBAR kopiert; Header-Kommentar nennt die Quelle.
- Router (`createBrowserRouter`): `/` (Start: angemeldet → Weiterleitung `/veranstaltungen`), `/veranstaltungen`, `/veranstaltungen/neu`, `/veranstaltungen/:id/*`, `/einrichtung/:org/{orte,gruppen,admins}`, `/admin/veranstalter`, `/einladung/:token`; `RequireRole` (`login` | `organizer` | `orgAdmin` | `systemAdmin`) leitet sonst zur Anmeldung bzw. zeigt „Keine Berechtigung“.
- `Nav`: Veranstaltungen (immer für Organisatoren), Einrichtung (nur mit `admin_organizers`), Admin (nur `is_system_admin`).
- Layout: Hauptbereich nutzt die volle Breite (`max-w-6xl`), Formulare in `Narrow`.

- [ ] **Step 1: Failing tests (Vitest):** `status.test.ts` (alle Status inkl. „Mail unbestätigt“, de/en), `format.test.ts` (gleicher Tag/mehrtägig, Zeitzone Europe/Berlin), `client.test.ts` (Fehlerform `{code}` und `{detail}`, `fetch` gemockt).
- [ ] **Step 2:** `docker compose exec -T frontend npm install` (Lockfile aktualisieren), Tests → FAIL.
- [ ] **Step 3:** Implementieren.
- [ ] **Step 4:** `npx vitest run`, `npx tsc -b`, `node scripts/check-no-browser-dialogs.mjs` → grün.
- [ ] **Step 5:** Commit `feat(frontend): Router, API-Client und UI-Grundbausteine`.

---

### Task 9: Seiten Einrichtung und Admin

**Files:**
- Create: `src/pages/admin/Organizers.tsx`, `src/pages/setup/{Venues,Groups,OrganizerAdmins}.tsx`, `src/components/UserPicker.tsx`, Übersetzungen

**Interfaces / Verhalten:**
- **Admin → Veranstalter:** Liste, „+“ oben rechts, Bearbeiten im Dialog (Name, Slug nur beim Anlegen, Kontaktadresse, Name für Einwilligungen), Löschen mit Rückfrage (409 `organizer_in_use` als verständliche Meldung).
- **Einrichtung → Orte:** Liste mit aktiv/inaktiv, Dialog mit allen Ortsfeldern; übersetzbare Felder über `TranslatableField` aus `@basicbar/ui`; Löschen → bei 409 Angebot „Stattdessen deaktivieren“.
- **Einrichtung → Gruppen:** Liste der freigegebenen IdP-Gruppen, Eingabe mit Hinweis „`*` = alle Uni-Konten“, Rückfrage beim Hinzufügen von `*`.
- **Einrichtung → Admins:** `UserPicker` (Suche ab 3 Zeichen über `/api/manage/users/`), Entfernen mit Rückfrage.
- Jede Seite mit `PageHeader` + `intro`.

- [ ] **Step 1:** Seiten bauen.
- [ ] **Step 2:** `npx tsc -b`, `npx vitest run`, Dialog-Check → grün.
- [ ] **Step 3:** Im Browser prüfen (Dev-Server, Login `admin-demo`): Veranstalter anlegen, Ort anlegen/deaktivieren, Gruppe `*` freigeben, Admin hinzufügen; Konsole ohne Fehler.
- [ ] **Step 4:** Commit `feat(frontend): Einrichtung und Admin`.

---

### Task 10: Veranstaltungsliste und Editor

**Files:**
- Create: `src/pages/events/{EventList,EventEditor,EventQuotas,EventQuestions,EventSettings}.tsx`, `src/components/{QuotaUsageBar,LifecycleActions}.tsx`, Übersetzungen

**Verhalten:**
- **Liste:** Karten/Tabelle „Meine Veranstaltungen“ mit Datum, Status-Badge, Auslastung je Kontingent (Balken belegt/vorläufig/Warteliste, Zahlen), Filter Status; „+ Neue Veranstaltung“ nur mit `can_create_events`.
- **Neu:** Veranstalter (vorausgewählt, wenn nur einer), Titel, Beginn/Ende → legt Entwurf an und öffnet den Editor.
- **Editor** (`/veranstaltungen/:id`, Reiter: Übersicht, Teilnehmende, Kontingente & Codes, Fragen, Team, Einstellungen):
  - *Übersicht:* Titel, Kurztext, Beschreibung (`RichTextEditor` aus `@basicbar/ui/rich-text-editor`), Zeit, Ort (Auswahl aktiver Orte oder Freitext), Online-Link; Inhalte de/en über `TranslatableField`.
  - *Kontingente:* Liste mit Plätzen/Belegung, Dialog mit Plätzen, Zugang, Zeitfenster, Annahmeart (bei „automatisch bis N“ Feld N), Wenn voll, „Freie Plätze übergeben an … am …“; 409-Codes als Klartext.
  - *Fragen:* Liste, Dialog (Text de/en, Typ, Optionen über `ListInput`-artige Eingabe, Pflicht); Hinweis bei veröffentlichter Veranstaltung „Neue Fragen sehen nur künftige Anmeldungen“.
  - *Einstellungen:* Mailbestätigung (+ Stunden), Begleitpersonen (max.), Nachrücken bis … Stunden vorher, Kontaktadresse, Anmeldezeitraum.
  - `LifecycleActions` im Kopf: Veröffentlichen / Pausieren („Not-Aus“, rot hervorgehoben bei laufender Anmeldung) / Fortsetzen / Beenden / Absagen / Kopieren; Löschen und Sperren im Drei-Punkte-Menü nur für Admins; jede unumkehrbare Aktion mit `useConfirm`, Absagen und Löschen mit Klartext, wie viele Personen betroffen sind; Löschen verlangt Eingabe des Titels.
  - `not_publishable` zeigt die fehlenden Punkte als Liste.

- [ ] **Step 1:** Seiten bauen.
- [ ] **Step 2:** `tsc`, `vitest`, Dialog-Check → grün.
- [ ] **Step 3:** Im Browser: Veranstaltung anlegen, drei Kontingente wie im Demo-Seed, Frage, veröffentlichen, pausieren, fortsetzen, kopieren; Zeit ändern bei veröffentlichter Veranstaltung → Änderungsmail im Backend-Log/Mailbackend; keine Konsolenfehler.
- [ ] **Step 4:** Commit `feat(frontend): Veranstaltungen anlegen und bearbeiten`.

---

### Task 11: Teilnehmende, Team und Codes im Frontend

**Files:**
- Create: `src/pages/events/{EventParticipants,ParticipantDetail,EventTeam,EventCodes}.tsx`, Übersetzungen

**Verhalten:**
- **Teilnehmende:** Tabelle (Name, E-Mail, Status-Badge inkl. „Mail unbestätigt“, Kontingent, Begleitungen, Wartelistenplatz, Anmeldezeit), Filter Status/Kontingent, Suche, Mehrfachauswahl mit Sammelaktionen (Annehmen, Ablehnen, Absagen – Ergebnisliste je Person nach der Aktion), Export-Knöpfe CSV/XLSX.
- **Detail** (Seitenleiste oder eigene Route `…/teilnehmende/:rid`): Stammdaten, Antworten mit Fragetext, Verlauf chronologisch (Statusnamen, wer, wann; Notizen hervorgehoben), Notiz hinzufügen, Aktionen Annehmen/Ablehnen/Absagen/„Platz anbieten“ (nur Warteliste); Fehler `unverified`, `no_seat`, `not_pending` als Klartext.
- **Team:** Mitglieder mit Entfernen, Hinzufügen per `UserPicker` oder Mailadresse (Einladung), offene Einladungen mit Zurückziehen.
- **Codes:** je Code-Kontingent Liste, „Codes erzeugen“ (Sammelcode mit Anzahl Einlösungen oder persönliche Codes aus einer Liste von Mailadressen), „Per Mail senden“ (Mehrfachauswahl), Link kopieren (Zwischenablage, Bestätigungs-Toast), Zurückziehen.

- [ ] **Step 1:** Seiten bauen.
- [ ] **Step 2:** `tsc`, `vitest`, Dialog-Check → grün.
- [ ] **Step 3:** Im Browser mit Demo-Daten: zwei Anmeldungen per öffentlicher API (curl) anlegen, eine annehmen, eine ablehnen, Notiz, Sammelaktion, CSV öffnen; Team-Einladung per Mail; persönliche Codes erzeugen und senden.
- [ ] **Step 4:** Commit `feat(frontend): Teilnehmende, Team und Codes`.

---

### Task 12: Einladung annehmen, Demo-Daten, Abschluss

**Files:**
- Create: `src/pages/AcceptInvitation.tsx`
- Modify: `backend/events/management/commands/seed_demo.py` (Demo-Organisator `demo` als Team-Mitglied und HOI-Admin `admin-demo`, wenn die User existieren; drei Demo-Anmeldungen in verschiedenen Status), `keycloak/realm-export.json` falls eine Demo-Gruppe für Organisatoren nötig ist, `README.md`, `CLAUDE.md`, `docs/superpowers/plans/2026-11-24-ticketbar-plan-1a-nachlese.md` (erledigte Punkte abhaken)

**Verhalten:**
- `/einladung/:token`: zeigt Veranstaltung und Veranstalter (GET), ohne Login „Mit Uni-Konto anmelden“ (Rücksprung auf dieselbe Seite), mit Login „Einladung annehmen“ → Weiterleitung in die Veranstaltung; abgelaufen → Klartext.
- README: Abschnitt „Rollen“ (Systemadmin über IdP-Gruppe, Veranstalter-Admins, Gruppenfreigaben, Team) und kurze Anleitung „Erste Veranstaltung“.
- CLAUDE.md: App `manage`, Frontend-Struktur, Befehle `vitest`/Dialog-Check.

- [ ] **Step 1: Failing test:** `seed_demo` legt Team-Mitgliedschaft und Demo-Anmeldungen idempotent an.
- [ ] **Step 2:** Implementieren, Doku.
- [ ] **Step 3:** Gesamtlauf: Backend-Suite, ruff, `makemigrations --check`, `tsc -b`, `vitest`, Dialog-Check → grün; End-to-End im Browser: `admin-demo` legt Veranstalter-Admin fest → `demo` legt Veranstaltung an → öffentliche Anmeldung per API → `demo` nimmt an → Export.
- [ ] **Step 4:** Commit `feat: Einladung annehmen, Demo-Daten und Doku`; Branch bleibt für die Integration durch den Menschen.

---

## Abdeckung

| Spec | Task |
|---|---|
| §5 Rollen, Gruppen, Team, Einladung per Link | 1, 2, 4, 9, 12 |
| §6.1 Veranstaltung, Lebenszyklus, Not-Aus, Kopieren, Fragen, Sperren/Löschen | 3, 10 |
| §6.2 Kontingente, Codes (Mail/Link) | 3, 5, 10, 11 |
| §6.3 Status im Backend | 6, 8, 11 |
| §6.4 aktualisierter Kalendereintrag | 7 |
| §6.5 Interne Notiz | 6, 11 |
| §6.10 Orte, Themenbereiche*, Gruppen, Sperren, Statistik* | 2, 3, 9 |
| §6.11 Liste, Teilnehmerliste, Sammelaktionen, Export, Verlauf | 6, 10, 11 |

\* Themenbereiche und Statistik gehören laut Spec §7 zu Stufe 3. Den Embed-Code zum Kopieren (§6.11) liefert Plan 1c zusammen mit dem Embed.
