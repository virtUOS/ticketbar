# ticketBAR Teilplan 3: Planer und Vorschlag – Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:**
- Das Team plant angenommene Sessions und Pausen in einem Zeitplan je Tag mit Räumen
  als Spalten.
- Verschieben geht per Drag-and-Drop, per Tastatur und per Dialog.
- Konflikte erscheinen als Warnungen, verhindern aber nichts.
- Ein Vorschlag füllt die Lücken.
- Das Team veröffentlicht das Programm und informiert die Vortragenden über ihre Zeiten.

**Architecture:**
- **Daten:** Die App `program` bekommt `Room` und die Platzierungsfelder an `Item`. An
  `Event` kommen der Takt und der Schalter für die Veröffentlichung.
- **Fachlogik:** Zwei reine Funktionen in `program/engine/` ohne Django-Import:
  `conflicts.check` liefert die Warnungen, `suggest.suggest` den Vorschlag.
  `program/planning.py` übersetzt zwischen Modellen und Engine und speichert unter
  Sperre (Veranstaltung, dann Punkt).
- **API:** Die Verwaltungs-API liefert den ganzen Plan mitsamt Warnungen in einer
  Antwort. Jeder Zug antwortet mit dem neuen Plan.
- **Frontend:** Der Reiter „Programm“ in der Verwaltung, mit `@dnd-kit/core`. Er kommt
  nur in das Verwaltungsbundle.

**Tech Stack:** Django 5.2, DRF 3.18, modeltranslation; React 18, `@dnd-kit/core`;
vitest.

**Spec:** `docs/superpowers/specs/2026-12-04-ticketbar-programm-design.md`. Für diesen
Teilplan gelten:
- im Datenmodell `Room`, die Platzierung an `Item`, `program_snap_minutes` und
  `program_published`;
- die Abschnitte „Planung (Team)“, aus „Öffentliches Programm“ die Markierung
  „geändert“ (nur das Setzen von `changed_at`) und „Vortragende informieren“, sowie
  „Rechte“ und „Mails“ (`contribution_scheduled`);
- die Festlegungen 4, 5, 6, 7 und 8.

Teilplan 1 (Seiten) und Teilplan 2 (Einreichungen) sind gemergt (main `4fbac47`).
Teilplan 4 bringt die öffentliche Programmansicht, die Einbettung und die Anzeige von
Tag, Uhrzeit und Raum unter „Meine Anmeldung“.

## Abweichung von der Spezifikation (Entscheidung beim Planen)

**`Item.date` statt Fremdschlüssel auf `EventDay`.**
- Der Grund: `events.schedule.set_days` löscht bei jeder Änderung der Tage alle
  `EventDay`-Zeilen und legt sie neu an. Ein Fremdschlüssel mit `SET_NULL` würde schon
  bei einer reinen Zeitänderung jede Platzierung verlieren. Das widerspricht
  Festlegung 7.
- Die Lösung: Der Punkt speichert das Datum (`DateField`). Ein Tag gilt als
  weggefallen, wenn sein Datum nicht mehr unter den Tagen der Veranstaltung ist.
  `set_days` entfernt dann die Platzierung genau dieser Punkte (Task 1).
- **Veranstaltungen ohne `EventDay`-Zeilen** (ältere, eintägige) bekommen einen
  einzigen Plantag aus `starts_at`/`ends_at` in Ortszeit, über
  `events.schedule.event_day_bounds`.

## Global Constraints

