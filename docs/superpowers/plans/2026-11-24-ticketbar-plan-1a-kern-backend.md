# ticketBAR Plan 1a – Gerüst und Buchungskern (Backend) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ein lauffähiges ticketBAR-Backend, in dem sich eine Person über die
öffentliche API zu einer Veranstaltung anmelden, ihre Mailadresse bestätigen,
ihren Status einsehen, absagen und den Kalendereintrag laden kann – mit
Kontingenten, Einladungscodes, Annahmearten, Nachrückerliste und
idempotenten Mails.

**Architecture:** Gerüst aus dem BasicBar-Copier-Template. Fachlogik in
Django-Apps `organizers`, `venues`, `events`, `registrations`, `mailing`.
Die Platzvergabe ist ein reiner Python-Kern ohne Django-Import
(`registrations/engine/`), die Services halten die Datenbank-Sperre
(`select_for_update` auf der Veranstaltung) und schreiben jeden Statuswechsel
als Verlaufseintrag; jeder Verlaufseintrag löst höchstens eine Mail aus
(Schlüssel = Eintrag). Hintergrundarbeit läuft über den Befehl `tick` per
Host-Cron.

**Tech Stack:** Python/Django + DRF, `basicbar-auth` (OIDC), Postgres,
`icalendar` für ICS, Docker Compose; Tests mit `manage.py test`.

**Spec:** `docs/superpowers/specs/2026-11-24-ticketbar-design.md`

### Einordnung: Stufe 1 in drei Plänen

| Plan | Inhalt | Ergebnis |
|---|---|---|
| **1a (dieser)** | Gerüst, Veranstalter/Rollen, Orte, Veranstaltungen, Kontingente, Codes, Platzvergabe, Anmeldung, Bestätigung, Absage, Mails + ICS, öffentliche API, `tick` | Buchung Ende-zu-Ende per API, durch Tests belegt |
| 1b | Verwaltungs-API und Organisatoren-Backend (SPA): Veranstalter-/Orte-/Gruppenpflege, Veranstaltungs-Editor mit Kontingenten und Fragen, Team, Teilnehmerliste mit Annehmen/Ablehnen, Notizen, Not-Aus, Export CSV/XLSX, Sperren/Löschen | HOI kann ohne Entwickler Veranstaltungen betreiben |
| 1c | Öffentliche Seiten (Anmeldeformular, „Meine Anmeldung“, Bestätigungsseiten), iframe-Embed nach orientierBAR, Datenschutz-/Barrierefreiheitsseiten, Löschfristen mit Statistik-Snapshot | Einbindung in TYPO3, Betrieb datenschutzkonform |

1b und 1c werden nach Abschluss von 1a gegen den dann echten Code geplant.

## Global Constraints

