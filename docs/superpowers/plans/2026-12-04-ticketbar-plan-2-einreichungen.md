# ticketBAR Teilplan 2: Einreichung und Auswahl – Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:**
- Angemeldete reichen über „Meine Anmeldung“ Beiträge ein.
- Das Team legt eigene Sessions an, nimmt Beiträge an oder lehnt sie ab und teilt die
  Entscheidungen gesammelt per Mail mit.

**Architecture:**
- **Modelle:** `Track`, `Item` (ohne Platzierung, die folgt in Teilplan 3) und
  `Contributor` liegen in der App `program`. Die Einreichungseinstellungen sind
  Felder an `Event`.
- **Fachlogik:** Sie liegt in `program/services.py`. Die Mails entstehen wie überall
  aus Verlaufseinträgen der Anmeldung (`_add_timeline`) und gehen über
  `mailing/notify.py`.
- **APIs:**
  - Teilnehmende: `/api/public/registrations/<token>/contributions/…`
  - Team: `/api/manage/events/<pk>/items/…` und `…/tracks/…`

**Tech Stack:** Django 5.1, DRF, modeltranslation; React 18; vitest.

**Spec:** `docs/superpowers/specs/2026-12-04-ticketbar-programm-design.md`. Für diesen
Teilplan gelten:
- die Abschnitte „Datenmodell“ (Track, Item, Contributor, Event-Felder für die
  Einreichung), „Einreichung“, „Auswahl“, „Datenschutz und Löschung“ und „Mails“;
- die Festlegungen 2, 3, 5 und 9.

Teilplan 1 (Hinweisseiten) ist gemergt. Räume, Platzierung, Planer und
`contribution_scheduled` folgen in Teilplan 3/4.

## Global Constraints