- SPDX-Header in jeder neuen Datei.
- Commit-Trailer: `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Ein GET ändert nie Zustand. Der Vorschlag wird per GET berechnet, aber nur per POST
  übernommen.
- **Sperren:** Platzentscheidungen und Planänderungen laufen in
  `transaction.atomic()`. Die Reihenfolge ist `lock_event(event.pk)`, dann
  `select_for_update()` auf die Punkte.
- **Version:**
  - Jede Änderung an Platzierung, Dauer, Titel oder Status eines Punkts erhöht
    `Item.version` um 1.
  - Ein Zug mit veralteter `version` ergibt 409 `{"code": "stale"}` und speichert
    nichts.
  - „Übernehmen“ des Vorschlags scheitert als Ganzes, wenn auch nur ein Punkt
    veraltet ist.
- **Platzierung:**
  - Eingeplant ist ein Punkt, wenn `date` und `start_time` gesetzt sind und dazu
    `room` oder `plenary`, nie beides.
  - Pausen sind immer `plenary=True`.
  - Nur `status="accepted"` darf eingeplant werden.
  - `date` muss ein Plantag der Veranstaltung sein.
  - `start_time` liegt im Takt (`(h*60+m) % program_snap_minutes == 0`, ab
    Mitternacht, Ortszeit Europe/Berlin), ohne Sekunden.
  - Außerhalb des Tages ist erlaubt; das ergibt Warnung 4, keinen Fehler.
- **Takt:** `program_snap_minutes` ∈ {5, 10, 15}, Vorgabe 15. Eine Änderung des
  Takts lässt bestehende Zeiten unverändert.
- **Warnungen** (Codes, genau diese Schreibweise):
  1. `person_overlap`
  2. `room_overlap`
  3. `break_overlap`
  4. `outside_day`
  5. `registration_ended`
  Sie blockieren nie.
- **Beendete Anmeldung** heißt Status `cancelled` oder `rejected`.
- **`changed_at`:**
  - Wird nur bei `event.program_published` gesetzt, und zwar wenn sich bei einem
    Punkt `date`, `start_time`, `room`, `plenary`, `duration_minutes` oder ein Titel
    ändert, oder wenn er ein- oder ausgeplant wird.
  - Kurzfassung, Track und Beitragende setzen es nicht.
  - Das Veröffentlichen selbst setzt es nicht.
- **Vortragende informieren:**
  - Gezählt werden Punkte mit `status="accepted"`, die eingeplant sind, deren
    `submitted_by` gesetzt ist und den Status `confirmed` oder `waitlisted` hat, und
    deren `placement_key(item) != item.notified_placement`.
  - Je Punkt entstehen ein Verlaufseintrag `contribution_scheduled` und damit eine
    Mail an `submitted_by`.
- **Löschung (`purge_event`):** setzt zusätzlich `notified_placement=None`.
- **UI:**
  - Fehler über `errorText`, Rückfragen über `useConfirm()`, `intro` am
    `PageHeader`.
  - Deutsche Texte in `src/locales/de/translation.json`.
  - `@dnd-kit` nie im öffentlichen Bundle: Die Importgrenze gilt,
    `npm run build && npm run check:bundle` muss grün bleiben.
- **Befehle:**
  - `docker compose exec backend python manage.py test`
  - `docker compose exec backend python manage.py makemigrations --check`
  - `docker compose exec backend sh -c "pip install -q ruff==0.14.14 && ruff check ."`
  - `docker compose exec frontend npx tsc -b`
  - `docker compose exec frontend npm test`
  - `docker compose exec frontend npm run check:dialogs`
  - `docker compose exec frontend sh -c "npm run build && npm run check:bundle"`

## Review Focus

1. **Zwei Personen im Team ziehen denselben Punkt.** Der zweite Zug ergibt 409
   `stale`. Das UI lädt neu und meldet das; nichts geht stillschweigend verloren.
   Tests: Task 4 (API) und Task 8 (UI-Logik in `applyMove`).
2. **Die Tage einer Veranstaltung werden bearbeitet.** Bei einer Zeitänderung bleibt
   die Platzierung erhalten, es gibt Warnung 4. Bei einem entfernten Datum wird die
   Platzierung gelöscht. Test: Task 1.
3. **Untergeschobene oder ungültige Platzierung:** ein Raum einer anderen
   Veranstaltung, ein Datum, das kein Plantag ist, eine Zeit außerhalb des Takts, eine
   Pause mit Raum, Raum und Plenum zugleich, ein Punkt mit Status `submitted`.
   Erwartet wird 400 bzw. 409; nichts wird gespeichert. Test: Task 4.
4. **Vorschlag ohne Räume, ohne Lücken oder mit einer Session, die in keine Lücke
   passt.** Die Session bleibt uneingeplant und wird genannt. Gleiche Eingabe ergibt
   das gleiche Ergebnis. Test: Task 3.
5. **Ein eingeplanter Punkt verlässt den angenommenen Status** (Entscheidung zurück
   auf `submitted`, Ablehnung vor dem Mitteilen). Er verschwindet aus dem Plan
   (Platzierung leer, `version` erhöht) und zählt nicht für „Vortragende
   informieren“. Test: Task 4.

---

### Task 1: Modelle, Felder und Pflege beim Kopieren, bei Tagen und beim Löschen

**Files:**
- Modify:
  - `backend/program/models.py`
  - `backend/program/translation.py`
  - `backend/events/models.py`
  - `backend/registrations/models.py`
  - `backend/events/schedule.py` (`set_days`)
  - `backend/registrations/services.py` (`EVENT_COPY_FIELDS`, `copy_event`)
  - `backend/registrations/retention.py`
- Create:
  - `backend/program/placement.py`
  - Migrationen in `program`, `events` und `registrations` (per `makemigrations`)
- Test: `backend/program/tests.py`

**Interfaces:**
- Produces:
  - **`Room`:**
    - `event` (FK, `CASCADE`, `related_name="rooms"`), `name` (200, übersetzt),
      `position` (int, 0).
    - `Meta.ordering = ["position", "id"]`.
  - **Neue Felder an `Item`:**
    - `date` (`DateField(null)`), `start_time` (`TimeField(null)`).
    - `room` (FK `Room`, `SET_NULL`, null, `related_name="items"`).
    - `plenary` (bool, `False`).
    - `changed_at` (`DateTimeField(null)`).
    - `version` (`PositiveIntegerField(default=1)`).
    - `notified_placement` (`JSONField(null, blank)`).
    - Property `is_placed`: `date and start_time and (room_id or plenary)`.
  - **Neue Felder an `Event`:**
    - `program_snap_minutes`: `PositiveSmallIntegerField(default=15)`, Choices
      `PROGRAM_SNAP_CHOICES = (5, 10, 15)`.
    - `program_published` (bool, `False`).
  - **`TimelineEntry.Kind`:**
    `CONTRIBUTION_SCHEDULED = "contribution_scheduled"`, Label `"Contribution
    scheduled"` (gettext_lazy). Deutsch „Beitrag eingeplant“ in der `.po` von
    `registrations`.
  - **`program/placement.py`:**
    Importiert nur `program.models` und `django.utils.timezone`, damit
    `events.schedule` es ohne Importzyklus nutzen kann.
    - `PLACEMENT_FIELDS = ("date", "start_time", "room", "plenary")`
    - `placement_key(item) -> dict | None`: `None`, wenn nicht eingeplant. Sonst
      `{"date": "YYYY-MM-DD", "start": "HH:MM", "room": room_id|None, "plenary": bool,
      "duration": int}`.
    - `unplace(items_qs, *, published: bool, now) -> int`: Leert `date`,
      `start_time`, `room` und `plenary`. Bei Sessions wird `plenary=False`, bei
      Pausen bleibt es `True`. Erhöht `version` per `F("version") + 1` und setzt
      `changed_at=now`, wenn `published`. Rückgabe: Anzahl.

- [ ] **Step 1: Tests in `program/tests.py`** (Klasse `PlacementModelTests`)
  - `test_item_placement_defaults`: `date`, `start_time` und `room` sind None,
    `plenary` ist False, `version` ist 1, `is_placed` ist False.
  - `test_is_placed_requires_room_or_plenary`
  - `test_placement_key_shape`: Ergibt
    `{"date": "2027-10-06", "start": "09:30", "room": r.pk, "plenary": False,
    "duration": 45}`.
  - `test_room_delete_keeps_item`: `item.room` ist danach None. Das Ausplanen
    selbst macht die View in Task 4.
  - `test_set_days_time_change_keeps_placement`: Der Tag 2027-10-06 geht von 09:00
    auf 10:00. Der Punkt um 09:30 bleibt eingeplant, und `version` bleibt gleich.
  - `test_set_days_removed_date_unplaces`: Fällt 2027-10-07 weg, ist der Punkt an
    diesem Tag danach ausgeplant (`date` None) und hat `version` 2. Der Punkt am
    06.10. bleibt unverändert.
  - `test_set_days_removed_date_marks_changed_when_published`: Mit
    `program_published=True` ist `changed_at` gesetzt.
  - `test_copy_event_copies_rooms_and_snap_not_published`: Räume werden mit
    Namen und Reihenfolge kopiert, `program_snap_minutes` wird übernommen und
    `program_published` ist False.
  - `test_purge_clears_notified_placement`
  - `test_event_program_defaults`: 15 und False.