- Gerüst: `pipx run copier copy --vcs-ref HEAD /Users/rrolf/dev/basicbar .` – `--vcs-ref HEAD` ist Pflicht.
- Copier-Antworten: `project_slug=ticketbar`, `project_title=ticketBAR`, `project_description="Anmeldung zu Veranstaltungen"`, `frontend_port=5181`, `backend_port=8009`, `keycloak_port=8088`, `postgres_port=5440`, `brand_hue=25`, `neutral_hue=220`, `use_lti=false`, `ci_host=gitlab`.
- Paketcode von basicbar wird nie lokal gepatcht.
- Apache-2.0, SPDX-Header in jeder Quelldatei (`# SPDX-License-Identifier: Apache-2.0` / `# Copyright 2026 Universität Osnabrück (virtUOS)`).
- Backend-Texte: englische msgids mit `gettext`, Deutsch in `backend/locale/de/LC_MESSAGES/django.po` (`.po` + `.mo` einchecken).
- Kein Django-Admin für Fachdaten (Pflege kommt ins Frontend, Plan 1b).
- Reine Kerne in `*/engine/` importieren kein Django.
- **Ein GET ändert nie Zustand** (Link-Scanner, Spec §6.5) – Bestätigen, Absagen, Einlösen nur per POST.
- Je Veranstaltung und Mailadresse (case-insensitiv) höchstens eine *aktive* Anmeldung (Status nicht `cancelled`/`rejected`).
- Überbuchung ist ausgeschlossen: Platzentscheidungen nur unter `select_for_update()` der Veranstaltung.
- Zeitzone `Europe/Berlin`, Sprachen `de`/`en`.
- Git: Branch + Merge Request, nie direkt auf `main`; Commit-Nachrichten enden mit `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. **Zwei Anmeldungen um den letzten Platz gleichzeitig** – genau eine bekommt ihn, die andere landet auf der Nachrückerliste. → Test in Task 7 (`test_concurrent_last_seat`, `TransactionTestCase` mit zwei Threads).
2. **Begleitpersonen passen nicht mehr ganz hinein** (2 Plätze frei, Anmeldung mit 2 Begleitungen = 3) – die Anmeldung wartet vollständig, nichts wird geteilt; beim Nachrücken wird eine kleinere spätere Anmeldung nicht vorgezogen, wenn die vordere nicht passt (Reihenfolge bleibt fair). → Tests in Task 5.
3. **Dieselbe Mailadresse in anderer Schreibweise** (`Anna@X.de` vs. `anna@x.de `) – zweite Anmeldung wird abgelehnt mit `already_registered`, nach Absage ist eine neue möglich. → Test in Task 7.
4. **Bestätigungslink wird doppelt oder nach Ablauf geöffnet** – zweites POST ist folgenlos (200, gleicher Status), abgelaufene unbestätigte Anmeldung meldet `expired`. → Tests in Task 8.
5. **Mail-Versand schlägt fehl** (SMTP down) – die Anmeldung bleibt gespeichert, die Mail wird von `tick` erneut versucht und nie doppelt verschickt. → Test in Task 9.

---

## Dateistruktur (nach Task 1)

```
backend/
  accounts/roles.py                 # Gruppen aus Claims, Rechte-Prädikate
  organizers/{models,tests}.py      # Organizer, OrganizerAdmin, GroupGrant
  venues/{models,tests}.py          # Venue
  events/models.py                  # Event, Quota, Question, TeamMember
  events/codes.py                   # InviteCode-Erzeugung und Einlösung
  events/tests/
  registrations/engine/allocation.py  # reiner Kern
  registrations/engine/status.py      # Statuskonstanten
  registrations/models.py           # Registration, TimelineEntry
  registrations/services.py         # register, verify, cancel, decide, promote, release, expire
  registrations/api.py, urls.py     # öffentliche API
  registrations/tests/
  mailing/models.py                 # SentMail
  mailing/send.py                   # send_once, retry_pending
  mailing/ics.py                    # build_ics
  mailing/notify.py                 # Verlaufseintrag → Mail
  mailing/templates/mailing/*.txt   # de/en über gettext
  common/management/commands/tick.py
```

---

### Task 1: Gerüst erzeugen und Projektgrundlagen

**Files:**
- Create: gesamtes Gerüst per Copier in `/Users/rrolf/dev/ticketbar`
- Modify: `CLAUDE.md` (Projektabschnitt), `backend/requirements.txt` (`icalendar`)
- Keep: `docs/superpowers/` (vorhanden, darf nicht überschrieben werden)

**Interfaces:**
- Produces: lauffähige Compose-Umgebung (`backend`, `frontend`, `db`, `keycloak`), `accounts.User`, `accounts.permissions.IsAdmin`.

- [ ] **Step 1:** `cd /Users/rrolf/dev/ticketbar && pipx run copier copy --vcs-ref HEAD --trust /Users/rrolf/dev/basicbar . --data project_slug=ticketbar --data project_title=ticketBAR --data "project_description=Anmeldung zu Veranstaltungen" --data frontend_port=5181 --data backend_port=8009 --data keycloak_port=8088 --data postgres_port=5440 --data brand_hue=25 --data neutral_hue=220 --data use_lti=false --data ci_host=gitlab`
  Expected: Dateien erzeugt, `docs/superpowers/specs/…` unverändert vorhanden.
- [ ] **Step 2:** `icalendar>=6,<7` in `backend/requirements.txt` ergänzen.
- [ ] **Step 3:** In `CLAUDE.md` einen Abschnitt „Projekt“ ergänzen: Spec-/Plan-Pfade, Ports (5181/8009/8088/5440), Apps-Überblick (aus der Dateistruktur oben), die Regeln „GET ändert nie Zustand“, „Platzentscheidungen nur unter Sperre der Veranstaltung“, „jede Mail über einen Verlaufseintrag, Schlüssel `tl:<id>`“, Cron-Befehl `tick` alle 5 Minuten.
- [ ] **Step 4:** `docker compose up -d --build && docker compose exec backend python manage.py migrate && docker compose exec backend python manage.py test`
  Expected: Migrationen laufen, Template-Tests grün.
- [ ] **Step 5:** `git init -b main && git add -A && git commit -m "Gerüst aus basicbar-Template"`, danach `git switch -c feature/plan-1a-kern`.

---

### Task 2: Veranstalter und Rollen

**Files:**
- Create: `backend/organizers/` (App, `models.py`, `tests.py`, Migration), `backend/accounts/roles.py`, `backend/accounts/test_roles.py`
- Modify: `backend/config/settings.py` (`INSTALLED_APPS`)

**Interfaces:**
- Produces:
  - `organizers.models.Organizer(name: str, slug: SlugField unique, contact_email: EmailField, consent_label: str)` – `consent_label` ist der Name in Einwilligungstexten (z. B. „HOI“).
  - `organizers.models.OrganizerAdmin(organizer FK, user FK)` unique (organizer, user).
  - `organizers.models.GroupGrant(organizer FK, group: str)` unique (organizer, group); `group == "*"` heißt „alle OIDC-Konten“.
  - `accounts.roles.groups_of(user) -> frozenset[str]` – liest `user.claims[settings.OIDC_GROUPS_CLAIM]` (Default `"groups"`), akzeptiert Liste oder String, entfernt führende/abschließende `/`.
  - `accounts.roles.is_system_admin(user) -> bool` – `is_staff or is_superuser`.
  - `accounts.roles.is_organizer_admin(user, organizer) -> bool` – Systemadmin oder `OrganizerAdmin`.
  - `accounts.roles.creatable_organizers(user) -> QuerySet[Organizer]` – Systemadmin: alle; sonst Veranstalter mit `OrganizerAdmin` des Users oder einem `GroupGrant`, dessen `group` in `groups_of(user)` liegt oder `"*"` ist. Nur für authentifizierte User mit gesetztem `subject` (OIDC), sonst leer.

- [ ] **Step 1: Failing tests** in `accounts/test_roles.py`:

```python
def test_groups_of_reads_claim_list_and_strips_slashes(self):
    u = make_user(claims={"groups": ["/hoi/orga", "staff"]})
    self.assertEqual(groups_of(u), frozenset({"hoi/orga", "staff"}))

def test_groups_of_accepts_single_string(self):
    self.assertEqual(groups_of(make_user(claims={"groups": "x"})), frozenset({"x"}))

def test_creatable_organizers_via_group_grant(self):
    hoi = Organizer.objects.create(name="HOI", slug="hoi", contact_email="h@x.de", consent_label="HOI")
    km = Organizer.objects.create(name="KM", slug="km", contact_email="k@x.de", consent_label="KM")
    GroupGrant.objects.create(organizer=hoi, group="hoi/orga")
    u = make_user(claims={"groups": ["/hoi/orga"]})
    self.assertEqual(list(creatable_organizers(u)), [hoi])

def test_wildcard_grant_allows_every_oidc_account(self):
    GroupGrant.objects.create(organizer=hoi, group="*")
    self.assertIn(hoi, creatable_organizers(make_user(claims={})))

def test_participant_without_grant_gets_nothing(self):
    self.assertEqual(list(creatable_organizers(make_user(claims={"groups": ["students"]}))), [])

def test_system_admin_sees_all(self):
    self.assertEqual(set(creatable_organizers(make_user(is_staff=True))), {hoi, km})
```

`make_user` ist ein Test-Helfer in `accounts/testing.py` (`username`, `subject` automatisch eindeutig, `claims`, `is_staff`).

- [ ] **Step 2:** `docker compose exec backend python manage.py test accounts.test_roles` → FAIL (Import).
- [ ] **Step 3:** Modelle, Migration und `roles.py` mit den Signaturen oben implementieren.
- [ ] **Step 4:** Tests → PASS.
- [ ] **Step 5:** Commit `feat(organizers): Veranstalter, Gruppenfreigaben und Rollenprüfung`.

---

### Task 3: Orte

**Files:**
- Create: `backend/venues/` (`models.py`, `tests.py`, Migration)

**Interfaces:**
- Produces: `venues.models.Venue(organizer FK PROTECT, name, street, postal_code, city, room: str blank, directions: TextField blank, accessibility: TextField blank, map_url: URLField blank, is_active: bool=True)`; Methode `one_line() -> str` (`"Name, Raum, Straße, PLZ Ort"`, leere Teile ausgelassen) – Grundlage für `LOCATION` im ICS.
- `name`, `directions`, `accessibility` sind übersetzbar (modeltranslation wie im Template konfiguriert, `de`/`en`).

- [ ] **Step 1: Failing test** `test_one_line_skips_empty_parts`: Venue ohne Raum → `"Innovationswerkstatt, Seminarstraße 20, 49074 Osnabrück"`.
- [ ] **Step 2:** Test → FAIL.
- [ ] **Step 3:** Modell, Übersetzungsregistrierung, Migration.
- [ ] **Step 4:** Test → PASS.
- [ ] **Step 5:** Commit `feat(venues): Ortsvorlagen`.

---

### Task 4: Veranstaltungen, Kontingente, Fragen, Team

**Files:**
- Create: `backend/events/` (`models.py`, `validation.py`, `tests/test_models.py`, Migration)

**Interfaces:**
- Consumes: `Organizer`, `Venue`, `accounts.User`.
- Produces:
  - `events.models.Event`:
    `uuid (UUID, unique, default uuid4)`, `organizer FK PROTECT`, `slug (unique)`, `title`, `summary`, `description` (Rich-Text-HTML, gespeichert über die nh3-Allowlist aus `basicbar_integrations`), `starts_at`, `ends_at`, `venue FK null`, `location_text` (Freitext, wenn kein Ort), `online_url`,
    `status` ∈ `draft|published|paused|ended|cancelled` (Default `draft`), `locked_by_admin: bool`,
    `registration_opens_at null`, `registration_closes_at null`,
    `require_email_verification: bool = True`, `verification_hours: int = 24`,
    `max_companions: int = 0`, `promote_until_hours_before: int | null` (null = bis Beginn),
    `contact_email` (leer = `organizer.contact_email`),
    `ics_sequence: int = 0`.
    `save()` erhöht `ics_sequence` um 1, wenn sich bei einer bestehenden Veranstaltung `starts_at`, `ends_at`, `venue_id` oder `location_text` geändert hat (Kalendereinträge der Teilnehmenden werden so aktualisiert, Spec §6.4).
    Methoden: `is_open_for_registration(now) -> bool` (published, nicht gesperrt, innerhalb des Anmeldezeitraums, `now < starts_at`), `effective_contact_email() -> str`, `location_line() -> str`.
    Übersetzbar: `title`, `summary`, `description`.
  - `events.models.Quota`:
    `event FK CASCADE`, `name`, `position: int`, `seats: int ≥ 0`, `access` ∈ `public|code`,
    `opens_at null`, `closes_at null`,
    `acceptance` ∈ `auto|review|auto_until`, `auto_limit: int | null` (Pflicht bei `auto_until`, `0 < auto_limit ≤ seats`),
    `when_full` ∈ `waitlist|closed`,
    `release_to FK self null` (gleiche Veranstaltung, nicht sich selbst), `release_at null` (Pflicht, wenn `release_to` gesetzt), `released_at null`.
  - `events.models.Question`: `event FK`, `position`, `label` (übersetzbar), `kind` ∈ `choice|multi|bool|text`, `options: JSONField list[str]` (Pflicht für `choice|multi`, ≥ 2 Einträge), `required: bool`.
  - `events.models.TeamMember`: `event FK`, `user FK`, unique (event, user).
  - `events.validation.validate_quota(quota) -> None` (wirft `ValidationError` mit Codes `auto_limit_required`, `auto_limit_range`, `release_target_invalid`, `release_at_required`), aufgerufen aus `Quota.clean()`.

- [ ] **Step 1: Failing tests** in `events/tests/test_models.py`:

```python
def test_auto_until_requires_limit_within_seats(self):
    q = Quota(event=ev, name="A", seats=10, acceptance="auto_until", auto_limit=None)
    with self.assertRaises(ValidationError) as cm: q.full_clean()
    self.assertIn("auto_limit_required", str(cm.exception.error_dict))
    q.auto_limit = 11
    with self.assertRaises(ValidationError): q.full_clean()

def test_release_target_must_be_same_event(self):
    other = make_event(); target = Quota.objects.create(event=other, name="X", seats=1)
    q = Quota(event=ev, name="Early", seats=5, release_to=target, release_at=now())
    with self.assertRaises(ValidationError): q.full_clean()

def test_is_open_for_registration(self):
    ev.status = "published"; ev.save()
    self.assertTrue(ev.is_open_for_registration(ev.starts_at - timedelta(days=1)))
    ev.locked_by_admin = True
    self.assertFalse(ev.is_open_for_registration(ev.starts_at - timedelta(days=1)))
    ev.locked_by_admin = False; ev.status = "paused"
    self.assertFalse(ev.is_open_for_registration(ev.starts_at - timedelta(days=1)))
    ev.status = "published"
    self.assertFalse(ev.is_open_for_registration(ev.starts_at))

def test_contact_falls_back_to_organizer(self):
    self.assertEqual(ev.effective_contact_email(), ev.organizer.contact_email)

def test_time_change_bumps_ics_sequence(self):
    ev.title = "Neu"; ev.save(); self.assertEqual(ev.ics_sequence, 0)
    ev.starts_at += timedelta(hours=1); ev.save(); self.assertEqual(ev.ics_sequence, 1)
```

`make_event()` / `make_quota()` als Fabriken in `events/testing.py` (veröffentlicht, Beginn in 14 Tagen, ein öffentliches Kontingent mit 10 Plätzen, `auto`, `waitlist`).

- [ ] **Step 2:** Tests → FAIL.
- [ ] **Step 3:** Modelle, Validierung, Übersetzungsregistrierung, Migration, Fabriken.
- [ ] **Step 4:** Tests → PASS.
- [ ] **Step 5:** Commit `feat(events): Veranstaltungen mit Kontingenten, Fragen und Team`.

---

### Task 5: Platzvergabe-Kern (ohne Django)

**Files:**
- Create: `backend/registrations/engine/__init__.py`, `engine/status.py`, `engine/allocation.py`, `registrations/tests/test_engine.py`

**Interfaces:**
- Produces (`engine/status.py`): Konstanten `PENDING="pending"`, `CONFIRMED="confirmed"`, `WAITLISTED="waitlisted"`, `REJECTED="rejected"`, `CANCELLED="cancelled"`; `HOLDS_SEAT = {PENDING, CONFIRMED}`; `ACTIVE = {PENDING, CONFIRMED, WAITLISTED}`. „Mail unbestätigt“ ist kein Status, sondern `email_verified_at is None` bei Pflicht zur Bestätigung (Spec §6.3 wird so in der UI abgebildet).
- Produces (`engine/allocation.py`), alle Dataclasses `frozen=True`:

```python
@dataclass(frozen=True)
class QuotaState:
    id: int; access: str; opens_at: datetime | None; closes_at: datetime | None
    seats: int; acceptance: str; auto_limit: int | None; when_full: str
    held: int            # Plätze (inkl. Begleitungen) mit Status in HOLDS_SEAT
    confirmed: int       # davon CONFIRMED

@dataclass(frozen=True)
class WaitEntry:
    registration_id: int; quota_id: int; size: int; eligible: bool  # eligible=False: Mail unbestätigt

@dataclass(frozen=True)
class Decision:
    quota_id: int | None; status: str | None   # status None = abgewiesen
    reason: str | None                         # "no_open_quota" | "full_closed" | None

def is_open(q: QuotaState, now: datetime) -> bool
def choose_quota(quotas: list[QuotaState], now: datetime, code_quota_id: int | None) -> QuotaState | None
def decide(q: QuotaState, size: int) -> Decision
def promotions(quotas: list[QuotaState], waitlist: list[WaitEntry]) -> list[tuple[int, int, str]]
    # -> [(registration_id, quota_id, new_status), …]
```

Regeln (Spec §6.2, „Regeln der Platzvergabe“):
- `choose_quota`: mit Code → genau dieses Kontingent, sofern offen, sonst `None`. Ohne Code → unter offenen `public`-Kontingenten das mit dem frühesten `closes_at` (None zählt als unendlich), bei Gleichstand kleinste `position`/`id`-Reihenfolge der Eingabeliste.
- `decide`: `free = seats - held`. Passt `size ≤ free`: Status `CONFIRMED` bei `auto`, `PENDING` bei `review`, bei `auto_until` `CONFIRMED` wenn `confirmed + size ≤ auto_limit`, sonst `PENDING`. Passt nicht: `WAITLISTED` bei `when_full=waitlist`, sonst abgewiesen mit `full_closed`.
- `promotions`: Warteliste in Eingabereihenfolge (= Anmeldereihenfolge). Für jedes Kontingent zuerst dessen eigene Wartende, dann Wartende anderer Kontingente nur, wenn dieses Kontingent `public` ist und der Wartende aus einem `public`-Kontingent stammt. Nicht-`eligible` Einträge werden übersprungen. **Passt der vorderste berechtigte Wartende nicht, rückt für dieses Kontingent niemand nach** (keine Überholung). Status des Nachrückenden nach `decide`-Regeln (also ggf. `PENDING`). Der interne Zustand (`held`, `confirmed`) wird nach jeder Zuteilung fortgeschrieben.

- [ ] **Step 1: Failing tests** in `registrations/tests/test_engine.py` (reines `unittest.TestCase`, kein DB):

```python
def q(**kw): return QuotaState(**{"id": 1, "access": "public", "opens_at": None, "closes_at": None,
    "seats": 10, "acceptance": "auto", "auto_limit": None, "when_full": "waitlist",
    "held": 0, "confirmed": 0, **kw})

def test_early_bird_is_chosen_first(self):
    early = q(id=1, closes_at=NOW + timedelta(days=3)); general = q(id=2)
    self.assertEqual(choose_quota([general, early], NOW, None).id, 1)

def test_closed_window_is_skipped(self):
    early = q(id=1, closes_at=NOW - timedelta(seconds=1)); general = q(id=2)
    self.assertEqual(choose_quota([early, general], NOW, None).id, 2)

def test_code_quota_not_chosen_without_code(self):
    vip = q(id=1, access="code")
    self.assertIsNone(choose_quota([vip], NOW, None))
    self.assertEqual(choose_quota([vip], NOW, 1).id, 1)

def test_auto_until_switches_to_pending_after_limit(self):
    self.assertEqual(decide(q(acceptance="auto_until", auto_limit=3, held=2, confirmed=2), 1).status, CONFIRMED)
    self.assertEqual(decide(q(acceptance="auto_until", auto_limit=3, held=3, confirmed=3), 1).status, PENDING)

def test_companions_that_do_not_fit_go_to_waitlist(self):
    self.assertEqual(decide(q(held=8), 3).status, WAITLISTED)

def test_full_and_closed_rejects(self):
    d = decide(q(held=10, when_full="closed"), 1)
    self.assertIsNone(d.status); self.assertEqual(d.reason, "full_closed")

def test_promotion_does_not_let_smaller_entry_overtake(self):
    quotas = [q(id=1, held=8)]
    wl = [WaitEntry(10, 1, 3, True), WaitEntry(11, 1, 1, True)]
    self.assertEqual(promotions(quotas, wl), [])

def test_promotion_skips_unverified(self):
    wl = [WaitEntry(10, 1, 1, False), WaitEntry(11, 1, 1, True)]
    self.assertEqual(promotions([q(id=1, held=9)], wl), [(11, 1, CONFIRMED)])

def test_promotion_prefers_own_quota_then_public(self):
    vip = q(id=1, access="code", held=4, seats=5); pub = q(id=2, held=10)
    wl = [WaitEntry(10, 2, 1, True), WaitEntry(11, 1, 1, True)]
    self.assertEqual(promotions([vip, pub], wl), [(11, 1, CONFIRMED)])

def test_public_seat_goes_to_waiter_of_other_public_quota(self):
    early = q(id=1, held=9); general = q(id=2, held=10)
    self.assertEqual(promotions([early, general], [WaitEntry(10, 2, 1, True)]), [(10, 1, CONFIRMED)])
```

- [ ] **Step 2:** `docker compose exec backend python manage.py test registrations.tests.test_engine` → FAIL.
- [ ] **Step 3:** `engine/status.py` und `engine/allocation.py` nach den Regeln oben; kein Import aus `django`.
- [ ] **Step 4:** Tests → PASS; zusätzlich `grep -rn "django" backend/registrations/engine` → keine Treffer.
- [ ] **Step 5:** Commit `feat(registrations): Platzvergabe-Kern ohne Django`.

---

### Task 6: Einladungscodes

**Files:**
- Create: `backend/events/codes.py`, `backend/events/tests/test_codes.py`
- Modify: `backend/events/models.py` (Modell `InviteCode`), Migration

**Interfaces:**
- Produces:
  - `events.models.InviteCode(quota FK CASCADE, code: str unique (10 Zeichen aus `ABCDEFGHJKLMNPQRSTUVWXYZ23456789`), kind ∈ personal|shared, email: EmailField blank, max_uses: int (personal = 1), uses: int = 0, expires_at null, created_at)`.
  - `events.codes.generate(quota, *, kind: str, count: int = 1, max_uses: int = 1, email: str = "", expires_at=None) -> list[InviteCode]`
  - `events.codes.lookup(code: str, now) -> InviteCode` – normalisiert (upper, ohne Leer-/Bindestriche), wirft `CodeError(reason)` mit `reason` ∈ `unknown|expired|used_up`.
  - `events.codes.consume(invite: InviteCode) -> None` – nur innerhalb der Sperre aus Task 7 aufrufen; erhöht `uses` mit `F()`-Ausdruck.
- Personalisierte Codes mit `email`: Einlösung nur mit derselben Mailadresse (case-insensitiv), sonst `CodeError("email_mismatch")` – Prüfung in `register` (Task 7).

- [ ] **Step 1: Failing tests:** `test_lookup_normalizes_input` (`"abcd-efgh 23"` findet `ABCDEFGH23`), `test_expired_code`, `test_used_up_code` (`max_uses=1`, `uses=1` → `used_up`), `test_generate_personal_forces_single_use` (`kind="personal", max_uses=5` → gespeichert `max_uses == 1`), `test_codes_avoid_ambiguous_chars` (kein `0/O/1/I` in 200 erzeugten Codes).
- [ ] **Step 2:** Tests → FAIL.
- [ ] **Step 3:** Implementieren (`secrets.choice`).
- [ ] **Step 4:** Tests → PASS.
- [ ] **Step 5:** Commit `feat(events): Einladungscodes`.

---

### Task 7: Anmeldung und Verlauf

**Files:**
- Create: `backend/registrations/models.py`, `registrations/services.py`, `registrations/tests/test_register.py`, Migration

**Interfaces:**
- Consumes: Task 4–6, `engine.allocation`.
- Produces:
  - `registrations.models.Registration`:
    `event FK CASCADE`, `quota FK PROTECT`, `invite_code FK null`, `token: str unique` (`secrets.token_urlsafe(32)`, roh gespeichert – wird für spätere Mails gebraucht), `name`, `email` (gespeichert als `strip().lower()`), `companions: int = 0`, `companion_names: TextField blank`, `answers: JSONField dict[str(question_id) → value]`, `language` ∈ de|en, `status`, `email_verified_at null`, `created_at`, `status_changed_at`.
    Property `size -> int` = `1 + companions`.
    Constraint `registrations_one_active_per_email`: `UniqueConstraint(Lower("email"), "event", condition=Q(status__in=ACTIVE))`.
  - `registrations.models.TimelineEntry(registration FK CASCADE, kind: str, actor FK user null, data: JSONField, created_at)`; `kind` ∈ `registered|verified|status_changed|cancelled_by_participant|event_cancelled|expired|note` (Notizen nutzt Plan 1b).
  - `registrations.services.RegistrationError(code: str)` mit `code` ∈ `closed|no_open_quota|full_closed|already_registered|too_many_companions|invalid_answers|code_unknown|code_expired|code_used_up|code_email_mismatch` (Task 8 ergänzt `expired|not_cancellable|not_pending`). `str(error) == code`.
  - `registrations.services.register(event: Event, *, name: str, email: str, companions: int = 0, companion_names: str = "", answers: dict, language: str, code: str | None = None, now=None) -> Registration`
    Ablauf: Validierung (Begleitungen ≤ `max_companions`, Antworten gegen `Question`s: Pflichtfragen, Optionen, Typen) → `transaction.atomic()` → `Event.objects.select_for_update().get(pk=…)` → `is_open_for_registration` → Code nachschlagen → Duplikatprüfung → `QuotaState`s aus DB bauen (`held`/`confirmed` per Aggregation über `Registration.size`) → `choose_quota` + `decide` → speichern, Code verbrauchen, `TimelineEntry(kind="registered", data={"status": …})`.
    Bei `require_email_verification=False` wird `email_verified_at = now` gesetzt.
  - `registrations.services.quota_states(event, *, lock: bool) -> list[QuotaState]` (wiederverwendet von Task 8).

- [ ] **Step 1: Failing tests** in `test_register.py`:

```python
def test_auto_quota_confirms(self):
    r = register(ev, name="A", email="a@x.de", answers={}, language="de")
    self.assertEqual(r.status, CONFIRMED)
    self.assertEqual(r.timeline.get().kind, "registered")

def test_email_duplicate_case_insensitive(self):
    register(ev, name="A", email="Anna@X.de", answers={}, language="de")
    with self.assertRaisesMessage(RegistrationError, "already_registered"):
        register(ev, name="A", email=" anna@x.de ", answers={}, language="de")

def test_new_registration_allowed_after_cancel(self):
    r = register(ev, name="A", email="a@x.de", answers={}, language="de")
    Registration.objects.filter(pk=r.pk).update(status=CANCELLED)  # cancel() kommt in Task 8
    register(ev, name="A", email="a@x.de", answers={}, language="de")

def test_companions_count_seats(self):
    ev.max_companions = 2; ev.save(); quota.seats = 3; quota.save()
    register(ev, name="A", email="a@x.de", companions=2, answers={}, language="de")
    r2 = register(ev, name="B", email="b@x.de", answers={}, language="de")
    self.assertEqual(r2.status, WAITLISTED)

def test_too_many_companions(self): ...      # code "too_many_companions"
def test_required_question_missing(self): ...  # code "invalid_answers"
def test_paused_event_is_closed(self): ...     # code "closed"

def test_code_routes_to_code_quota_and_counts_use(self):
    vip = make_quota(ev, access="code", seats=2); [c] = generate(vip, kind="shared", max_uses=2)
    r = register(ev, name="V", email="v@x.de", answers={}, language="de", code=c.code)
    self.assertEqual(r.quota, vip); c.refresh_from_db(); self.assertEqual(c.uses, 1)

def test_personal_code_requires_matching_email(self): ...  # "code_email_mismatch"
```

Und in einer eigenen `TransactionTestCase`-Klasse:

```python
def test_concurrent_last_seat(self):
    quota.seats = 1; quota.save()
    results = run_in_threads(2, lambda i: register(ev, name=f"P{i}", email=f"p{i}@x.de", answers={}, language="de"))
    self.assertEqual(sorted(r.status for r in results), [CONFIRMED, WAITLISTED])
```

`run_in_threads(n, fn)` in `common/testing.py`: startet `n` Threads mit `threading.Barrier`, schließt je Thread `connection.close()`.

- [ ] **Step 2:** Tests → FAIL.
- [ ] **Step 3:** Modelle, Migration, `register`, `quota_states`.
- [ ] **Step 4:** Tests → PASS.
- [ ] **Step 5:** Commit `feat(registrations): Anmeldung mit Sperre, Codes und Verlauf`.

---

### Task 8: Statuswechsel – bestätigen, absagen, entscheiden, nachrücken, freigeben, verfallen

**Files:**
- Modify: `backend/registrations/services.py`
- Create: `registrations/tests/test_transitions.py`

**Interfaces:**
- Consumes: Task 5, 7.
- Produces (alle in `registrations.services`, alle mit Sperre der Veranstaltung und `TimelineEntry` je Änderung):
  - `verify(registration, now=None) -> Registration` – setzt `email_verified_at` einmalig (zweiter Aufruf: unverändert, kein Verlaufseintrag); wirft `RegistrationError("expired")`, wenn Status `cancelled` mit Grund `expired`. Danach `promote(event)`, weil der Eintrag jetzt nachrücken darf.
  - `cancel(registration, *, by_participant: bool = True, now=None) -> Registration` – nur aus `ACTIVE` und `now < event.starts_at`, sonst `RegistrationError("not_cancellable")`; danach `promote(event)`.
  - `decide_pending(registration, *, accept: bool, actor) -> Registration` – nur aus `PENDING` → `CONFIRMED` bzw. `REJECTED`, sonst `RegistrationError("not_pending")`; bei Ablehnung `promote(event)`. (Nicht `decide`, um nicht mit `engine.allocation.decide` zu kollidieren.)
  - `promote(event, now=None) -> list[Registration]` – ruft `engine.promotions` mit der Warteliste sortiert nach `(created_at, id)`; nichts, wenn `promote_until_hours_before` gesetzt ist und `now > starts_at - timedelta(hours=…)`, oder Veranstaltung nicht `published`/`paused`.
  - `release_quotas(now=None) -> int` – für Kontingente mit `release_to`, `release_at ≤ now`, `released_at is None`: `free = seats - held` wird von `seats` abgezogen und `release_to.seats` hinzugefügt, `released_at = now`; danach `promote(event)`. Rückgabe: Anzahl verschobener Plätze.
  - `expire_unverified(now=None) -> int` – Anmeldungen mit Pflicht zur Bestätigung, `email_verified_at is None`, Status in `ACTIVE`, älter als `verification_hours` → `CANCELLED` mit Verlauf `expired`; danach `promote` je betroffener Veranstaltung.
  - `cancel_event(event, *, actor) -> int` – setzt `event.status = "cancelled"`, alle aktiven Anmeldungen → `CANCELLED` mit Verlauf `event_cancelled`.

- [ ] **Step 1: Failing tests:**
  - `test_verify_twice_is_noop` (zweiter Aufruf, Verlauf hat genau einen `verified`).
  - `test_verify_after_expiry_raises_expired`.
  - `test_cancel_promotes_next_waiting` (Kontingent 1 Platz, A bestätigt, B wartet, A sagt ab → B `CONFIRMED`, Verlauf von B enthält `status_changed` mit `{"from": "waitlisted", "to": "confirmed"}`).
  - `test_reject_pending_promotes_into_pending_when_review` (`acceptance="review"` → Nachrückende ist `PENDING`).
  - `test_no_promotion_after_cutoff` (`promote_until_hours_before=24`, `now = starts_at - 2h` → keine Änderung).
  - `test_release_moves_free_early_seats` (Frühbucher 5 Plätze, 2 belegt, `release_at` vergangen → Frühbucher `seats == 2`, Allgemein `+3`, zweiter Lauf verschiebt nichts).
  - `test_expire_unverified_frees_seat` (nach 25 h → `CANCELLED`, Wartender rückt nach).
  - `test_cancel_after_start_not_allowed`.
  - `test_cancel_event_cancels_all_active`.
- [ ] **Step 2:** Tests → FAIL.
- [ ] **Step 3:** Services implementieren.
- [ ] **Step 4:** Tests → PASS.
- [ ] **Step 5:** Commit `feat(registrations): Bestätigen, Absagen, Nachrücken, Freigabe, Verfall`.

---

### Task 9: Mails und Kalendereintrag

**Files:**
- Create: `backend/mailing/` (`models.py`, `send.py`, `ics.py`, `notify.py`, `templates/mailing/`, `tests/`), Migration
- Modify: `registrations/services.py` (Aufruf von `notify.on_timeline` per `transaction.on_commit`), `config/settings.py` (`EMAIL_*` aus Env, `TICKETBAR_PUBLIC_BASE_URL`, `TICKETBAR_MAIL_FROM`)

**Interfaces:**
- Produces:
  - `mailing.models.SentMail(key: str unique, recipient, subject, body_text, reply_to, attachments: JSONField list[{"filename","content","mimetype"}], created_at, sent_at null, attempts: int, last_error)` – wie `SentNotification` in kalkulierBAR.
  - `mailing.send.send_once(key: str, *, to: str, subject: str, body: str, reply_to: str, attachments: list[dict] = ()) -> SentMail` – legt den Datensatz per `get_or_create(key=…)` an; versendet nur, wenn `sent_at is None`; Fehler landen in `last_error`, `attempts += 1`, keine Exception nach außen.
  - `mailing.send.retry_pending(max_attempts: int = 5) -> int`.
  - `mailing.ics.build_ics(registration) -> str` – ein `VEVENT`: `UID = f"{event.uuid}@{host}"`, `SEQUENCE = event.ics_sequence`, `DTSTART`/`DTEND` in UTC, `SUMMARY = title`, `LOCATION = event.location_line()`, `DESCRIPTION` = Kurztext + Link „Meine Anmeldung“, `URL` = derselbe Link, `METHOD:PUBLISH`.
  - `mailing.notify.manage_url(registration) -> str` = `f"{TICKETBAR_PUBLIC_BASE_URL}/r/{token}"` (Seite entsteht in Plan 1c).
  - `mailing.notify.on_timeline(entry: TimelineEntry) -> None` – Schlüssel `f"tl:{entry.id}"`; Zuordnung Verlauf → Vorlage:

| Verlauf / Zustand | Vorlage | ICS |
|---|---|---|
| `registered`, Bestätigung nötig und nicht bestätigt | `verify` (Link zur Bestätigungsseite `…/r/<token>?verify=1`) | – |
| `registered` bzw. `verified` mit Status `confirmed` | `confirmed` | ja |
| `registered` bzw. `verified` mit Status `pending` | `pending` | – |
| `registered` bzw. `verified` mit Status `waitlisted` | `waitlisted` | – |
| `status_changed` → `confirmed` | `confirmed` | ja |
| `status_changed` → `pending` (nachgerückt bei Prüfung) | `pending` | – |
| `status_changed` → `rejected` | `rejected` | – |
| `cancelled_by_participant` | `cancelled` | – |
| `event_cancelled` | `event_cancelled` | ja (`STATUS:CANCELLED`, `SEQUENCE+1`) |
| `expired`, `note` | keine Mail | – |

  Jede Mail: Anrede mit Name, Statuszeile mit dem Statusnamen aus Spec §6.3, Datum/Ort, Link „Meine Anmeldung“, Kontaktadresse (`effective_contact_email`) und `Reply-To` = Kontaktadresse (der IMAP-Eingang kommt in Stufe 2). Sprache = `registration.language` (`translation.override`).

- [ ] **Step 1: Failing tests:**
  - `test_send_once_is_idempotent` (zweimal gleicher Schlüssel → `len(mail.outbox) == 1`).
  - `test_failed_send_is_retried_once_later` (`EMAIL_BACKEND` wirft beim ersten Mal → `SentMail.sent_at is None`, `attempts == 1`; `retry_pending()` → versendet, `len(outbox) == 1`; weiterer Lauf → kein zweiter Versand).
  - `test_register_sends_verify_mail_without_ics`.
  - `test_confirmed_mail_has_ics_with_uid_and_sequence` (ICS parsen mit `icalendar.Calendar.from_ical`, `UID` endet auf `@<host>`, `SEQUENCE == 0`, `LOCATION` = `location_line()`).
  - `test_mail_language_follows_registration` (`language="en"` → Betreff enthält englischen Text).
  - `test_mail_is_sent_only_after_commit` (Exception nach `register` innerhalb äußerer `atomic` → keine Mail).
  - `test_event_cancelled_ics_has_status_cancelled`.
- [ ] **Step 2:** Tests → FAIL.
- [ ] **Step 3:** Implementieren; Vorlagen als Text (`.txt`) mit `{% blocktranslate %}`; deutsche Übersetzungen in `django.po`, `compilemessages`.
- [ ] **Step 4:** Tests → PASS.
- [ ] **Step 5:** Commit `feat(mailing): idempotente Mails mit Kalendereintrag`.

---

### Task 10: Öffentliche API

**Files:**
- Create: `backend/registrations/api.py`, `registrations/serializers.py`, `registrations/urls.py`, `common/throttling.py`, `registrations/tests/test_api.py`
- Modify: `config/urls.py` (`path("api/public/", include("registrations.urls"))`), `config/settings.py` (Drosselraten)

**Interfaces:**
- Consumes: Task 7–9.
- Produces (alle `AllowAny`, ohne Session-Pflicht, CSRF-frei per `authentication_classes = []`, gedrosselt):

| Methode + Pfad | Zweck | Antwort |
|---|---|---|
| `GET /api/public/events/<slug>/` | Veranstaltung für die Anmeldeseite (nur `published`/`paused`, nicht gesperrt, sonst 404) | Titel, Texte, Zeit, Ort (`location_line`, `directions`, `accessibility`, `map_url`), `max_companions`, Fragen, `registration_open: bool`, je *öffentlichem* Kontingent `{name, state}` mit `state` ∈ `open|waitlist|full|not_yet|over` – keine Platzzahlen |
| `GET /api/public/codes/<code>/` | Code prüfen | `{event_slug, quota_name}` oder 404 mit `{code: "code_unknown"|…}` |
| `POST /api/public/events/<slug>/registrations/` | Anmelden | 201 `{status, email_verification_required}` – **kein Token** (der Link kommt nur per Mail); Fehler 400/409 `{code}` aus `RegistrationError` |
| `GET /api/public/registrations/<token>/` | „Meine Anmeldung“ | Status (inkl. `email_unverified: bool`), Wartelistenplatz bei `waitlisted` (1-basiert, nur berechtigte Wartende desselben Kontingents davor), Veranstaltungsdaten, Name, Begleitungen, Antworten, `can_cancel` |
| `POST /api/public/registrations/<token>/verify/` | Mail bestätigen | wie GET |
| `POST /api/public/registrations/<token>/cancel/` | Absagen | wie GET |
| `GET /api/public/registrations/<token>/calendar.ics` | Kalendereintrag | `text/calendar`, nur bei `confirmed` (sonst 404) |

  - Unbekannter Token → 404 ohne Unterscheidung.
  - Honeypot-Feld `website` im POST der Anmeldung: gefüllt → 201 mit Scheinantwort, nichts gespeichert (wie orientierBAR).
  - Drosselung `common.throttling.PublicWriteThrottle` (Env `TICKETBAR_THROTTLE_WRITE`, Default `"20/hour"` je IP) für die POSTs, `PublicReadThrottle` (`"300/hour"`) für GETs; IPs nur gehasht in Cache-Schlüsseln (kalkulierBAR-Muster `common/throttling.py`).

- [ ] **Step 1: Failing tests:**
  - `test_get_does_not_change_state` (GET auf `/registrations/<token>/` mit `?verify=1` → `email_verified_at` bleibt `None`).
  - `test_register_response_contains_no_token`.
  - `test_duplicate_returns_409_with_code`.
  - `test_honeypot_returns_201_and_saves_nothing`.
  - `test_public_event_hides_seat_numbers_and_code_quotas`.
  - `test_waitlist_position_counts_only_eligible_same_quota`.
  - `test_ics_only_when_confirmed`.
  - `test_unknown_token_404`.
  - `test_write_throttle` (Rate in Test-Settings `"2/hour"` → drittes POST 429).
- [ ] **Step 2:** Tests → FAIL.
- [ ] **Step 3:** Serializer, Views, URLs, Drosselung.
- [ ] **Step 4:** Tests → PASS.
- [ ] **Step 5:** Commit `feat(api): öffentliche Anmelde-API`.

---

### Task 11: Hintergrundlauf `tick`, Demo-Daten, Abschluss

**Files:**
- Create: `backend/common/management/commands/tick.py`, `backend/events/management/commands/seed_demo.py`, `common/tests/test_tick.py`
- Modify: `README.md` (Cron-Eintrag, Env-Variablen `EMAIL_*`, `TICKETBAR_PUBLIC_BASE_URL`, `TICKETBAR_MAIL_FROM`, Drosselraten), `.env.prod.example`, `CLAUDE.md`

**Interfaces:**
- Consumes: `release_quotas`, `expire_unverified`, `promote`, `retry_pending`.
- Produces: `python manage.py tick` – führt in dieser Reihenfolge aus: `release_quotas()`, `expire_unverified()`, `promote` für alle `published` Veranstaltungen mit Wartenden, `retry_pending()`; gibt je Schritt eine Zeile mit Anzahl aus; Exit-Code 1, wenn ein Schritt eine Exception wirft (die übrigen laufen trotzdem). Cron (README): `*/5 * * * * docker compose -f docker-compose.prod.yml exec -T app python manage.py tick`.
- `seed_demo` (nur mit `DJANGO_DEBUG=1`): Veranstalter „House of Innovation“ (`hoi`) mit `GroupGrant("*")`, ein Ort, eine Veranstaltung „Design Thinking Basics“ mit Kontingenten Frühbucher (5, `auto`, schließt in 3 Tagen, gibt an Allgemein ab), Allgemein (15, `auto_until` 10, `waitlist`), VIP (3, `code`, zwei Sammelcodes), eine Pflichtfrage „Ernährung“ (`choice`). Idempotent.

- [ ] **Step 1: Failing tests:** `test_tick_runs_all_steps_and_is_idempotent` (zweiter Lauf meldet überall 0), `test_tick_continues_after_step_error` (`release_quotas` gepatcht auf Exception → `retry_pending` läuft trotzdem, Exit-Code 1).
- [ ] **Step 2:** Tests → FAIL.
- [ ] **Step 3:** Befehle implementieren, README/CLAUDE.md/`.env.prod.example` ergänzen.
- [ ] **Step 4:** Gesamte Suite und Lint: `docker compose exec backend python manage.py test` und `docker compose exec backend sh -c "pip install -q ruff==0.14.14 && ruff check ."` → grün.
- [ ] **Step 5:** Commit `feat: tick-Befehl und Demo-Daten`; Merge Request `feature/plan-1a-kern` → `main` (der Mensch merged).

---

## Abdeckung der Spec durch Plan 1a

| Spec | Hier | Später |
|---|---|---|
| §5 Veranstalter, Rollen, Gruppenfreigabe | Task 2 | Pflege-UI, Team-Einladung per Link: 1b |
| §6.1 Veranstaltung, Begleitungen, Fragen | Task 4, 7 | Editor, Kopieren, Not-Aus-Knopf: 1b |
| §6.2 Kontingente, Annahme, Codes, Warteliste, Freigabe, Double-Opt-in | Task 4–8 | Code-Versand per Mail/Link-Kopie: 1b; „Teilnahme zusagen“: Stufe 2 |
| §6.3 Status | Task 5, 7, 10 | Anzeige: 1c; Zusage/Eingecheckt: Stufe 2 |
| §6.4 „Meine Anmeldung“, ICS | Task 9, 10 | Seiten: 1c; QR/PDF, Erinnerungen: Stufe 2 |
| §6.8 Datenschutz | Datensparsame API (kein Token in Antworten, keine Platzzahlen) | Löschfristen + Statistik-Snapshot: 1c |
| §6.10/6.11 Admin, Backend | Rollenprüfung | 1b |
| Embed | – | 1c |