- SPDX-Header in jeder neuen Datei.
- Commit-Trailer: `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Ein GET ändert nie Zustand. Einreichen, Bearbeiten, Zurückziehen, Entscheiden und
  Mitteilen laufen nur per POST oder PATCH.
- Jede Mail entsteht aus einem `TimelineEntry` der Anmeldung (`_add_timeline`),
  Schlüssel `tl:<id>`.
- Mails zu Beiträgen gehen nur an `submitted_by`, je Beitrag ein Verlaufseintrag.
  Anmeldungen mit Status `cancelled` oder `rejected` bekommen keine Beitragsmails.
- **Wer einreichen darf:**
  - Anmeldestatus `confirmed` oder `waitlisted`.
  - Mailadresse bestätigt, falls die Veranstaltung das verlangt.
  - `event.submissions_enabled`, und `now` liegt im Fenster zwischen
    `submissions_open_at` und `submissions_close_at`. Beide Grenzen sind optional.
  - Die Veranstaltung ist öffentlich und nicht gesperrt.
  - Bearbeiten und Zurückziehen nur bei Status `submitted`.
- `submission_limit` zählt alle Beiträge außer den zurückgezogenen. `null` heißt
  unbegrenzt.
- **Grenzen eines Beitrags:**
  - Titel 1–200 Zeichen, Kurzfassung höchstens 3000 Zeichen (Klartext).
  - Dauer aus `event.submission_durations`.
  - Track (optional) aus derselben Veranstaltung.
  - Höchstens 10 weitere Beitragende, Name 1–200 und Einrichtung 0–200 Zeichen.
  - Einwilligung (`consent: true`) ist Pflicht.
- **Entscheidung:**
  - `accepted` / `rejected` / zurück auf `submitted` ist änderbar, solange
    `decision_notified_at` leer ist. Danach gibt es 409 `decision_notified`.
  - Vom Team angelegte Sessions sind sofort `accepted` und haben kein `submitted_by`.
- Öffentlich erscheinen keine Beiträge. Die Teilnehmenden sehen nur ihre eigenen,
  ohne `internal_note`.
- **Löschung (`purge_event`):**
  - Nicht angenommene Punkte samt Beitragenden werden gelöscht.
  - `internal_note` wird geleert.
  - `submitted_by` und `Contributor.registration` werden geleert.
- UI: Fehler über `errorText`/`publicErrorText`, Rückfragen über `useConfirm()` bzw.
  `ConfirmDialog`, `intro` an jeder Verwaltungsseite. Deutsch in den Locales.
  Importgrenze und `check:bundle` (120 KiB gzip) einhalten.
- **Befehle:**
  - `docker compose exec backend python manage.py test`
  - `… makemigrations --check`
  - `docker compose exec backend sh -c "pip install -q ruff==0.14.14 && ruff check ."`
  - `docker compose exec frontend npx tsc -b`
  - `npm test`
  - `npm run check:dialogs`
  - `npm run check:bundle`

## Review Focus

1. Eine Einreichung kommt, nachdem die Anmeldung storniert wurde, oder nach
   Schluss des Fensters. Erwartung: 409 mit klarem Code, kein Beitrag entsteht.
2. Zwei gleichzeitige Einreichungen am Limit. Erwartung: Das Limit hält, die
   Anmeldung wird mit `select_for_update` gesperrt.
3. Ein Track oder ein Beitrag einer anderen Veranstaltung wird per ID untergeschoben,
   oder ein fremder Token zielt auf einen fremden Beitrag. Erwartung: 400 bzw. 404,
   nie Zugriff.
4. Das Team ändert eine Entscheidung, nachdem sie mitgeteilt wurde. Erwartung: 409
   `decision_notified`. „Mitteilen“ zweimal hintereinander verschickt nichts doppelt.
5. Die Teilnehmerdaten werden gelöscht. Erwartung: Nicht angenommene Beiträge sind
   weg, angenommene bleiben ohne Anmeldungsbezug und ohne interne Notiz.

---

### Task 1: Modelle `Track`, `Item`, `Contributor` und Event-Felder

**Files:**
- Modify:
  - `backend/program/models.py` und `backend/program/translation.py`
  - `backend/events/models.py` (Felder)
  - `backend/registrations/models.py` (`TimelineEntry.Kind`)
- Create: Migrationen in `program`, `events` und `registrations` (per `makemigrations`).
- Test: `backend/program/tests.py`

**Interfaces:**
- Produces:
  - **`Track`:**
    - `event` (FK, `CASCADE`, `related_name="tracks"`), `name` (200, übersetzt),
      `position`.
    - `color`: `CharField(20)`, Werte aus
      `TRACK_COLORS = ("red", "blue", "green", "amber", "violet", "teal", "slate", "pink")`,
      Vorgabe `"blue"`.
    - `Meta.ordering = ["position", "id"]`.
  - **`Item`:**
    - `event` (FK, `CASCADE`, `related_name="items"`).
    - `kind`: `Item.Kind` mit `SESSION="session"` und `BREAK="break"`, Vorgabe
      `session`.
    - `title` (200, übersetzt), `abstract` (`TextField(blank=True)`, übersetzt,
      höchstens 3000 Zeichen, Prüfung im Serializer bzw. Service),
      `duration_minutes` (`PositiveIntegerField`).
    - `track` (FK `Track`, `SET_NULL`, null).
    - `status`: `Item.Status` mit `SUBMITTED`, `ACCEPTED`, `REJECTED`, `WITHDRAWN`,
      Vorgabe `accepted`.
    - `submitted_by` (FK `registrations.Registration`, `SET_NULL`, null,
      `related_name="contributions"`).
    - `consent_at` (null), `decided_at` (null), `decision_notified_at` (null),
      `internal_note` (`TextField(blank=True)`).
    - `created_at`, `updated_at`.
    - `Meta.ordering = ["id"]`.
  - **`Contributor`:**
    - `item` (FK, `CASCADE`, `related_name="contributors"`), `position`,
      `name` (200), `affiliation` (200, blank).
    - `registration` (FK, `SET_NULL`, null).
    - `Meta.ordering = ["position", "id"]`.
  - **`Event`:**
    - `submissions_enabled` (bool, `False`).
    - `submissions_open_at` und `submissions_close_at` (beide null).
    - `submission_durations` (`JSONField(default=list)`, Liste positiver ganzer
      Minuten).
    - `submission_limit` (`PositiveIntegerField(null)`).
    - `submission_hint` (Text, blank, übersetzt; in `events/translation.py`
      ergänzen).
  - **`TimelineEntry.Kind`:**
    - `CONTRIBUTION_SUBMITTED = "contribution_submitted"`
    - `CONTRIBUTION_ACCEPTED = "contribution_accepted"`
    - `CONTRIBUTION_REJECTED = "contribution_rejected"`
    - Labels: „Beitrag eingereicht“, „Beitrag angenommen“, „Beitrag abgelehnt“
      (gettext_lazy, Englisch als Key).

- [ ] **Step 1: Tests in `program/tests.py`** (Klasse `ProgramModelTests`)
  - `test_item_defaults_accepted_session`
  - `test_registration_delete_keeps_item_and_contributor`: Danach sind
    `submitted_by` und `Contributor.registration` gleich None.
  - `test_track_delete_clears_item_track`
  - `test_event_submission_defaults`: `False`, `[]`, None.
- [ ] **Step 2: Fehlschlag sehen** (`docker compose exec backend python manage.py test program`).
- [ ] **Step 3: Modelle, Übersetzungen und Migrationen anlegen.**
- [ ] **Step 4:** `docker compose exec backend python manage.py test program registrations events` ist grün, `makemigrations --check` meldet keine Änderungen.
- [ ] **Step 5: Commit** `feat(program): Modelle für Beiträge und Tracks`

---

### Task 2: Einreichungs-Service

**Files:**
- Create: `backend/program/services.py`, `backend/program/test_services.py` (Django findet `test*.py` im App-Verzeichnis; `tests.py` bleibt)

**Interfaces:**
- Consumes: Modelle (Task 1); `registrations.services.RegistrationError`,
  `_add_timeline`; `registrations.serializers.has_confirmed_seat` gilt hier nicht,
  weil auch die Warteliste darf (siehe unten).
- Produces (alle mit `now=None`):
  - `may_submit(registration, now=None) -> str | None` liefert None oder den ersten
    zutreffenden Code. Reihenfolge:
    1. `submissions_closed`: deaktiviert, außerhalb des Fensters, Veranstaltung
       nicht öffentlich oder gesperrt.
    2. `not_eligible`: Status nicht `confirmed`/`waitlisted` oder Mailadresse
       unbestätigt, obwohl verlangt.
    3. `submission_limit`: Limit erreicht.
  - `submit(registration, data: dict, now=None) -> Item`
    - `data` enthält `title`, `abstract`, `duration_minutes`, `track` (ID oder
      None), `contributors` (Liste von `{name, affiliation}`) und `consent`.
    - Ablauf in `transaction.atomic()` mit `select_for_update` auf die Anmeldung:
      `may_submit` prüfen, dann validieren.
    - Erzeugt ein `Item` mit `status=submitted`, `consent_at=now`,
      `submitted_by=registration` und `title_<lang der Anmeldung>`. Der Titel steht
      in der Sprache der Anmeldung; das andere Feld bleibt leer und fällt auf diese
      Sprache zurück.
    - Contributor 0 ist die einreichende Person: `registration.name`, Einrichtung
      aus `data["affiliation"]` (optional), `registration=registration`. Danach
      folgen die weiteren Beitragenden.
    - Legt `_add_timeline(registration, CONTRIBUTION_SUBMITTED, {"item": item.id, "title": item.title}, now)` an.
  - `update_submission(registration, item_id, data, now=None) -> Item`
    - Nur eigene Beiträge mit Status `submitted`, sonst 409 `not_editable`.
    - Unbekannte oder fremde IDs ergeben `RegistrationError("not_found")`.
    - Es gilt dieselbe Validierung, aber das Limit wird nicht geprüft.
    - Das Einreichungsfenster muss offen sein (`submissions_closed`).
    - Ersetzt die weiteren Beitragenden.
  - `withdraw(registration, item_id, now=None) -> Item`
    - Gilt nur für eigene Beiträge mit Status `submitted` und setzt `withdrawn`.
    - Ist das Fenster schon zu, ist das Zurückziehen trotzdem erlaubt, solange
      die Anmeldung aktiv ist.
  - **Validierungsfehler:** `RegistrationError("invalid", fields={feld: [code]})` mit
    den Codes `required`, `max_length`, `invalid`, `consent_required` und
    `too_many`.

- [ ] **Step 1: Tests** (`ProgramSubmitTests`)
  - Einreichen:
    - `test_confirmed_can_submit_and_timeline_entry_written` (auch der
      Contributor 0 wird geprüft).
    - `test_waitlisted_can_submit`.
    - `test_cancelled_rejected_pending_cannot_submit` (Code `not_eligible`).
    - `test_unverified_cannot_submit_when_required`.
  - Fenster:
    - `test_closed_when_disabled_before_open_after_close`.
    - `test_closed_when_event_locked`.
  - Limit:
    - `test_limit_counts_all_but_withdrawn`.
    - `test_limit_holds_under_lock`: Zweimal einreichen bei Limit 1 liefert beim
      zweiten Mal den Code `submission_limit`. Mit `select_for_update` in einer
      `TransactionTestCase`, oder es reicht, wenn der Lock im Code nachweisbar ist
      und der Test sequenziell läuft.
  - Eingaben:
    - `test_duration_must_be_in_event_durations`.
    - `test_foreign_track_rejected`.
    - `test_consent_required`.
    - `test_too_many_contributors`.
    - `test_title_and_abstract_limits`.
  - Bearbeiten und Zurückziehen:
    - `test_update_only_own_submitted`: Bei fremder ID kommt `not_found`, bei
      Status `accepted` kommt `not_editable`.
    - `test_withdraw_sets_withdrawn_and_frees_limit`.
- [ ] **Step 2: Fehlschlag sehen.**
- [ ] **Step 3: Umsetzen.**
- [ ] **Step 4:** `docker compose exec backend python manage.py test program` ist grün, ruff sauber.
- [ ] **Step 5: Commit** `feat(program): Beiträge einreichen, bearbeiten, zurückziehen`

---

### Task 3: Öffentliche API für Einreichungen

**Files:**
- Modify:
  - `backend/program/public.py`
  - `backend/registrations/urls.py`
  - `backend/registrations/serializers.py` (`my_registration`)
  - `backend/registrations/api.py` (`CONFLICT_CODES` um `submissions_closed`,
    `not_eligible`, `submission_limit` und `not_editable` ergänzen)
- Test: `backend/program/test_public_contributions.py`

**Interfaces:**
- Consumes: Service (Task 2).
- Produces:
  - **`my_registration` bekommt `"submissions"`:**
    - Ist `event.submissions_enabled` falsch und es gibt keine eigenen Beiträge,
      ist der Wert `None`.
    - Sonst ein Objekt mit:
      - `open` (bool, `may_submit is None`) und `reason` (Code oder None).
      - `limit` und `remaining` (beide int oder None).
      - `durations` (int[]), `hint` (string).
      - `tracks` (`[{id, name}]`).
      - `items`: Liste von `{id, title, abstract, duration_minutes, track, status, contributors: [{name, affiliation}], can_edit}`.
        - Der erste Contributor ist die einreichende Person; ihre Einrichtung steht
          ebenfalls dort.
        - `can_edit` ist wahr bei Status `submitted` und offenem Fenster.
        - Zurückziehen geht bei `submitted` immer (`can_withdraw`).
  - **Endpunkte** (Antwort jeweils `my_registration` wie bei `AnswerView`, Fehler
    über `error_response`):
    - `POST /api/public/registrations/<token>/contributions/` liefert 201.
    - `PATCH /api/public/registrations/<token>/contributions/<id>/` liefert 200.
    - `POST /api/public/registrations/<token>/contributions/<id>/withdraw/` liefert
      200.
  - `invalid` bringt `fields` mit: `{"code":"invalid","fields":{…}}` mit Status 400.
    `error_response` wird dafür erweitert, sodass `exc.fields` mitkommt, wenn gesetzt.

- [ ] **Step 1: Tests**
  - Grundfälle:
    - `test_my_registration_without_submissions_is_none`.
    - `test_my_registration_lists_own_items_without_internal_note`: `internal_note`
      und `decision_notified_at` fehlen im JSON.
    - `test_post_creates_item_201`.
  - Fehler:
    - `test_invalid_returns_fields_400`.
    - `test_closed_returns_409_code`.
    - `test_foreign_token_cannot_patch_or_withdraw_other_item_404`.
    - `test_withdraw_200`.
  - `test_get_does_not_change_state`.
- [ ] **Step 2: Fehlschlag sehen.**
- [ ] **Step 3: Umsetzen.** Die Views liegen in `program/public.py` und erben von
  `_RegistrationView`.
- [ ] **Step 4:** `docker compose exec backend python manage.py test` ist komplett grün.
- [ ] **Step 5: Commit** `feat(program): Einreichungs-API für Teilnehmende`

---

### Task 4: Mails zu Beiträgen

**Files:**
- Modify:
  - `backend/mailing/notify.py`
  - `backend/mailing/compose.py`
  - `backend/mailing/management/commands/mail_samples.py`
  - `backend/locale/de/LC_MESSAGES/django.po` (und `.mo` mit
    `compilemessages -l de`)
- Test: `backend/mailing/tests/test_compose.py` (oder eine neue
  `test_contribution_mails.py`)

**Interfaces:**
- Consumes: die Verlaufsarten aus Task 1, `entry.data`:
  - `{"item": id, "title": str}`
  - bei Entscheidungen zusätzlich `"note": str` (Begleittext, optional)
- Produces:
  - **Templates** `contribution_submitted`, `contribution_accepted` und
    `contribution_rejected`. `choose_template` liefert sie nur, wenn der Status der
    Anmeldung in `ACTIVE` ist.
  - **Betreffzeilen:**

    | Englisch (Key) | Deutsch |
    |---|---|
    | `Contribution received: %(title)s` | „Beitrag eingegangen: %(title)s“ |
    | `Contribution accepted: %(title)s` | „Beitrag angenommen: %(title)s“ |
    | `Contribution not accepted: %(title)s` | „Beitrag nicht angenommen: %(title)s“ |

    `%(title)s` ist der Titel der Veranstaltung.
  - **Inhalt** (Bausteine wie bisher, ohne Ticketkarte):
    - Die Einleitung nennt den Beitragstitel in Anführungszeichen:
      - *submitted:* „vielen Dank für Ihren Beitrag „…“. Wir melden uns, sobald
        entschieden ist. Bis dahin können Sie ihn unter „Meine Anmeldung“
        bearbeiten oder zurückziehen.“
      - *accepted:* „wir freuen uns: Ihr Beitrag „…“ ist angenommen. Zeit und Raum
        erfahren Sie, sobald das Programm steht.“
      - *rejected:* „leider konnten wir Ihren Beitrag „…“ nicht annehmen.“
    - Gibt es einen Begleittext, folgt er als Abschnitt „Hinweis des Teams“; er
      wird maskiert wie Mitteilungen.
    - Zum Schluss kommt `my_registration_section(c, short=True)`.
  - Die Texte stehen englisch als msgid in `compose.py`; die deutschen Übersetzungen
    sind wörtlich wie oben.
  - `mail_samples` ergänzt alle drei.

- [ ] **Step 1: Tests**
  - Je Art: Der Text enthält den Beitragstitel und den Link auf „Meine Anmeldung“,
    und Text und HTML haben dieselben Links.
  - `test_note_is_escaped_in_html`.
  - `test_no_mail_when_registration_cancelled`.
  - `test_subjects`.
- [ ] **Step 2: Fehlschlag sehen.**
- [ ] **Step 3: Umsetzen.**
- [ ] **Step 4:** `docker compose exec backend python manage.py test mailing program` und `msgfmt --check` sind grün.
- [ ] **Step 5: Commit** `feat(mailing): Mails zu Beiträgen`

---

### Task 5: Verwaltungs-API: Tracks, Einstellungen, Kopieren

**Files:**
- Create: `backend/manage/serializers/program.py`, `backend/manage/views/program.py`,
  `backend/manage/tests/test_program.py`
- Modify:
  - `backend/manage/urls.py`
  - `backend/manage/serializers/events.py` (`EventSerializer`-Felder)
  - `backend/registrations/services.py` (`EVENT_COPY_FIELDS` und `copy_event`)

**Interfaces:**
- Produces:
  - **Tracks:**
    - `GET/POST /api/manage/events/<pk>/tracks/` (Objekt
      `{id, name_de, name_en, color, position}`, `name_de` Pflicht).
    - `PATCH/DELETE …/tracks/<tid>/`, `POST …/tracks/order/` mit `{"ids": […]}`
      (wie bei den Seiten).
    - Eine unbekannte Farbe ergibt 400 `invalid` auf `color`.
  - **`EventSerializer`** bekommt `submissions_enabled`, `submissions_open_at`,
    `submissions_close_at`, `submission_durations`, `submission_limit` und
    `submission_hint_de/_en`.
    - Gültige Dauern: 1 bis 10 eindeutige ganze Zahlen zwischen 5 und 480, sortiert
      gespeichert.
    - Ist `submissions_enabled` gesetzt, braucht es mindestens eine Dauer, sonst 400
      `required` auf `submission_durations`.
    - Liegt `close` vor `open`, kommt 400 `invalid` auf `submissions_close_at`.
  - **`copy_event`** kopiert die Einreichungseinstellungen
    (`EVENT_COPY_FIELDS` ergänzen) und die Tracks. Beiträge werden nicht kopiert.
- [ ] **Step 1: Tests**
  - Tracks: Anlegen, Sortieren, unbekannte Farbe, Rechte wie bei den Seiten
    (Außenstehende bekommen 404, wer nur lesen darf, kann nicht schreiben).
  - Event-PATCH: Einstellungen setzen, Validierung der Dauern, Fenster verdreht.
  - `test_copy_event_copies_tracks_and_submission_settings_not_items`.
- [ ] **Step 2–4:** Fehlschlag sehen, umsetzen, grün mit `manage registrations program`.
- [ ] **Step 5: Commit** `feat(manage): Tracks und Einreichungseinstellungen`

---

### Task 6: Verwaltungs-API: Beiträge, Entscheidung, Mitteilen, Export

**Files:**
- Modify:
  - `backend/manage/serializers/program.py` und `backend/manage/views/program.py`
  - `backend/manage/urls.py`
  - `backend/program/services.py` (Team-Funktionen)
- Test: `backend/manage/tests/test_program.py`

**Interfaces:**
- Produces in `program/services.py`:
  - `decide(item, decision: str, *, actor, now=None) -> Item`
    - `decision` ist `accepted`, `rejected` oder `submitted` (zurücknehmen).
    - Nur für eingereichte Beiträge (`submitted_by` gesetzt).
    - Ist die Entscheidung schon mitgeteilt, gibt es
      `RegistrationError("decision_notified")`.
    - `withdrawn` lässt sich nicht entscheiden: `RegistrationError("not_editable")`.
    - Setzt `decided_at`.
  - `notify_decisions(event, *, note_by_lang: dict[str, str], actor, now=None) -> int`
    - Gilt für alle Beiträge der Veranstaltung mit Status `accepted` oder
      `rejected`, gesetztem `submitted_by` und leerem `decision_notified_at`.
    - Ablauf in `transaction.atomic()` mit `select_for_update` auf diese Beiträge.
    - Schreibt je Beitrag `_add_timeline(...)` (Art je nach Status) mit
      `data={"item", "title", "note": note_by_lang.get(registration.language, "")}`
      und setzt `decision_notified_at=now`.
    - Liefert die Anzahl. Ein zweiter Aufruf liefert 0.
- Produces als API:
  - `GET /api/manage/events/<pk>/items/?status=&track=&kind=` liefert
    `{"items": [...], "pending_notifications": int}`.
    - Ein Item enthält alle Felder inklusive `internal_note`, dazu `contributors`
      (mit `registration`-ID oder null), `submitted_by` als
      `{id, name, email, status}` oder null und `decision_notified_at`.
  - `POST …/items/` legt eine Session des Teams an: `status=accepted`, `kind` wählbar
    (`session`/`break`), Titel zweisprachig, Kurzfassung, Dauer (1–600), Track,
    Beitragende frei.
  - `PATCH …/items/<iid>/` ändert Titel, Kurzfassung, Dauer, Track, Beitragende und
    `internal_note`. Das geht auch bei Einreichungen, denn das Team darf korrigieren.
  - `DELETE …/items/<iid>/` ist nur für Punkte ohne `submitted_by` erlaubt, sonst
    409 `item_is_submission`.
  - `POST …/items/<iid>/decide/` mit `{"decision": "accepted"|"rejected"|"submitted"}`.
  - `POST …/items/notify/` mit `{"note_de": "", "note_en": ""}` liefert
    `{"sent": n}`. Rechte wie beim Versand von Mitteilungen: `get_writable_event`, wie in
    `MessageListView.post`.
  - `GET …/items/export.csv` liefert diese Spalten: ID, Art, Status, Titel, Track,
    Dauer, Beitragende („Name (Einrichtung); …“), Einreichende Person, E-Mail,
    Kurzfassung. Gebaut wird es mit `manage.exports.to_csv`.
- [ ] **Step 1: Tests**
  - Liste und Filter, `pending_notifications`.
  - Team-Session anlegen, Löschen einer Einreichung ergibt 409.
  - Entscheidung:
    - `test_decide_and_undo_before_notify`
    - `test_decide_after_notify_409`
  - Mitteilen:
    - `test_notify_writes_one_timeline_entry_per_item_and_is_idempotent`
    - `test_notify_uses_note_in_registration_language`
  - Rechte:
    - `test_read_only_member_cannot_notify`
    - `test_foreign_event_item_404`
  - Export: Kopfzeile und Zeile.
- [ ] **Step 2–4:** Fehlschlag sehen, umsetzen, `docker compose exec backend python manage.py test` grün.
- [ ] **Step 5: Commit** `feat(manage): Beiträge auswählen und Entscheidungen mitteilen`

---

### Task 7: Löschung der Teilnehmerdaten

**Files:**
- Modify: `backend/registrations/retention.py` (`purge_event`)
- Test: `backend/registrations/tests/test_retention.py`

- [ ] **Step 1: Test** `test_purge_removes_unaccepted_items_and_clears_links`
  - Ausgangslage: eingereichte, abgelehnte, zurückgezogene und angenommene Punkte,
    dazu eine Team-Session mit Notiz.
  - Danach existieren nur noch die angenommenen Punkte.
  - `internal_note` ist überall leer, `submitted_by` ist None, alle
    `Contributor.registration` sind None.
  - Die Namen der angenommenen Beitragenden bleiben erhalten.
- [ ] **Step 2–4:** Fehlschlag sehen. In `purge_event` die Löschung **vor** dem Löschen
  der Registrations ergänzen. Danach `registrations program` grün.
- [ ] **Step 5: Commit** `feat(registrations): Beiträge bei der Datenlöschung bereinigen`

---

### Task 8: Verwaltungsoberfläche

**Files:**
- Create:
  - `frontend/src/pages/events/EventContributions.tsx`
  - `frontend/src/lib/contributions.ts` und `contributions.test.ts`
- Modify:
  - `frontend/src/api/manage.ts` und `frontend/src/api/types.ts`
  - `frontend/src/main.tsx` (Route `beitraege`)
  - `frontend/src/pages/events/EventEditor.tsx` (Tab „Contributions“ nach „Pages“)
  - `frontend/src/pages/events/EventSettings.tsx` (Karte „Contributions“)
  - `frontend/src/lib/errors.ts`
  - `frontend/src/locales/de/translation.json`
  - `frontend/src/lib/eventForms.ts`, falls die Einstellungen dort ihre Form haben

**Interfaces:**
- Consumes: APIs aus Task 5 und 6.
- Produces in `lib/contributions.ts`:
  - `parseDurations(text: string): number[] | null`: „20, 45, 90“ wird zu
    `[20, 45, 90]`; ungültig, leer oder außerhalb von 5–480 ergibt `null`.
  - `formatContributors(list): string`: „A (X); B“.
  - `statusLabelKey(status): string`: i18n-Keys „Submitted“, „Accepted“,
    „Not accepted“, „Withdrawn“.

- [ ] **Step 1: Tests in `contributions.test.ts`**

```ts
expect(parseDurations("20, 45,90")).toEqual([20, 45, 90]);
expect(parseDurations("90, 20, 20")).toEqual([20, 90]);
expect(parseDurations("")).toBeNull();
expect(parseDurations("3")).toBeNull();
expect(parseDurations("abc")).toBeNull();
expect(formatContributors([{ name: "A", affiliation: "X" }, { name: "B", affiliation: "" }])).toBe("A (X); B");
```

- [ ] **Step 2: Fehlschlag sehen.**
- [ ] **Step 3: Umsetzen**
  - **Seite „Beiträge“:**
    - Intro: „Eingereichte Beiträge und eigene Sessions. Entscheidungen werden erst
      mitgeteilt, wenn Sie ‚Entscheidungen mitteilen‘ wählen.“
    - Filter nach Status und Track. Die Liste zeigt Titel, Beitragende, Track,
      Dauer und Status.
    - Detaildialog: Kurzfassung, Einreichende Person mit Status der Anmeldung,
      interne Notiz, Knöpfe „Annehmen“, „Ablehnen“ und „Zurücksetzen“. Ist die
      Entscheidung schon mitgeteilt, sind die Knöpfe gesperrt und es steht ein
      Hinweis da.
  - **Knopf „Entscheidungen mitteilen (n)“:**
    - Er ist nur sichtbar, wenn n > 0 ist und nicht `readOnly` gilt.
    - Er öffnet einen Dialog mit einem optionalen zweisprachigen Begleittext
      (TranslatableField, multiline) und einer `useConfirm`-Rückfrage („n Mails
      werden verschickt.“).
  - **Weitere Knöpfe:** „Session anlegen“ (Dialog wie Detail, Art Session oder
    Pause) und „Export (CSV)“ über `saveFile`.
  - **Abschnitt „Tracks“** auf derselben Seite: Liste mit Farbe, Anlegen,
    Bearbeiten, Sortieren mit Pfeilen, Löschen mit Rückfrage.
  - **Einstellungen:** Karte „Beiträge einreichen“ mit Häkchen, Fenster (zwei
    Datumsfelder wie das Anmeldefenster), Dauern als Textfeld „20, 45, 90“ mit
    `parseDurations`, Limit und Hinweistext (TranslatableField).
- [ ] **Step 4:** `tsc -b`, `npm test` und `check:dialogs` sind grün.
- [ ] **Step 5: Commit** `feat(frontend): Beiträge verwalten`

---

### Task 9: Einreichen unter „Meine Anmeldung“

**Files:**
- Create:
  - `frontend/src/public/components/ContributionForm.tsx`
  - `frontend/src/public/components/ContributionList.tsx`
  - `frontend/src/public/lib/contribution.ts` und `contribution.test.ts`
- Modify:
  - `frontend/src/public/api.ts`
  - `frontend/src/public/pages/MyRegistration.tsx`
  - `frontend/src/public/lib/errors.ts` (Codes `submissions_closed`,
    `not_eligible`, `submission_limit`, `not_editable`)
  - `frontend/src/public/locales/de.json`

**Interfaces:**
- Consumes: `my_registration.submissions` und die Endpunkte aus Task 3.
- Produces:
  - `public/api.ts`:
    - `submitContribution(token, body, lang)`
    - `updateContribution(token, id, body, lang)`
    - `withdrawContribution(token, id, lang)`
  - `public/lib/contribution.ts`:
    - `emptyContribution(durations: number[]): ContributionDraft`: erste Dauer
      vorausgewählt, `consent: false`, keine weiteren Beitragenden.
    - `draftErrors(d: ContributionDraft): Record<string, string>` als
      Client-Vorprüfung: Titel, Dauer, Einwilligung; Beitragende ohne Namen ergeben
      `required`.
    - `toPayload(d): object`: leere Zeilen weiterer Beitragender entfernen.
- [ ] **Step 1: Tests in `contribution.test.ts`**
  - `emptyContribution([45, 20])` wählt 45 vor.
  - `draftErrors` meldet `consent_required` ohne Häkchen.
  - `toPayload` entfernt leere Zeilen.
- [ ] **Step 2: Fehlschlag sehen.**
- [ ] **Step 3: Umsetzen**
  - **Abschnitt „Ihre Beiträge“** (nach „Informationen für Teilnehmende“), sichtbar
    wenn `submissions` nicht null ist:
    - der Hinweistext;
    - die Liste der eigenen Beiträge mit Status, „Bearbeiten“ und „Zurückziehen“
      (mit `ConfirmDialog`);
    - der Knopf „Beitrag einreichen“, solange `open` gilt;
    - der Hinweis „Noch n möglich“, wenn ein Limit gesetzt ist;
    - bei `open = false` der passende Text zu `reason`.
  - **Formular:**
    - Titel, Kurzfassung mit Zeichenzähler 3000, Dauer als Radiogruppe, Track
      (Auswahl, nur wenn es Tracks gibt), eigene Einrichtung.
    - Weitere Beitragende: Zeilen mit Name und Einrichtung, „Weitere Person
      hinzufügen“ bis 10.
    - Häkchen zur Einwilligung mit dem Wortlaut aus dem Spec: „Name und Einrichtung
      aller Beitragenden dürfen im öffentlichen Programm erscheinen; ich habe die
      Zustimmung der weiteren Beitragenden.“
    - Serverfehler je Feld werden angezeigt.
  - Doppeltes Absenden verhindert `submitGuard`.
- [ ] **Step 4:** `tsc -b`, `npm test`, `check:bundle` (Größe im Commit notieren) und `imports.test.ts` sind grün.
- [ ] **Step 5: Sichtprüfung im Browser** an einer bestätigten Anmeldung (Testdaten
  per `manage.py shell`, nicht committen): einreichen, bearbeiten, zurückziehen, das
  Limit erreichen und die Mail in Mailpit ansehen.
- [ ] **Step 6: Commit** `feat(public): Beiträge einreichen`

---

### Task 10: Dokumentation

**Files:**
- Modify: `website/anleitung/` (neues Kapitel `beitraege.md`, Nav-Eintrag nach
  „Hinweisseiten“), `website/anleitung/meine-anmeldung.md` (Abschnitt „Beiträge
  einreichen“), `CLAUDE.md` (Eintrag `program`: „Hinweisseiten, Beiträge“).
- [ ] **Step 1:** Das Kapitel beschreibt nur Gebautes:
  - Einstellungen;
  - Ablauf einreichen, entscheiden, mitteilen;
  - Session des Teams;
  - Tracks;
  - Export;
  - was bei der Datenlöschung mit Beiträgen passiert.
- [ ] **Step 2:** `docker run --rm -v "$PWD:/repo" -w /repo python:3.12-slim sh -c "pip install -q -r website/requirements.txt && mkdocs build --strict -f website/mkdocs.yml"` aus dem Repo-Wurzelverzeichnis läuft fehlerfrei.
- [ ] **Step 3: Commit** `docs: Beiträge einreichen und auswählen`