- [ ] **Step 2: Fehlschlag sehen** mit
  `docker compose exec backend python manage.py test program`.
- [ ] **Step 3: Modelle, Übersetzung (`Room.name`), Migrationen und `placement.py`
  anlegen.**
  - **`set_days`:** Nach `bulk_create` die Punkte ausplanen, deren `date` nicht unter
    den neuen Daten ist, mit
    `unplace(Item.objects.filter(event=event, date__isnull=False).exclude(date__in=new_dates), published=event.program_published, now=timezone.now())`.
  - **Kopieren:** `"program_snap_minutes"` kommt in `EVENT_COPY_FIELDS`. `copy_event`
    kopiert die Räume wie die Tracks.
  - **Löschung:** In `retention.purge_event` kommt `notified_placement=None` in das
    bestehende `items.update(...)`.
- [ ] **Step 4: Grün** mit
  `docker compose exec backend python manage.py test program registrations events`.
  `makemigrations --check` meldet keine Änderungen.
- [ ] **Step 5: Commit** `feat(program): Räume und Platzierung von Programmpunkten`

---

### Task 2: Konfliktprüfung (reine Funktion)

**Files:**
- Create:
  - `backend/program/engine/__init__.py`
  - `backend/program/engine/model.py`
  - `backend/program/engine/conflicts.py`
- Test: `backend/program/test_engine_conflicts.py` (`SimpleTestCase`, ohne DB)

**Interfaces:**
- Produces in `program/engine/model.py` (nur Standardbibliothek, frozen
  dataclasses). Zeiten sind Minuten ab Mitternacht (int), Datum ist `datetime.date`:
  - `PlanDay(date, start: int, end: int)`
  - `Person(key: str, name: str)`. Der Schlüssel ist `"r:<registration_id>"`, sonst
    `"n:<normalisierter Name>"`.
  - `PlanItem(id: int, kind: str, date, start: int, duration: int,
    room: int | None, plenary: bool, track: int | None,
    people: tuple[Person, ...], registration_ended: bool)`.
    - Eingeplante Punkte haben `date` und `start` gesetzt, uneingeplante `None`.
    - `end` ist eine Property: `start + duration`.
  - `Warning(code: str, items: tuple[int, ...], person: str | None = None)`
  - `normalize_name(name: str) -> str`: kleingeschrieben, Leerraum zu einem
    Leerzeichen zusammengefasst, an den Rändern gekürzt.
- Produces in `program/engine/conflicts.py`:
  - `check(days: list[PlanDay], items: list[PlanItem]) -> list[Warning]`
  - **Regeln:**
    - Es zählen nur eingeplante Punkte.
    - Intervalle sind halboffen, `[start, end)`. Zwei Punkte überschneiden sich, wenn
      sie das gleiche Datum haben und `a.start < b.end and b.start < a.end` gilt.
    - **`person_overlap`:** Zwei Punkte überschneiden sich und teilen einen
      `Person.key`. Je Paar und Person eine Warnung, `person` = Name.
    - **`break_overlap`:** Zwei Punkte überschneiden sich, und mindestens einer ist
      `plenary`.
    - **`room_overlap`:** Zwei Punkte überschneiden sich, keiner ist `plenary`, und
      `room` ist gleich.
    - **`outside_day`:** Das Datum ist nicht unter `days`, oder `start < day.start`,
      oder `end > day.end`.
    - **`registration_ended`:** `registration_ended` ist True.
  - **Reihenfolge:** Die Ausgabe ist deterministisch und sortiert nach
    `(code-Reihenfolge 1–5 wie oben, items)`. Paare stehen mit aufsteigenden IDs
    (`items=(kleiner, größer)`).

- [ ] **Step 1: Tests** (Klasse `ConflictTests`)
  - `test_no_warnings_for_clean_plan`: Zwei Räume laufen parallel, davor eine Pause,
    alles innerhalb des Tages. Ergebnis: `[]`.
  - `test_room_overlap_same_room`: Ergibt
    `[Warning("room_overlap", (1, 2))]`.
  - `test_touching_intervals_do_not_overlap`: 09:00–09:45 und 09:45–10:30 im selben
    Raum ergeben `[]`.
  - `test_break_overlap_with_room_session`: Eine Pause (plenar) überschneidet eine
    Session in Raum 1. Ergebnis: `break_overlap`, kein `room_overlap`.
  - `test_person_overlap_across_rooms_by_registration`: Gleicher Schlüssel `r:7`,
    verschiedene Namen, verschiedene Räume. Ergibt `person_overlap` mit
    `person=` dem Namen aus dem ersten Punkt.
  - `test_person_overlap_by_normalized_name`: `"  Anna   Muster"` und
    `"anna muster"` gelten als dieselbe Person.
  - `test_outside_day_start_end_and_unknown_date`: Drei Fälle ergeben jeweils
    `outside_day`.
  - `test_registration_ended`
  - `test_unplaced_items_ignored`
  - `test_output_is_sorted_and_deterministic`: Bei umgekehrter Eingabereihenfolge
    ist die Ausgabe gleich.
- [ ] **Step 2: Fehlschlag sehen** mit
  `docker compose exec backend python manage.py test program.test_engine_conflicts`.
- [ ] **Step 3: Implementieren.** Paarweiser Vergleich je Datum reicht (O(n²) bei
  wenigen hundert Punkten). In `program/engine/` gibt es keinen Django-Import.
- [ ] **Step 4: Grün** mit demselben Befehl, dazu `ruff check .`.
- [ ] **Step 5: Commit** `feat(program): Konfliktprüfung für den Programmplan`

---

### Task 3: Vorschlag (reine Funktion)

**Files:**
- Create: `backend/program/engine/suggest.py`
- Test: `backend/program/test_engine_suggest.py` (`SimpleTestCase`)

**Interfaces:**
- Consumes: `PlanDay`, `PlanItem`, `Person` aus `program/engine/model.py` (Task 2).
- Produces:
  - `Placement(id: int, date, start: int, room: int)` (frozen dataclass in
    `suggest.py`)
  - `Suggestion(placements: tuple[Placement, ...], unplaced: tuple[int, ...])`
  - `suggest(days: list[PlanDay], rooms: list[int], placed: list[PlanItem],
    pending: list[PlanItem], snap: int) -> Suggestion`
    - `rooms` steht in Anzeigereihenfolge.
    - `pending` sind uneingeplante, angenommene Sessions.
- **Algorithmus** (die Spezifikation lässt ihn offen, er muss deterministisch sein):
  1. `pending` sortieren nach `(-duration, id)`.
  2. Für jede Session alle Kandidaten durchgehen, also jeden Tag (nach Datum), jeden
     Raum und jede Startzeit von `ceil(day.start / snap) * snap` in Schritten von
     `snap`, solange `start + duration <= day.end` gilt. Ein Kandidat ist zulässig,
     wenn er keinen bereits belegten Punkt überschneidet, der im selben Raum liegt
     oder plenar ist (`placed` plus die schon vorgeschlagenen), und wenn keine Person
     der Session in einem überschneidenden Punkt steht.
  3. Unter den zulässigen Kandidaten gewinnt das Minimum von
     `(same_track_overlap, room_not_preferred, date, start, room_index)`.
     - `same_track_overlap`: Ein überschneidender Punkt (beliebiger Raum) hat
       denselben, nicht leeren Track.
     - `room_not_preferred`: Die Session hat einen Track, und der Raum ist nicht
       der bevorzugte Raum dieses Tracks. Bevorzugt ist der Raum mit den meisten
       Punkten des Tracks unter `placed` und den bisherigen Vorschlägen; bei
       Gleichstand gilt der kleinere `room_index`. Ohne solche Punkte gibt es keine
       Bevorzugung, und der Wert ist False.
  4. Ohne zulässigen Kandidaten kommt die ID in `unplaced`. Die Reihenfolge in
     `unplaced` ist die Sortierung aus Schritt 1.
  5. `placed` wird nie verändert.

- [ ] **Step 1: Tests** (Klasse `SuggestTests`)
  - `test_fills_gap_between_breaks`: Der Tag geht von 09:00 bis 13:00, mit einer
    Pause von 10:30 bis 11:00, einem Raum und einer Session von 90 Minuten. Ergebnis:
    09:00 in Raum 1.
  - `test_longest_first`: Sessions mit 45 und 90 Minuten bei einer einzigen Lücke von
    90 Minuten. Die Session mit 90 Minuten wird eingeplant, die mit 45 Minuten kommt
    in `unplaced`.
  - `test_never_moves_placed`: `placed` ist danach unverändert, und keine
    Platzierung überschneidet einen Punkt aus `placed` im selben Raum oder plenar.
  - `test_avoids_person_conflict`: Zwei Räume und zwei Sessions mit derselben Person.
    Die Sessions dürfen sich zeitlich nicht überschneiden.
  - `test_prefers_different_times_for_same_track`: Zwei Räume und zwei Sessions mit
    Track 1, bei genug Zeit. Sie landen nicht gleichzeitig.
  - `test_track_prefers_its_room`: Eine Session mit Track 2 liegt schon in Raum 2.
    Eine neue Session mit Track 2 landet in Raum 2, obwohl Raum 1 früher frei wäre.
  - `test_snaps_to_grid`: Der Tag beginnt um 09:05, der Takt ist 15. Der früheste
    Beginn ist 09:15.
  - `test_no_rooms_all_unplaced`
  - `test_too_long_for_any_gap_unplaced`
  - `test_deterministic`: Zwei Aufrufe mit umsortiertem `pending` ergeben dasselbe
    Ergebnis.
- [ ] **Step 2: Fehlschlag sehen** mit
  `docker compose exec backend python manage.py test program.test_engine_suggest`.
- [ ] **Step 3: Implementieren.**
- [ ] **Step 4: Grün** mit demselben Befehl, dazu `ruff check .`.
- [ ] **Step 5: Commit** `feat(program): Vorschlag für uneingeplante Sessions`

---

### Task 4: Plan-Service und Verwaltungs-API: Räume, Plan, Einplanen

**Files:**
- Create:
  - `backend/program/planning.py`
  - `backend/manage/views/planning.py`
- Modify:
  - `backend/manage/serializers/program.py` (`RoomSerializer`, `item_entry`)
  - `backend/manage/urls.py`
  - `backend/manage/errors.py` (`CONFLICT_CODES` um `stale` und `not_accepted`
    erweitern; beide laufen als `RegistrationError` und ergeben so 409)
  - `backend/manage/views/program.py` (`ItemDetailView.patch`, `ItemListView.post`)
  - `backend/program/services.py` (`decide`)
  - `backend/manage/serializers/events.py` (`program_snap_minutes` schreibbar,
    `program_published` nur lesbar)
- Test: `backend/manage/test_planning.py`

**Interfaces:**
- Consumes: Task 1 (`Room`, `placement_key`, `unplace`) und Task 2
  (`conflicts.check`, Engine-Modell).
- **Produces in `program/planning.py`:**
  - `plan_days(event) -> list[PlanDay]`: aus `events.schedule.event_day_bounds`, in
    Ortszeit; `end = start + Dauer in Minuten`.
  - `to_engine(item, ended_ids) -> PlanItem`:
    - `people`: aus den Beitragenden. Schlüssel `r:<id>`, wenn `registration_id`
      gesetzt ist, sonst `n:<normalize_name>`.
    - `registration_ended`: True, wenn `submitted_by` oder die Anmeldung eines
      Beitragenden den Status `cancelled` oder `rejected` hat.
  - `plan_payload(event) -> dict`. Form:
    ```
    {"days": [{"date": "2027-10-06", "start": "09:00", "end": "17:30"}],
     "snap_minutes": 15, "published": false,
     "rooms": [{"id", "name_de", "name_en", "position"}],
     "tracks": [TrackSerializer-Form],
     "items": [plan_item_entry], "warnings": [{"code", "items": [..], "person"?}],
     "pending_schedule_notifications": int}
    ```
    `items` enthält alle Punkte mit `status="accepted"` (Sessions und Pausen),
    sortiert nach id.
  - `plan_item_entry(item)`: Felder `id, kind, title_de, title_en, duration_minutes,
    track, date, start_time ("HH:MM"|None), room, plenary, version, changed_at,
    contributors: [{"name", "affiliation"}]`.
  - `place(event, item_id, *, version, date, start_time, room_id, plenary, now=None) -> None`
    - Alle vier Platzierungswerte leer bedeutet „Aus dem Plan nehmen“.
    - Fehler: `RegistrationError("stale")` (409), `RegistrationError("not_accepted")`
      (409), `RegistrationError("invalid", fields={...})` (400).
    - Feldcodes: `date: ["not_a_day"]`, `start_time: ["off_grid"]`,
      `room: ["invalid"]`, `plenary: ["room_xor_plenary"]`,
      `plenary: ["break_is_plenary"]`.
  - `apply_placements(event, placements: list[dict], now=None) -> None`
    - Einträge der Form `{"id", "version", "date", "start_time", "room"}`, mit
      `plenary=False`.
    - Prüft alle Einträge mit derselben Logik wie `place`, in einer Transaktion. Ein
      Fehler bricht alles ab.
  - `item_changed(item, before: dict | None, *, published: bool, now)`: Hilfsfunktion
    für `changed_at`. Vergleicht `placement_key` vorher und nachher, plus beide
    Titel.
- **API** (alle unter `/api/manage/events/<pk>/`):
  - `GET program/` → `plan_payload`. Recht: `get_managed_event`.
  - `PATCH items/<iid>/placement/` mit
    `{"version", "date", "start_time", "room", "plenary"}` → `plan_payload`. Recht:
    `get_writable_event`.
  - `GET|POST rooms/`, `PATCH|DELETE rooms/<rid>/`, `POST rooms/order/`: wie bei
    den Tracks.
    - `DELETE` läuft unter `lock_event` und plant vor dem Löschen per `unplace` die
      Punkte des Raums aus.
    - Die Antwort auf `DELETE` ist 200 mit `{"unplaced": n}` statt 204.
- **Änderungen an bestehenden Views und Services:**
  - **`ItemDetailView.patch`:** erhöht immer `version`. Ändern sich
    `duration_minutes` oder ein Titel bei einem eingeplanten Punkt und ist das
    Programm veröffentlicht, setzt es `changed_at`.
  - **`ItemListView.post`:** Eine Pause bekommt `plenary=True`.
  - **`services.decide`:** Verlässt ein Punkt den Status `accepted`, wird er
    ausgeplant (`unplace`) und `version` erhöht. Jede Entscheidung erhöht `version`.
  - **`item_entry`:** bekommt dazu `version`, `date`, `start_time`, `room` und
    `plenary`.

- [ ] **Step 1: Tests in `manage/test_planning.py`**
  - `test_plan_payload_shape_and_only_accepted`: Punkte mit `submitted` und
    `rejected` fehlen. `days` hat das Format `HH:MM`.
  - `test_plan_for_event_without_days`: Ein einziger Plantag aus
    `starts_at`/`ends_at`.
  - `test_place_session_in_room`: 200. `version` ist 2, `warnings` ist `[]`.
  - `test_place_stale_version_409`: Das Ergebnis ist `{"code": "stale"}`, und in
    der DB hat sich nichts geändert.
  - `test_place_rejects`: je Unterfall 400 mit dem Feldcode aus den Interfaces:
    - ein Raum einer anderen Veranstaltung;
    - ein Datum, das kein Plantag ist;
    - `09:07` bei Takt 15;
    - Raum und Plenum zugleich;
    - eine Pause mit Raum und `plenary=False`.
  - `test_place_not_accepted_409`
  - `test_unplace_with_all_null`
  - `test_warnings_in_payload`: Zwei Sessions mit derselben angemeldeten Person
    laufen parallel. Ergebnis: `person_overlap`.
  - `test_registration_ended_warning`
  - `test_changed_at_only_when_published`: Unveröffentlicht bleibt es None.
    Veröffentlicht wird es beim Verschieben gesetzt, beim Ändern der Kurzfassung
    über `ItemDetailView` nicht.
  - `test_item_patch_bumps_version`
  - `test_decide_back_to_submitted_unplaces`: Ein eingeplanter, angenommener Beitrag
    wird zurückgesetzt. Danach ist er nicht eingeplant und fehlt in `program/`.
  - `test_room_delete_unplaces_and_reports_count`: Die Antwort ist
    `{"unplaced": 2}`.
  - `test_room_crud_and_order`
  - `test_snap_minutes_validation`: 7 ergibt 400 und 10 ergibt 200 (über das Event-PATCH).
  - `test_read_only_member_cannot_place`: 403, gleiche Rechteprüfung wie bei
    Tracks.
  - `test_get_program_has_no_side_effects`: Nach dem GET sind `version` und
    `changed_at` unverändert.
- [ ] **Step 2: Fehlschlag sehen** mit
  `docker compose exec backend python manage.py test manage.test_planning`.
- [ ] **Step 3: Implementieren.** `place` läuft unter
  `lock_event(event.pk)` + `Item.objects.select_for_update().get(pk=..., event=event)`.
  Die Version wird erst unter Sperre verglichen.
- [ ] **Step 4: Grün** mit
  `docker compose exec backend python manage.py test manage program`, dazu ruff.
- [ ] **Step 5: Commit** `feat(manage): Programmplan, Räume und Einplanen mit Versionsprüfung`

---

### Task 5: Vorschlag, Übernehmen, Veröffentlichen

**Files:**
- Modify:
  - `backend/program/planning.py`
  - `backend/manage/views/planning.py`
  - `backend/manage/urls.py`
- Test: `backend/manage/test_planning.py` (Klasse `SuggestApiTests`)

**Interfaces:**
- Consumes: `suggest.suggest` (Task 3) und `apply_placements` (Task 4).
- Produces:
  - **`GET program/suggestion/`**:
    ```
    {"placements": [{"id", "version", "date", "start_time", "room"}],
     "unplaced": [id, ...]}
    ```
    Reiner Lesezugriff.
  - **`POST program/apply/`** mit `{"placements": [...]}` (Form wie oben) →
    `plan_payload`. Ein veralteter Eintrag ergibt 409 `stale` für alle, eine leere
    Liste 400 `invalid`.
  - **`POST program/publish/`** mit `{"published": bool}` → `plan_payload`. Bei
    anderen Typen 400 `invalid`. `changed_at` bleibt unberührt.
  - **`planning.suggestion(event) -> dict`**

- [ ] **Step 1: Tests**
  - `test_suggestion_is_read_only`: Nach dem GET sind `version` und Platzierung
    unverändert.
  - `test_suggestion_then_apply_places_all`
  - `test_apply_stale_rolls_back_everything`: Bei zwei Einträgen, von denen einer
    veraltet ist, bleibt keiner eingeplant.
  - `test_apply_validates_like_place`: Ein falscher Raum ergibt 400 und speichert
    nichts.
  - `test_publish_toggle_and_no_changed_at`
  - `test_publish_requires_bool`
- [ ] **Step 2: Fehlschlag sehen.**
- [ ] **Step 3: Implementieren.**
- [ ] **Step 4: Grün** mit `manage.py test manage program`, dazu ruff.
- [ ] **Step 5: Commit** `feat(manage): Vorschlag übernehmen und Programm veröffentlichen`

---

### Task 6: „Vortragende über Zeiten informieren“ und Mail

**Files:**
- Modify:
  - `backend/program/planning.py`
  - `backend/manage/views/planning.py`
  - `backend/manage/urls.py`
  - `backend/mailing/notify.py`
  - `backend/mailing/compose.py`
  - `backend/mailing/management/commands/mail_samples.py`
  - die `.po`/`.mo` der Mails (Deutsch)
- Test:
  - `backend/manage/test_planning.py` (Klasse `ScheduleNotifyTests`)
  - `backend/mailing/tests.py`

**Interfaces:**
- **`planning.pending_schedule_notifications(event) -> list[Item]`**: nach der Regel
  aus den Global Constraints. Die Zählung `pending_schedule_notifications` in
  `plan_payload` nutzt sie.
- **`planning.notify_schedule(event, *, actor, now=None) -> int`**:
  - Läuft unter `lock_event`; die Punkte werden mit `select_for_update` gesperrt.
  - Je Punkt `_add_timeline(registration, Kind.CONTRIBUTION_SCHEDULED, data, now, actor=actor)`
    mit `data = {"item": id, "title": text_in(item, "title", lang), "date": "YYYY-MM-DD",
    "start": "HH:MM", "end": "HH:MM", "room": <Raumname in lang, Rückfall auf die
    andere Sprache>|"", "plenary": bool}`.
  - Danach `item.notified_placement = placement_key(item)`, gespeichert mit
    `update_fields`. `version` ändert sich dabei nicht.
- **`POST program/notify-schedule/`** → `{"sent": n}`
- **Mail:**
  - `CONTRIBUTION_SCHEDULED = "contribution_scheduled"` kommt in
    `CONTRIBUTION_TEMPLATES`. Damit greift die bestehende Sperre für beendete
    Anmeldungen.
  - Kontext: `contribution_title`, `contribution_when` (Datum über das vorhandene
    `format_dates` in der Sprache der Anmeldung, dazu „09:30–10:15“) und
    `contribution_room`.
  - Text (Englisch als Key):
    `'your contribution "%(title)s" is scheduled for %(when)s, %(room)s.'`.
  - Bei Plenum ist `room` = `_("for all participants")`.
  - Betreff wie bei den anderen Beitragsmails, mit dem Link auf „Meine Anmeldung“.
- **Verlauf im Frontend:** `frontend/src/lib/timeline.ts` bekommt die Art
  `contribution_scheduled` („Beitrag eingeplant: Titel“). Ein Test kommt in die
  vorhandene `timeline.test.ts`.

- [ ] **Step 1: Tests**
  - `test_count_only_changed_active_submissions`: Ein Punkt des Teams ohne
    `submitted_by`, eine stornierte Anmeldung und ein unveränderter Punkt zählen
    nicht.
  - `test_notify_creates_timeline_and_sets_notified_placement`
  - `test_notify_twice_sends_nothing_second_time`: Die Antwort ist `{"sent": 0}`.
  - `test_moved_after_notify_counts_again`
  - `test_scheduled_mail_text_de_and_en`: in `mailing/tests.py`. Der Raumname steht
    in der Sprache der Anmeldung; bei Plenum steht der Plenumstext.
  - `test_no_mail_for_cancelled_registration`
  - Frontend: `timeline.test.ts` deckt `contribution_scheduled` ab.
- [ ] **Step 2: Fehlschlag sehen.**
- [ ] **Step 3: Implementieren.** `mail_samples` um `contribution_scheduled`
  ergänzen, dann `compilemessages`.
- [ ] **Step 4: Grün** mit `manage.py test`, ruff und
  `docker compose exec frontend npm test`.
- [ ] **Step 5: Commit** `feat(program): Vortragende über ihre Zeiten informieren`

---

### Task 7: Frontend-Grundlagen: API, Typen, reine Planerfunktionen

**Files:**
- Modify:
  - `frontend/src/api/types.ts`
  - `frontend/src/api/manage.ts`
  - `frontend/src/lib/errors.ts` (Codes `stale`, `not_accepted`, `not_a_day`,
    `off_grid`, `room_xor_plenary`, `break_is_plenary`)
  - `frontend/package.json` und `package-lock.json` (`@dnd-kit/core@^6.3.1`,
    `@dnd-kit/utilities@^3.2.2`)
- Create:
  - `frontend/src/lib/planner.ts`
  - `frontend/src/lib/planner.test.ts`

**Interfaces:**
- **Typen:**
  - `PlanDay {date, start, end}`
  - `Room {id, name_de, name_en, position}`
  - `PlanItem`: wie `plan_item_entry`.
  - `PlanWarning {code, items: number[], person?: string}`
  - `Plan`: wie `plan_payload`.
  - `PlacementInput {version, date, start_time, room, plenary}`
  - `Suggestion {placements, unplaced}`
- **Client in `manage.ts`:**
  - `getPlan(eventId)`
  - `placeItem(eventId, id, PlacementInput)`
  - `listRooms`, `createRoom`, `patchRoom`, `deleteRoom` (→ `{unplaced}`),
    `orderRooms`
  - `getSuggestion`
  - `applySuggestion(eventId, placements)`
  - `publishProgram(eventId, published)`
  - `notifySchedule(eventId)`
- **`lib/planner.ts`** (rein, ohne React):
  - `toMinutes("09:30") -> 570` und `fromMinutes(570) -> "09:30"`
  - `snap(minutes, step) -> number`: rundet auf das nächste Vielfache.
  - `PX_PER_MINUTE = 2`
  - `minutesFromOffset(dayStart: number, offsetPx: number, step: number) -> number`
    `= snap(dayStart + offsetPx / PX_PER_MINUTE, step)`
  - `isPlaced(item: PlanItem) -> boolean`
  - `itemsOfDay(items, date) -> {plenary: PlanItem[], byRoom: Map<number, PlanItem[]>}`
  - `warningsByItem(warnings) -> Map<number, PlanWarning[]>`
  - `warningLabelKey(code) -> string`: liefert die i18n-Keys
    - „Person in two items at the same time“
    - „Overlap in the same room“
    - „Overlaps a break or plenary item“
    - „Outside the day's hours“
    - „Registration cancelled or rejected“
    Für einen unbekannten Code liefert es „Conflict“.
  - `keyboardStep(current: {date, start, roomIndex}, key, ctx: {step, roomCount, dates}) -> {date, start, roomIndex} | null`
    - Pfeil hoch und runter: ± `step`.
    - Pfeil links und rechts: Raumindex ± 1; über den Rand hinaus wechselt der Tag
      (vorheriger bzw. nächster in `dates`).
    - Jede andere Taste: `null`.

- [ ] **Step 1: Tests in `planner.test.ts`**
  - `toMinutes`/`fromMinutes` hin und zurück, auch `"00:00"` und `"23:55"`.
  - `snap(572, 15) === 570` und `snap(578, 15) === 585`.
  - `minutesFromOffset(540, 61, 15) === 570`
  - `itemsOfDay` trennt Plenum und Räume und lässt nicht eingeplante Punkte weg.
  - `warningsByItem` ordnet eine Paarwarnung beiden Punkten zu.
  - `warningLabelKey("x") === "Conflict"`
  - `keyboardStep`: Pfeil runter um einen Takt. Pfeil rechts im letzten Raum wechselt
    auf den nächsten Tag mit Raumindex 0. Pfeil links im ersten Raum am ersten Tag
    ergibt `null`.
- [ ] **Step 2: Fehlschlag sehen** mit `docker compose exec frontend npm test`.
- [ ] **Step 3: Implementieren.** Dazu `npm install` der beiden Pakete im Container
  und die deutschen Texte der Fehlercodes und Warnungen.
- [ ] **Step 4: Grün** mit `npm test` und `npx tsc -b`.
- [ ] **Step 5: Commit** `feat(frontend): API und Hilfsfunktionen für den Programmplaner`

---

### Task 8: Planer-Seite „Programm“

**Files:**
- Create:
  - `frontend/src/pages/events/EventProgram.tsx`
  - `frontend/src/pages/events/program/PlannerGrid.tsx`
  - `frontend/src/pages/events/program/UnscheduledList.tsx`
  - `frontend/src/pages/events/program/PlaceDialog.tsx`
  - `frontend/src/pages/events/program/RoomsTracksDialog.tsx`
  - `frontend/src/pages/events/program/WarningsBar.tsx`
  - `frontend/src/pages/events/program/applyMove.ts` und `applyMove.test.ts`
- Modify:
  - `frontend/src/main.tsx` (Route `programm`)
  - `frontend/src/pages/events/EventEditor.tsx` (Reiter
    `{ path: "programm", label: "Program" }` nach „Contributions“)
  - `frontend/src/locales/de/translation.json`

**Interfaces:**
- Consumes: Task 7.
- **`applyMove(eventId, item, placement, deps) -> Promise<{plan?: Plan, error?: unknown, reloaded: boolean}>`**
  - Ruft `placeItem` auf.
  - Bei `ApiError` mit Code `stale` lädt es per `getPlan` neu und gibt
    `{plan, error, reloaded: true}` zurück. Die Seite zeigt dann
    `errorText(error)`, also „Jemand anderes hat diesen Punkt gerade geändert. Der
    Plan wurde neu geladen.“
  - `deps = {placeItem, getPlan}` sind injiziert, damit es testbar ist.
- **Seite:**
  - `PageHeader` mit `intro`: „Plant angenommene Sessions und Pausen. Ziehen oder
    per Tastatur verschieben; Konflikte werden markiert, aber nicht verhindert.“
    Der Text steht auf Englisch als Key.
  - Reiter je Plantag, Zeitachse von `day.start` bis `day.end`, Zeilenhöhe
    `PX_PER_MINUTE`.
  - Spalten je Raum. Plenare Punkte und Pausen liegen über alle Spalten.
- **Uneingeplant:** rechts die Liste „Noch nicht eingeplant“ mit den angenommenen,
  nicht eingeplanten Sessions und Pausen, Filter nach Track und Dauer.
- **Drag-and-Drop:** `DndContext` mit `PointerSensor` und `KeyboardSensor`.
  - Droppables sind je Raumspalte des aktiven Tags sowie „Plenum“ (eine schmale
    Zone über dem Raster) für Pausen und Keynotes.
  - Die Startzeit kommt aus `minutesFromOffset` (obere Kante der gezogenen Karte
    relativ zur Spalte).
  - Eine Pause landet immer plenar, egal wo sie fallen gelassen wird.
  - Die Tastatur nutzt einen eigenen `coordinateGetter` auf Basis von
    `keyboardStep`.
  - `accessibility.announcements` sind über i18n übersetzt und nennen Titel, Raum und
    Uhrzeit.
- **Dialog „Einplanen…“** (jede Karte hat einen Knopf dafür):
  - Felder: Tag (Select), Uhrzeit (Select im Takt über den Tag), Raum oder „Plenum
    (alle Räume)“.
  - Knöpfe: Speichern, „Aus dem Plan nehmen“ (mit `useConfirm`), Abbrechen.
- **Karten:** Titel, Uhrzeit von–bis, Beitragende und Track-Farbe.
  - Bei Warnungen kommen ein Warnsymbol (`lucide-react` `TriangleAlert`) und der
    Text als `title` dazu, sowie ein `sr-only`-Text.
  - Jede Karte hat `id="plan-item-<id>"`.
- **Leiste „Hinweise (n)“:** Sie ist aufklappbar. Ein Klick auf eine Warnung wechselt
  den Tag-Reiter und setzt den Fokus auf die Karte.
- **Knöpfe in der Kopfzeile:**
  - „Pause hinzufügen“ und „Session anlegen“: Dialog mit Titel, Dauer, Tag und
    Uhrzeit. Er ruft `createItem`, dann `placeItem` mit `version` aus der Antwort.
    Für Sessions ohne Tag und Zeit gibt es nur `createItem`.
  - „Räume & Tracks“: Dialog mit Liste, Anlegen, Umbenennen (de/en mit
    Übersetzungsvorschlag wie bei den Tracks in `EventContributions`), Reihenfolge
    und Löschen.
  - Beim Löschen eines Raums fragt `useConfirm` mit der Zahl seiner eingeplanten
    Punkte nach: „Dieser Raum hat n eingeplante Punkte. Sie kommen zurück in ‚Noch
    nicht eingeplant'.“
- Nach jedem Zug wird der Plan aus der Antwort übernommen.

- [ ] **Step 1: Tests in `applyMove.test.ts`**
  - Erfolg ergibt `plan` aus `placeItem` und `reloaded: false`.
  - `stale` ruft `getPlan` auf und ergibt `reloaded: true` mit dem Fehler.
  - Andere Fehler ergeben kein Neuladen, und der Fehler wird weitergereicht.
- [ ] **Step 2: Fehlschlag sehen** mit `npm test`.
- [ ] **Step 3: Implementieren.**
- [ ] **Step 4: Prüfen:**
  - `npm test`, `npx tsc -b` und `npm run check:dialogs` sind grün.
  - `npm run build && npm run check:bundle` ist grün, das öffentliche Bundle ist
    unverändert ohne `@dnd-kit`.
  - Der Importgrenzen-Test ist grün.
- [ ] **Step 5: Commit** `feat(frontend): Programmplaner mit Drag-and-Drop und Tastatur`

---

### Task 9: Vorschau des Vorschlags, Veröffentlichen, Vortragende informieren

**Files:**
- Modify:
  - `frontend/src/pages/events/EventProgram.tsx`
  - `frontend/src/pages/events/program/PlannerGrid.tsx`
  - `frontend/src/locales/de/translation.json`
- Create:
  - `frontend/src/lib/suggestionPreview.ts`
  - `frontend/src/lib/suggestionPreview.test.ts`

**Interfaces:**
- **`previewItems(plan: Plan, s: Suggestion) -> PlanItem[]`**: Kopien der
  vorgeschlagenen Punkte mit der Platzierung aus dem Vorschlag und `plenary: false`.
  Ihre IDs sind dieselben wie die der Originale.
- **„Vorschlag machen“:**
  - Ruft `getSuggestion` auf und zeigt die Vorschau.
  - Vorschaukarten sind gestrichelt und nicht ziehbar.
  - Ein Hinweis nennt die Zahl der Vorschläge und listet die Titel der
    uneingeplanten Sessions mit „Passt nicht: …“.
  - Die Knöpfe sind „Übernehmen“ (`applySuggestion` mit den Einträgen samt
    `version`) und „Verwerfen“.
  - Bei `stale` wird neu geladen, die Vorschau verworfen und
    `errorText` angezeigt.
  - Während der Vorschau ist Ziehen gesperrt.
- **„Programm veröffentlichen“ bzw. „Veröffentlichung zurücknehmen“:**
  - Rückfrage per `useConfirm` mit Text, der erklärt, dass Teilnehmende das
    Programm sehen, sobald die öffentliche Ansicht verfügbar ist.
  - Bei unveröffentlichtem Programm zeigt der Status-Badge „Nicht veröffentlicht“.
- **„Vortragende über Zeiten informieren (n)“:**
  - Ist bei n = 0 deaktiviert.
  - Fragt per `useConfirm` nach, ruft `notifySchedule` auf und meldet „n Mails
    verschickt“. Danach wird der Plan neu geladen.

- [ ] **Step 1: Tests in `suggestionPreview.test.ts`**
  - Die vorgeschlagenen Punkte tragen Datum, Zeit und Raum aus dem Vorschlag.
  - Punkte außerhalb des Vorschlags sind nicht enthalten.
  - Ein unbekannter ID im Vorschlag wird übersprungen.
- [ ] **Step 2: Fehlschlag sehen.**
- [ ] **Step 3: Implementieren.**
- [ ] **Step 4: Prüfen:** `npm test`, `tsc -b`, `check:dialogs` und `check:bundle`
  (nach dem Build) sind grün.
- [ ] **Step 5: Commit** `feat(frontend): Vorschlag, Veröffentlichen und Vortragende informieren`

---

### Task 10: Dokumentation, Demo-Daten, Sichtprüfung

**Files:**
- Create: `website/anleitung/programm.md`
- Modify:
  - `website/mkdocs.yml` (Navigation, nach „Beiträge“)
  - `website/anleitung/beitraege.md` (Verweis auf den Planer)
  - `backend/events/management/commands/seed_demo.py`
- Create: `docs/superpowers/plans/2026-12-04-ticketbar-plan-3-planer-nachlese.md`

**Inhalt:**
- **`programm.md`:**
  - Räume und Tracks anlegen, Pausen zuerst setzen.
  - Ziehen, Tastatur (Pfeile, Leertaste) und „Einplanen…“.
  - Die fünf Hinweise in Klartext.
  - Vorschlag, Veröffentlichen, „geändert“ und Vortragende informieren.
  - Was bei gleichzeitigem Bearbeiten passiert.
  - Der Hinweis, dass die öffentliche Programmansicht mit einem späteren Update
    kommt.
- **`seed_demo`:**
  - Die Demo-Konferenz bekommt idempotent zwei Räume, zwei Tracks, eine Mittagspause
    und drei angenommene Sessions, davon eine uneingeplant.
  - Das passiert nur mit `DJANGO_DEBUG=1` und ohne Duplikate beim zweiten Lauf.
- **Nachlese:** die gleiche Gliederung wie in Teilplan 2: Was gebaut wurde,
  Entscheidungen, Offen, Prüfungen.

- [ ] **Step 1:** Test `test_seed_demo_idempotent_program` in
  `backend/events/tests/test_seed_demo.py`. Zwei Läufe ergeben dieselbe
  Anzahl von Räumen und Punkten.
- [ ] **Step 2: Fehlschlag sehen.**
- [ ] **Step 3: Implementieren und Doku schreiben.**
- [ ] **Step 4: Prüfen:**
  - Volle Suite: `manage.py test`, ruff und `makemigrations --check`, `npm test`,
    `tsc -b`, `check:dialogs` sowie `check:bundle` nach dem Build.
  - `mkdocs build --strict`, wie in Teilplan 2.
  - Sichtprüfung der öffentlichen Seite, soweit betroffen (keine Änderung erwartet).
  - Die Verwaltung braucht eine Anmeldung über Keycloak. Wenn das nicht geht, steht
    das ehrlich in der Nachlese.
- [ ] **Step 5: Commit** `docs: Anleitung Programmplaner und Nachlese Teilplan 3`
