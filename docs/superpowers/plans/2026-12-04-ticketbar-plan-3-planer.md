# ticketBAR Teilplan 3: Planer und Vorschlag – Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:**
- Das Team plant angenommene Sessions und Pausen in einem Zeitplan je Tag, mit den
  Räumen als Spalten.
- Verschieben geht per Drag-and-Drop, per Tastatur und per Dialog.
- Konflikte werden als Warnungen gezeigt, nie blockiert.
- Ein Vorschlag füllt die Lücken.
- Das Team veröffentlicht das Programm und informiert die Vortragenden über ihre Zeiten.

**Architecture:**
- **Datenmodell:**
  - `program` bekommt `Room` und die Platzierungsfelder an `Item`.
  - `Event` bekommt den Takt und den Schalter für die Veröffentlichung.
- **Engine:** Zwei reine Funktionen in `program/engine/` ohne Django-Import:
  - `conflicts.check` liefert die Warnungen.
  - `suggest.suggest` liefert den Vorschlag.
- **`program/planning.py`:**
  - Übersetzt zwischen Modellen und Engine.
  - Speichert unter Sperre, erst die Veranstaltung, dann den Punkt.
- **API:** Die Verwaltungs-API liefert den ganzen Plan mitsamt Warnungen. Jeder Zug
  antwortet mit dem neuen Plan.
- **Frontend:**
  - Neuer Reiter „Programm“ in der Verwaltung, gebaut mit `@dnd-kit/core`.
  - Die Bibliothek kommt nur ins Verwaltungsbundle.

**Tech Stack:** Django 5.2, DRF 3.18, modeltranslation; React 18, `@dnd-kit/core`;
vitest.

**Spec:** `docs/superpowers/specs/2026-12-04-ticketbar-programm-design.md`.

Für diesen Teilplan gelten:
- **Datenmodell:** `Room`, die Platzierung an `Item`, `program_snap_minutes`,
  `program_published`.
- **Abschnitte:**
  - „Planung (Team)“;
  - aus „Öffentliches Programm“ nur das Setzen von `changed_at` und „Vortragende
    informieren“;
  - „Rechte“;
  - aus „Mails“ nur `contribution_scheduled`;
  - aus „Auswahl“ der Export mit Platzierung.
- **Festlegungen:** 4, 5, 6, 7 und 8.

Teilplan 1 (Seiten) und Teilplan 2 (Einreichungen) sind gemergt (main `4fbac47`).

Teilplan 4 bringt:
- die öffentliche Programmansicht;
- die Einbettung;
- Tag, Uhrzeit und Raum unter „Meine Anmeldung“.

Bis dahin hat „Programm veröffentlichen“ nach außen keine sichtbare Wirkung. Es setzt
nur den Schalter und steuert `changed_at`.

## Entscheidungen beim Planen (Abweichungen und Ergänzungen zur Spezifikation)

1. **`Item.date` statt Fremdschlüssel auf `EventDay`.**
   - `events.schedule.set_days` löscht bei jeder Änderung der Tage alle `EventDay`-Zeilen
     und legt sie neu an.
   - Ein Fremdschlüssel mit `SET_NULL` würde deshalb schon bei einer bloßen
     Zeitänderung jede Platzierung verlieren. Das widerspricht Festlegung 7.
   - Der Punkt speichert deshalb das Datum. Ein Tag gilt als weggefallen, wenn sein
     Datum nicht mehr unter den Tagen ist. Nur dann entfernt `set_days` die
     Platzierung (Task 1).
   - Ältere eintägige Veranstaltungen ohne `EventDay`-Zeilen bekommen einen einzigen
     Plantag aus `starts_at`/`ends_at` in Ortszeit, über
     `events.schedule.event_day_bounds`.
2. **Rückfrage beim Entfernen eines Tages.**
   - Festlegung 7 verlangt die Rückfrage für Räume. Sie gilt hier auch für Tage, mit
     der Zahl der eingeplanten Punkte.
   - Das Event bekommt dafür das Lesefeld `placed_by_date`.
   - `EventEditor` fragt beim Speichern per `useConfirm` nach (Task 9).
3. **Der Takt wird im Planer eingestellt**, nicht in den Event-Einstellungen. Das läuft
   über `PATCH program/` mit `{"snap_minutes"}`.
4. **Tastatur:**
   - Per Tastatur zieht man eingeplante Karten innerhalb des aktiven Tags: die Zeit im
     Takt und den Raum.
   - Den Tag wechseln und uneingeplante Punkte platzieren geht per Dialog
     „Einplanen…“. Er deckt die Tastaturbedienung vollständig ab.

## Global Constraints

- **Konventionen:**
  - SPDX-Header in jeder neuen Datei.
  - Commit-Trailer: `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- **Ein GET ändert nie Zustand.** Der Vorschlag wird per GET berechnet und nur per
  POST übernommen.
- **Sperren:**
  - Planänderungen laufen in `transaction.atomic()`.
  - Reihenfolge: erst `lock_event(event.pk)`, dann `select_for_update()` auf die
    Punkte.
- **Version:**
  - Jeder Schreibzugriff des Teams auf einen Punkt erhöht `Item.version` um 1. Das
    gilt für:
    - Team-PATCH;
    - Entscheidung;
    - Einplanen und Ausplanen;
    - Übernehmen des Vorschlags;
    - Ausplanen, weil ein Raum oder Tag gelöscht wurde.
  - Das Setzen von `notified_placement` beim Informieren erhöht die Version nicht.
  - Ist die mitgeschickte `version` veraltet, antwortet der Server mit 409
    `{"code": "stale"}` und speichert nichts.
  - Beim Übernehmen des Vorschlags scheitert alles, wenn auch nur ein Punkt veraltet
    ist.
- **Platzierung:**
  - Eingeplant heißt:
    - `date` ist gesetzt;
    - `start_time` ist gesetzt;
    - dazu entweder `room` oder `plenary`, nie beides.
  - Pausen sind immer `plenary=True`.
  - Nur Punkte mit `status="accepted"` dürfen eingeplant werden.
  - `date` muss ein Plantag sein.
  - `start_time` liegt im Takt, gerechnet ab Mitternacht in Ortszeit Europe/Berlin:
    `(h*60+m) % program_snap_minutes == 0`, ohne Sekunden.
  - Außerhalb der Tageszeiten ist erlaubt. Das ergibt Warnung 4.
- **Takt:**
  - `program_snap_minutes` ist 5, 10 oder 15; Vorgabe 15.
  - Ändert sich der Takt, bleiben bestehende Zeiten, wie sie sind.
- **Warnungen:** Es gibt genau diese Codes:
  1. `person_overlap`
  2. `room_overlap`
  3. `break_overlap`
  4. `outside_day`
  5. `registration_ended`

  Sie blockieren nie.
- **Beendete Anmeldung** heißt Status `cancelled` oder `rejected`.
- **`changed_at`:**
  - Wird nur bei `event.program_published` gesetzt.
  - Auslöser:
    - Änderung von `date`, `start_time`, `room`, `plenary`, `duration_minutes` oder
      einem Titel;
    - Ein- oder Ausplanen.
  - Kein Auslöser:
    - Änderung von Kurzfassung, Track oder Beitragenden;
    - das Veröffentlichen selbst.
- **Vortragende informieren:**
  - Gezählt werden Punkte, für die alles gilt:
    - `status="accepted"`;
    - eingeplant;
    - `submitted_by` ist gesetzt und hat den Status `confirmed` oder `waitlisted`;
    - `placement_key(item) != item.notified_placement`.
  - Je Punkt entstehen ein Verlaufseintrag `contribution_scheduled` und damit eine
    Mail an `submitted_by`.
- **Löschung:** `purge_event` setzt zusätzlich `notified_placement=None`.
- **UI:**
  - Fehler über `errorText`.
  - Rückfragen über `useConfirm()`.
  - `intro` am `PageHeader`.
  - Deutsche Texte in `src/locales/de/translation.json`.
- **Bundle:**
  - `@dnd-kit` darf nie ins öffentliche Bundle.
  - Der Importgrenzen-Test und `npm run build && npm run check:bundle` müssen grün
    bleiben.
- **Befehle:**
  - `docker compose exec backend python manage.py test`
  - `docker compose exec backend python manage.py makemigrations --check`
  - `docker compose exec backend sh -c "pip install -q ruff==0.14.14 && ruff check ."`
  - `docker compose exec frontend npx tsc -b`
  - `docker compose exec frontend npm test`
  - `docker compose exec frontend npm run check:dialogs`
  - `docker compose exec frontend sh -c "npm run build && npm run check:bundle"`

## Review Focus

1. **Zwei im Team ziehen denselben Punkt.**
   - Der zweite Zug ergibt 409 `stale`.
   - Das UI lädt neu und meldet das. Nichts geht stillschweigend verloren.
   - Tests: Task 4 (API) und Task 8 (`applyMove`).
2. **Die Tage einer Veranstaltung werden bearbeitet.**
   - Bei einer Zeitänderung bleibt die Platzierung erhalten, mit Warnung 4.
   - Bei einem entfernten Datum geht die Platzierung verloren. Vorher kommt eine
     Rückfrage mit der Zahl der betroffenen Punkte.
   - Tests: Task 1 und Task 9 (`removedDatesWithItems`).
3. **Eine Platzierung ist untergeschoben oder ungültig.**
   - Fälle:
     - ein Raum einer anderen Veranstaltung;
     - ein Datum, das kein Plantag ist;
     - eine Zeit außerhalb des Takts;
     - eine Pause mit Raum;
     - Raum und Plenum zugleich;
     - ein Punkt mit Status `submitted`.
   - Ergebnis: 400 bzw. 409, nichts wird gespeichert.
   - Test: Task 4.
4. **Der Vorschlag findet keinen Platz.**
   - Fälle: keine Räume, keine Lücken, oder eine Session passt in keine Lücke.
   - Ergebnis: Die Session bleibt uneingeplant und wird genannt. Gleiche Eingabe
     ergibt das gleiche Ergebnis.
   - Test: Task 3.
5. **Ein eingeplanter Punkt verlässt den Status `accepted`**, zum Beispiel durch
   Zurücksetzen auf `submitted`.
   - Ergebnis: Er wird ausgeplant, `version` steigt, und er zählt nicht für
     „Vortragende informieren“.
   - Test: Task 4.

---

### Task 1: Modelle, Felder, Pflege bei Tagen, Kopie und Löschung

**Files:**
- Modify:
  - `backend/program/models.py`, `backend/program/translation.py`
  - `backend/events/models.py`
  - `backend/registrations/models.py`
  - `backend/events/schedule.py` (`set_days`)
  - `backend/registrations/services.py` (`EVENT_COPY_FIELDS`, `copy_event`)
  - `backend/registrations/retention.py`
- Create:
  - `backend/program/placement.py`
  - Migrationen in `program`, `events` und `registrations`, per `makemigrations`
  - eine Datenmigration in `program`
- Test: `backend/program/tests.py`

**Interfaces:**
- Produces:
  - **`Room`:**
    - `event`: FK, `CASCADE`, `related_name="rooms"`.
    - `name`: 200 Zeichen, übersetzt.
    - `position`: int, Vorgabe 0.
    - `Meta.ordering = ["position", "id"]`.
  - **`Item`, neue Felder:**
    - `date`: `DateField(null)`.
    - `start_time`: `TimeField(null)`.
    - `room`: FK `Room`, `SET_NULL`, null, `related_name="items"`.
    - `plenary`: bool, Vorgabe `False`.
    - `changed_at`: `DateTimeField(null)`.
    - `version`: `PositiveIntegerField(default=1)`.
    - `notified_placement`: `JSONField(null, blank)`.
    - Property `is_placed`: `bool(date and start_time and (room_id or plenary))`.
  - **Datenmigration:** Bestehende Pausen (`kind="break"`) bekommen `plenary=True`.
  - **`Event`, neue Felder:**
    - `program_snap_minutes`: `PositiveSmallIntegerField(default=15)` mit Choices
      `PROGRAM_SNAP_CHOICES = (5, 10, 15)`.
    - `program_published`: bool, Vorgabe `False`.
  - **`TimelineEntry.Kind`:**
    - Neu: `CONTRIBUTION_SCHEDULED = "contribution_scheduled"`.
    - Label `"Contribution scheduled"` (gettext_lazy).
    - Deutsch „Beitrag eingeplant“ in der `.po` von `registrations`.
  - **`program/placement.py`:**
    - Importiert nur `program.models` und `django.db.models.F`. So kann
      `events.schedule` die Datei ohne Importzyklus nutzen.
    - `placement_key(item) -> dict | None`:
      - `None`, wenn der Punkt nicht eingeplant ist.
      - Sonst `{"date": "YYYY-MM-DD", "start": "HH:MM", "room": room_id|None,
        "plenary": bool, "duration": int}`.
    - `change_snapshot(item) -> dict`: `{"placement": placement_key(item),
      "title_de": ..., "title_en": ...}`.
    - `mark_changed(item, before: dict, *, published: bool, now) -> None`:
      - Setzt `item.changed_at = now`, wenn alles zutrifft:
        - `published` ist wahr;
        - `change_snapshot(item) != before`;
        - der Punkt war vorher oder ist jetzt eingeplant.
      - Speichert nicht.
    - `unplace(items_qs, *, published: bool, now) -> int`:
      - Leert `date`, `start_time` und `room`.
      - `plenary` wird bei Sessions `False` und bleibt bei Pausen `True`.
      - Erhöht `version` per `F("version") + 1`.
      - Setzt `changed_at=now`, wenn `published`.
      - Gibt die Anzahl zurück.

- [ ] **Step 1: Tests in `program/tests.py`** (Klasse `PlacementModelTests`)
  - `test_item_placement_defaults`
  - `test_is_placed_requires_room_or_plenary`
  - `test_placement_key_shape`: Ergibt `{"date": "2027-10-06", "start": "09:30",
    "room": r.pk, "plenary": False, "duration": 45}`.
  - `test_mark_changed_only_when_published_and_relevant`:
    - Unveröffentlicht: kein `changed_at`.
    - Nur die Kurzfassung geändert: kein `changed_at`.
    - Titel eines eingeplanten Punkts geändert: `changed_at` gesetzt.
  - `test_room_delete_keeps_item`: Danach ist `room` None. Das Ausplanen erledigt die
    View in Task 4.
  - `test_set_days_time_change_keeps_placement`:
    - Der Tagesbeginn ändert sich von 09:00 auf 10:00.
    - Der Punkt um 09:30 bleibt eingeplant, `version` bleibt gleich.
  - `test_set_days_removed_date_unplaces`:
    - Der 2027-10-07 fällt weg.
    - Dessen Punkt hat danach `date` None und `version` 2.
    - Der Punkt am 06.10. bleibt unverändert.
  - `test_set_days_removed_date_marks_changed_when_published`
  - `test_copy_event_copies_rooms_and_snap_not_published`
  - `test_purge_clears_notified_placement`
  - `test_event_program_defaults`: 15 und False.
- [ ] **Step 2: Fehlschlag sehen.**
  - Befehl: `docker compose exec backend python manage.py test program`
- [ ] **Step 3: Implementieren.**
  - **Neue Bausteine:**
    - Modelle;
    - Übersetzung von `Room.name`;
    - Migrationen und Datenmigration;
    - `placement.py`.
  - **`set_days`:** ruft nach `bulk_create` diesen Code auf:

    ```python
    unplace(
        Item.objects.filter(event=event, date__isnull=False).exclude(date__in=new_dates),
        published=event.program_published,
        now=timezone.now(),
    )
    ```

  - **Kopieren:**
    - `"program_snap_minutes"` in `EVENT_COPY_FIELDS` aufnehmen.
    - `copy_event` kopiert die Räume wie die Tracks.
  - **Löschung:** In `retention.purge_event` kommt `notified_placement=None` in den
    Aufruf `items.update(...)`.
- [ ] **Step 4: Grün.**
  - Befehl: `docker compose exec backend python manage.py test program registrations events`
  - `makemigrations --check` meldet keine Änderungen.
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
- **Produces in `program/engine/model.py`:**
  - Nur Standardbibliothek, frozen dataclasses.
  - Zeiten sind Minuten ab Mitternacht (int). Das Datum ist ein `datetime.date`.
  - Typen:
    - `PlanDay(date, start: int, end: int)`
    - `Person(key: str, name: str)`. Der Schlüssel ist `"r:<registration_id>"`, sonst
      `"n:<normalisierter Name>"`.
    - `PlanItem(id, kind, date, start, duration, room, plenary, track, people,
      registration_ended)`:
      - `id: int`, `kind: str`, `duration: int`, `room: int | None`,
        `plenary: bool`, `track: int | None`, `people: tuple[Person, ...]`,
        `registration_ended: bool`.
      - `date` und `start` sind bei uneingeplanten Punkten `None`.
      - Property `end = start + duration`.
    - `PlanWarning(code: str, items: tuple[int, ...], person: str | None = None)`
  - `normalize_name(name: str) -> str`: kleingeschrieben, Leerraum zu einem Leerzeichen
    zusammengefasst, an den Rändern gekürzt.
- **Produces in `program/engine/conflicts.py`:**
  `check(days: list[PlanDay], items: list[PlanItem]) -> list[PlanWarning]`
- **Regeln:**
  - Es zählen nur eingeplante Punkte.
  - Überschneidung heißt: gleiches Datum und `a.start < b.end and b.start < a.end`
    (halboffene Intervalle).
  - **`person_overlap`:**
    - Bedingung: Die Punkte überschneiden sich und teilen einen `Person.key`.
    - Je Paar und Person eine Warnung.
    - `person` ist der Name aus dem Punkt mit der kleineren ID.
  - **`break_overlap`:** Die Punkte überschneiden sich, und mindestens einer ist
    `plenary`.
  - **`room_overlap`:** Die Punkte überschneiden sich, keiner ist `plenary`, und der
    `room` ist gleich.
  - **`outside_day`:** Eine der Bedingungen trifft zu:
    - das Datum ist kein Plantag;
    - `start < day.start`;
    - `end > day.end`.
  - **`registration_ended`:** Das Feld `registration_ended` ist True.
- **Ausgabe:**
  - Deterministisch, sortiert nach Code (Reihenfolge 1–5 wie oben), dann nach
    `items`.
  - Bei Paaren gilt `items=(kleinere ID, größere ID)`.

- [ ] **Step 1: Tests** (Klasse `ConflictTests`)
  - `test_no_warnings_for_clean_plan`
  - `test_room_overlap_same_room`: Ergibt `[PlanWarning("room_overlap", (1, 2))]`.
  - `test_touching_intervals_do_not_overlap`: 09:00–09:45 und 09:45–10:30 ergeben
    `[]`.
  - `test_break_overlap_with_room_session`: nur `break_overlap`, kein
    `room_overlap`.
  - `test_person_overlap_across_rooms_by_registration`
  - `test_person_overlap_by_normalized_name`: `"  Anna   Muster"` gilt als dieselbe
    Person wie `"anna muster"`.
  - `test_outside_day_start_end_and_unknown_date`
  - `test_registration_ended`
  - `test_unplaced_items_ignored`
  - `test_output_is_sorted_and_deterministic`
- [ ] **Step 2: Fehlschlag sehen.**
  - Befehl: `docker compose exec backend python manage.py test program.test_engine_conflicts`
- [ ] **Step 3: Implementieren.**
  - Ein paarweiser Vergleich je Datum reicht.
  - Kein Django-Import in `program/engine/`.
- [ ] **Step 4: Grün** mit demselben Befehl, dazu `ruff check .`.
- [ ] **Step 5: Commit** `feat(program): Konfliktprüfung für den Programmplan`

---

### Task 3: Vorschlag (reine Funktion)

**Files:**
- Create: `backend/program/engine/suggest.py`
- Test: `backend/program/test_engine_suggest.py` (`SimpleTestCase`)

**Interfaces:**
- Consumes: `PlanDay`, `PlanItem` und `Person` aus Task 2.
- Produces:
  - `Placement(id: int, date, start: int, room: int)`, frozen.
  - `Suggestion(placements: tuple[Placement, ...], unplaced: tuple[int, ...])`
  - `suggest(days, rooms: list[int], placed: list[PlanItem], pending: list[PlanItem],
    snap: int) -> Suggestion`:
    - `rooms` steht in Anzeigereihenfolge.
    - `pending` sind uneingeplante angenommene Sessions.

**Algorithmus** (muss deterministisch sein, wie die Spezifikation verlangt):
1. `pending` nach `(-duration, id)` sortieren.
2. Je Session alle Kandidaten durchgehen:
   - jeden Tag nach Datum;
   - jeden Raum;
   - Startzeiten ab `ceil(day.start / snap) * snap` in Schritten von `snap`, solange
     `start + duration <= day.end` gilt.
3. Ein Kandidat ist zulässig, wenn beides gilt:
   - Er überschneidet keinen belegten Punkt im selben Raum und keinen plenaren Punkt.
     Belegt heißt: in `placed` oder schon vorgeschlagen.
   - Keine Person der Session steht in einem belegten Punkt, der ihn überschneidet.
4. Unter den zulässigen Kandidaten gewinnt das Minimum von
   `(same_track_overlap, room_not_preferred, date, start, room_index)`:
   - **`same_track_overlap`:** Ein überschneidender Punkt in einem beliebigen Raum hat
     denselben, nicht leeren Track.
   - **`room_not_preferred`:** Die Session hat einen Track, und der Raum ist nicht der
     bevorzugte Raum dieses Tracks.
     - Bevorzugt ist der Raum mit den meisten Punkten des Tracks, gezählt in `placed`
       und in den bisherigen Vorschlägen.
     - Bei Gleichstand gewinnt der kleinere `room_index`.
     - Gibt es noch keine solchen Punkte, ist der Wert False.
5. Ohne zulässigen Kandidaten kommt die ID nach `unplaced`, in der Reihenfolge aus
   Schritt 1.
6. `placed` bleibt unverändert.

- [ ] **Step 1: Tests** (Klasse `SuggestTests`)
  - `test_fills_gap_between_breaks`:
    - Tag 09:00–13:00, Pause 10:30–11:00, ein Raum.
    - Eine Session von 90 Minuten landet um 09:00.
  - `test_longest_first`:
    - Eine einzige Lücke von 90 Minuten.
    - Von Sessions mit 45 und 90 Minuten wird die mit 90 eingeplant; die mit 45 kommt
      nach `unplaced`.
  - `test_never_moves_placed`
  - `test_avoids_person_conflict`
  - `test_prefers_different_times_for_same_track`
  - `test_track_prefers_its_room`:
    - Ein Punkt mit Track 2 liegt bereits in Raum 2.
    - Eine neue Session mit Track 2 landet in Raum 2, auch wenn Raum 1 früher frei ist.
  - `test_snaps_to_grid`: Der Tag beginnt um 09:05, Takt 15. Die erste Session landet
    um 09:15.
  - `test_no_rooms_all_unplaced`
  - `test_too_long_for_any_gap_unplaced`
  - `test_deterministic`
- [ ] **Step 2: Fehlschlag sehen.**
  - Befehl: `docker compose exec backend python manage.py test program.test_engine_suggest`
- [ ] **Step 3: Implementieren.**
- [ ] **Step 4: Grün** mit demselben Befehl, dazu `ruff check .`.
- [ ] **Step 5: Commit** `feat(program): Vorschlag für uneingeplante Sessions`

---

### Task 4: Plan-Service und Verwaltungs-API: Räume, Plan, Einplanen, Export

**Files:**
- Create:
  - `backend/program/planning.py`
  - `backend/manage/views/planning.py`
- Modify:
  - `backend/manage/serializers/program.py` (`RoomSerializer`, `item_entry`)
  - `backend/manage/serializers/events.py` (Lesefeld `placed_by_date`)
  - `backend/manage/urls.py`
  - `backend/manage/errors.py`: `CONFLICT_CODES` bekommt `stale` und `not_accepted`.
    Beide laufen als `RegistrationError` und ergeben 409.
  - `backend/manage/views/program.py`:
    - `ItemDetailView.patch`
    - `ItemListView.post`
    - `ItemExportView`, neue Spalten
  - `backend/program/services.py` (`decide`)
- Test: `backend/manage/tests/test_planning.py`

**Interfaces:**
- Consumes:
  - aus Task 1: `Room`, `placement_key`, `change_snapshot`, `mark_changed`,
    `unplace`;
  - aus Task 2: `conflicts.check` und das Engine-Modell.
- **Produces in `program/planning.py`:**
  - **`plan_days(event) -> list[PlanDay]`**
    - Grundlage: `events.schedule.event_day_bounds`, in Ortszeit.
    - `end` ist der Beginn plus die Dauer in Minuten.
  - **`to_engine(item) -> PlanItem`**
    - `people` aus den Beitragenden: Schlüssel `r:<registration_id>`, sonst
      `n:<normalize_name>`.
    - `registration_ended` ist wahr, wenn `submitted_by` oder die Anmeldung einer
      beitragenden Person den Status `cancelled` oder `rejected` hat.
  - **`plan_payload(event) -> dict`:**

    ```
    {"days": [{"date": "2027-10-06", "start": "09:00", "end": "17:30"}],
     "snap_minutes": 15, "published": false,
     "rooms": [{"id", "name_de", "name_en", "position"}],
     "tracks": [TrackSerializer-Form],
     "items": [plan_item_entry, ...], "warnings": [{"code", "items": [...], "person"?}],
     "pending_schedule_notifications": 0}
    ```

    - `items` enthält alle Punkte mit `status="accepted"`, Sessions und Pausen,
      sortiert nach id.
    - `pending_schedule_notifications` ist in Task 4 fest 0. Task 6 füllt es.
  - **`plan_item_entry(item)`** liefert:
    - `id`, `kind`, `title_de`, `title_en`, `duration_minutes`, `track`;
    - `date`, `start_time` (`"HH:MM"` oder None), `room`, `plenary`;
    - `version`, `changed_at`;
    - `contributors: [{"name", "affiliation"}]`.
  - **`validate_placement(event, item, *, date, start_time, room_id, plenary) -> dict`**
    - Gibt die bereinigten Werte zurück oder wirft
      `RegistrationError("invalid", fields=...)`.
    - Feldcodes:
      - `date: ["not_a_day"]`
      - `start_time: ["off_grid"]` (auch bei falschem Format)
      - `room: ["invalid"]`
      - `plenary: ["room_xor_plenary"]`
      - `plenary: ["break_is_plenary"]`
    - Sind alle vier Werte leer, heißt das „Aus dem Plan nehmen“. Das ist gültig.
  - **`place(event, item_id, *, version, date, start_time, room_id, plenary, now=None) -> None`**
    - Prüft unter Sperre in dieser Reihenfolge:
      1. `not_accepted` (409);
      2. `stale` (409);
      3. `validate_placement`.
    - Speichert danach, erhöht `version` und ruft `mark_changed`.
- **API** (unter `/api/manage/events/<pk>/`):
  - `GET program/` → `plan_payload`. Recht: `get_managed_event`.
  - `PATCH program/` mit `{"snap_minutes": 5|10|15}` → `plan_payload`.
    - Andere Werte ergeben 400 `{"snap_minutes": ["invalid"]}`.
    - Recht: `get_writable_event`.
  - `PATCH items/<iid>/placement/` mit
    `{"version", "date", "start_time", "room", "plenary"}` → `plan_payload`.
    Recht: `get_writable_event`.
  - Räume, wie bei den Tracks:
    - `GET|POST rooms/`
    - `PATCH|DELETE rooms/<rid>/`
    - `POST rooms/order/`
  - `DELETE rooms/<rid>/`:
    - läuft unter `lock_event`;
    - plant die Punkte des Raums per `unplace` aus;
    - löscht dann den Raum;
    - antwortet mit 200 und `{"unplaced": n}`.
- **Änderungen an bestehendem Code:**
  - **`ItemDetailView.patch`:**
    - erhöht immer `version`;
    - nimmt vor dem Speichern `change_snapshot` und ruft danach `mark_changed`.
  - **`ItemListView.post`:** Pausen bekommen `plenary=True`.
  - **`services.decide`:**
    - Jede Entscheidung erhöht `version`.
    - Verlässt ein Punkt `accepted`, wird er per `unplace` ausgeplant.
  - **`item_entry`:** zusätzlich `version`, `date`, `start_time`, `room`, `plenary`.
  - **Event-Serializer:** `placed_by_date` mit
    `{"YYYY-MM-DD": Anzahl eingeplanter Punkte}`, nur lesbar.
  - **Export:**
    - Nach „Duration (min)“ kommen die Spalten
      `pgettext("export column", "Day")`, `"Start"` und `"Room"`.
    - Der Raum steht in der Exportsprache.
    - Bei Plenum steht `pgettext("export value", "Plenary")`.
    - Bei uneingeplanten Punkten bleiben die Spalten leer.
    - Dazu die `.po`-Einträge.

- [ ] **Step 1: Tests in `manage/tests/test_planning.py`** (Basis wie
  `manage/tests/test_program.py`)
  - `test_plan_payload_shape_and_only_accepted`
  - `test_plan_for_event_without_days`
  - `test_place_session_in_room`: 200, `version` 2, `warnings` ist `[]`.
  - `test_place_stale_version_409`: Antwort `{"code": "stale"}`, DB unverändert.
  - `test_place_rejects`: fünf Unterfälle. Je 400 mit dem Feldcode, DB unverändert.
  - `test_place_not_accepted_409`
  - `test_unplace_with_all_null`
  - `test_warnings_in_payload`: Eine angemeldete Person in zwei parallelen Sessions
    ergibt `person_overlap`.
  - `test_registration_ended_warning`
  - `test_changed_at_only_when_published`: Gesetzt beim Verschieben. Nicht gesetzt bei
    einer Änderung der Kurzfassung über `ItemDetailView`.
  - `test_item_patch_bumps_version`
  - `test_decide_back_to_submitted_unplaces`
  - `test_room_delete_unplaces_and_reports_count`: Antwort `{"unplaced": 2}`.
  - `test_room_crud_and_order`
  - `test_snap_minutes_patch`: 7 ergibt 400, 10 ergibt 200.
  - `test_placed_by_date_on_event`
  - `test_export_has_placement_columns`: je einmal mit Raum, mit Plenum, leer.
  - `test_read_only_member_cannot_place`: 403.
  - `test_get_program_has_no_side_effects`
- [ ] **Step 2: Fehlschlag sehen.**
  - Befehl: `docker compose exec backend python manage.py test manage.tests.test_planning`
- [ ] **Step 3: Implementieren.**
  - `place` sperrt erst mit `lock_event(event.pk)`, dann mit
    `Item.objects.select_for_update().get(pk=..., event=event)`.
  - Die Version wird erst unter der Sperre verglichen.
- [ ] **Step 4: Grün.**
  - Befehl: `docker compose exec backend python manage.py test manage program`
  - Dazu ruff und `makemigrations --check`.
- [ ] **Step 5: Commit** `feat(manage): Programmplan, Räume und Einplanen mit Versionsprüfung`

---

### Task 5: Vorschlag, Übernehmen, Veröffentlichen

**Files:**
- Modify:
  - `backend/program/planning.py`
  - `backend/manage/views/planning.py`
  - `backend/manage/urls.py`
- Test: `backend/manage/tests/test_planning.py` (Klasse `SuggestApiTests`)

**Interfaces:**
- Consumes:
  - `suggest.suggest` (Task 3);
  - `validate_placement` und `plan_payload` (Task 4).
- Produces:
  - **`planning.suggestion(event) -> dict`** und **`GET program/suggestion/`**:
    - Antwort `{"placements": [{"id", "version", "date", "start_time", "room"}],
      "unplaced": [id, ...]}`.
    - Liest nur, ändert nichts.
  - **`planning.apply_placements(event, placements: list[dict], now=None) -> None`:**
    - Eine Transaktion, unter `lock_event`.
    - Alle betroffenen Punkte per `select_for_update` sperren.
    - Jeden Eintrag wie `place` prüfen, mit `plenary=False`.
    - Der erste Fehler bricht alles ab.
  - **`POST program/apply/`** mit `{"placements": [...]}` → `plan_payload`.
    - Leere Liste oder keine Liste: 400 `invalid`.
    - Veralteter Eintrag: 409 `stale`.
  - **`POST program/publish/`** mit `{"published": bool}` → `plan_payload`.
    - Kein bool: 400 `invalid`.
    - `changed_at` bleibt unberührt.

- [ ] **Step 1: Tests**
  - `test_suggestion_is_read_only`
  - `test_suggestion_then_apply_places_all`
  - `test_apply_stale_rolls_back_everything`
  - `test_apply_validates_like_place`
  - `test_apply_rejects_empty_list`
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
  - Backend:
    - `backend/program/planning.py`
    - `backend/manage/views/planning.py`, `backend/manage/urls.py`
    - `backend/mailing/notify.py`, `backend/mailing/compose.py`
    - `backend/mailing/management/commands/mail_samples.py`
    - `.po`/`.mo` der Mails (Deutsch)
  - Frontend:
    - `frontend/src/lib/timeline.ts`
    - `frontend/src/lib/timeline.test.ts`
    - `frontend/src/locales/de/translation.json`
- Test:
  - `backend/manage/tests/test_planning.py` (Klasse `ScheduleNotifyTests`)
  - `backend/mailing/tests/test_contribution_mails.py`

**Interfaces:**
- **`planning.pending_schedule_notifications(event) -> list[Item]`:**
  - Wendet die Regel aus den Global Constraints an.
  - Daraus zählt `plan_payload` den Wert `pending_schedule_notifications`.
- **`planning.notify_schedule(event, *, actor, now=None) -> int`:**
  - Sperrt erst mit `lock_event`, dann die Punkte mit `select_for_update`.
  - Je Punkt:
    `_add_timeline(registration, Kind.CONTRIBUTION_SCHEDULED, data, now, actor=actor)`.
  - `data` ist:

    ```
    {"item": id, "title": text_in(item, "title", lang), "date": "YYYY-MM-DD",
     "start": "HH:MM", "end": "HH:MM",
     "room": <Raumname in lang, sonst in der anderen Sprache, sonst "">,
     "plenary": bool}
    ```

  - Danach `item.notified_placement = placement_key(item)`, gespeichert mit
    `update_fields`. `version` ändert sich nicht.
- **`POST program/notify-schedule/`** → `{"sent": n}`.
- **Mail:**
  - `CONTRIBUTION_SCHEDULED = "contribution_scheduled"` kommt in
    `CONTRIBUTION_TEMPLATES`. Damit greift die bestehende Sperre für beendete
    Anmeldungen.
  - Kontext:
    - `contribution_title`.
    - `contribution_when`: in der Sprache der Anmeldung
      `formats.date_format(date, "DATE_FORMAT")`, dann `", "`, dann `"09:30–10:15"`.
      Das Datum wird aus `data` geparst. `format_dates` passt nicht, es erwartet
      `starts_at`/`ends_at` als datetime.
    - `contribution_room`: der Raumname, bei Plenum `_("for all participants")`.
  - Text (Englisch als Key):
    `'your contribution "%(title)s" is scheduled for %(when)s, %(room)s.'`
  - Betreff und Link auf „Meine Anmeldung“ wie bei den übrigen Beitragsmails.
- **Frontend:** `lib/timeline.ts` bekommt `contribution_scheduled` mit dem Text
  „Beitrag eingeplant: «Titel»“, analog zu den anderen Beitragsarten.

- [ ] **Step 1: Tests**
  - `test_count_only_changed_active_submissions`: Diese Punkte zählen nicht:
    - ein Punkt des Teams;
    - ein Punkt mit stornierter Anmeldung;
    - ein Punkt, dessen Platzierung sich nicht geändert hat.
  - `test_notify_creates_timeline_and_sets_notified_placement`
  - `test_notify_twice_sends_nothing_second_time`: Antwort `{"sent": 0}`.
  - `test_moved_after_notify_counts_again`
  - `test_scheduled_mail_text_de_and_en`: Der Raum steht in der Sprache der
    Anmeldung. Bei Plenum steht der Plenumstext.
  - `test_no_mail_for_cancelled_registration`
  - `timeline.test.ts`: ein Test für `contribution_scheduled`.
- [ ] **Step 2: Fehlschlag sehen.**
- [ ] **Step 3: Implementieren.**
  - `mail_samples` um `contribution_scheduled` ergänzen, ebenso den Test in
    `mailing/tests/test_samples.py`.
  - `compilemessages` laufen lassen.
- [ ] **Step 4: Grün** mit `manage.py test`, ruff und
  `docker compose exec frontend npm test`.
- [ ] **Step 5: Commit** `feat(program): Vortragende über ihre Zeiten informieren`

---

### Task 7: Frontend-Grundlagen: API, Typen, reine Planerfunktionen

**Files:**
- Modify:
  - `frontend/src/api/types.ts`
  - `frontend/src/api/manage.ts`
  - `frontend/src/lib/errors.ts`: Codes `stale`, `not_accepted`, `not_a_day`,
    `off_grid`, `room_xor_plenary`, `break_is_plenary`.
  - `frontend/package.json` und `package-lock.json`: `@dnd-kit/core@^6.3.1`,
    `@dnd-kit/utilities@^3.2.2`.
  - `frontend/src/locales/de/translation.json`
- Create:
  - `frontend/src/lib/planner.ts`
  - `frontend/src/lib/planner.test.ts`

**Interfaces:**
- **Typen:**
  - `PlanDay {date, start, end}`
  - `Room {id, name_de, name_en, position}`
  - `PlanItem` wie `plan_item_entry`
  - `PlanWarning {code, items: number[], person?: string}`
  - `Plan` wie `plan_payload`
  - `PlacementInput {version, date, start_time, room, plenary}`
  - `Suggestion {placements, unplaced}`
  - `ManagedItem` bekommt `version`, `date`, `start_time`, `room`, `plenary`.
  - Der Event-Typ der Verwaltung bekommt `placed_by_date: Record<string, number>`.
- **Client in `manage.ts`:**
  - `getPlan(eventId)`
  - `patchPlan(eventId, {snap_minutes})`
  - `placeItem(eventId, id, PlacementInput)`
  - `listRooms`, `createRoom`, `patchRoom`, `deleteRoom` (Antwort `{unplaced}`),
    `orderRooms`
  - `getSuggestion`
  - `applySuggestion(eventId, placements)`
  - `publishProgram(eventId, published)`
  - `notifySchedule(eventId)`
- **`lib/planner.ts`** (rein, ohne React):
  - `toMinutes("09:30") -> 570`, `fromMinutes(570) -> "09:30"`.
  - `snap(minutes, step)`: rundet auf das nächste Vielfache.
  - `PX_PER_MINUTE = 2`
  - `minutesFromOffset(dayStart, offsetPx, step) =
    snap(dayStart + offsetPx / PX_PER_MINUTE, step)`
  - `isPlaced(item)`
  - `itemsOfDay(items, date) -> {plenary: PlanItem[], byRoom: Map<number, PlanItem[]>}`
  - `warningsByItem(warnings) -> Map<number, PlanWarning[]>`
  - `warningLabelKey(code)`, mit diesen i18n-Keys:
    - „Person in two items at the same time“
    - „Overlap in the same room“
    - „Overlaps a break or plenary item“
    - „Outside the day's hours“
    - „Registration cancelled or rejected“
    - für unbekannte Codes „Conflict“
  - `keyboardStep(current: {start, roomIndex}, key, ctx: {step, roomCount}) ->
    {start, roomIndex} | null`:
    - `ArrowUp`/`ArrowDown`: ±`step`.
    - `ArrowLeft`/`ArrowRight`: Raum ±1, nicht über den Rand.
    - Am Rand oder bei anderen Tasten: `null`.
  - `timeOptions(day: PlanDay, step) -> string[]`: alle Zeiten im Takt von
    `day.start` bis `day.end`, beide eingeschlossen.

- [ ] **Step 1: Tests in `planner.test.ts`**
  - `toMinutes`/`fromMinutes` hin und zurück, auch `"00:00"` und `"23:55"`.
  - `snap(572, 15) === 570` und `snap(578, 15) === 585`.
  - `minutesFromOffset(540, 61, 15) === 570`.
  - `itemsOfDay` trennt Plenum und Räume und lässt uneingeplante Punkte weg.
  - `warningsByItem` ordnet eine Paarwarnung beiden Punkten zu.
  - `warningLabelKey("x") === "Conflict"`.
  - `keyboardStep`:
    - Pfeil runter ergibt `start + step`.
    - Pfeil rechts im letzten Raum ergibt `null`.
    - `"a"` ergibt `null`.
  - `timeOptions` für 09:00–10:00 bei Takt 15 ergibt fünf Werte.
- [ ] **Step 2: Fehlschlag sehen.**
  - Befehl: `docker compose exec frontend npm test`
- [ ] **Step 3: Implementieren.**
  - Pakete im Container installieren:
    `npm install @dnd-kit/core@^6.3.1 @dnd-kit/utilities@^3.2.2`.
- [ ] **Step 4: Grün** mit `npm test` und `npx tsc -b`.
- [ ] **Step 5: Commit** `feat(frontend): API und Hilfsfunktionen für den Programmplaner`

---

### Task 8: Planer-Seite: Raster, Ziehen, Hinweise

**Files:**
- Create:
  - `frontend/src/pages/events/EventProgram.tsx`
  - `frontend/src/pages/events/program/PlannerGrid.tsx`
  - `frontend/src/pages/events/program/UnscheduledList.tsx`
  - `frontend/src/pages/events/program/WarningsBar.tsx`
  - `frontend/src/pages/events/program/applyMove.ts` und `applyMove.test.ts`
- Modify:
  - `frontend/src/main.tsx` (Route `programm`)
  - `frontend/src/pages/events/EventEditor.tsx`: Reiter
    `{ path: "programm", label: "Program" }` nach „Contributions“.
  - `frontend/src/locales/de/translation.json`

**Interfaces:**
- Consumes: Task 7.
- Produces:
  - **`applyMove(eventId, itemId, placement, deps) -> Promise<{plan?: Plan,
    error?: unknown, reloaded: boolean}>`**
    - `deps = {placeItem, getPlan}`, injiziert.
    - Bei `ApiError` mit Code `stale`: per `getPlan` neu laden und
      `{plan, error, reloaded: true}` zurückgeben.
  - **`PlannerGrid`** bekommt die Props `onOpenPlace(item)` und
    `preview?: PlanItem[]`. Beide nutzt Task 9.

**Seite**

`PageHeader` mit `intro`, Englisch als Key: „Schedule accepted sessions and breaks.
Drag them or move them with the keyboard; conflicts are flagged, never blocked.“

Bei `stale` zeigt die Seite `errorText(error)`. Auf Deutsch heißt das: „Jemand anderes
hat diesen Punkt gerade geändert. Der Plan wurde neu geladen.“

**Raster**
- Reiter je Plantag. Die Zeitachse reicht von `day.start` bis `day.end`, mit
  `PX_PER_MINUTE`.
- Je Raum eine Spalte. Darüber liegt die Zone „Plenum (alle Räume)“. Plenare Punkte
  reichen über alle Spalten.
- Ein Punkt außerhalb der Tageszeit wird an den Rand geklemmt angezeigt und trägt die
  Warnung.

**Karten**
- Inhalt:
  - Titel;
  - „von–bis“;
  - Beitragende;
  - Track-Farbe.
- Jede Karte:
  - hat `id="plan-item-<id>"`;
  - ist fokussierbar;
  - hat einen Knopf „Einplanen…“, der `onOpenPlace` aufruft.
- Bei Warnungen zeigt sie das Symbol `TriangleAlert` aus `lucide-react`. Die Texte
  stehen als `title` und als `sr-only`.

**Ziehen**
- `DndContext` mit zwei Sensoren:
  - `PointerSensor` (`activationConstraint: {distance: 5}`);
  - `KeyboardSensor`.
- Ziele: die Raumspalten des aktiven Tags und die Plenumszone.
- Die Startzeit ergibt sich aus `minutesFromOffset`. Gemessen wird die Oberkante der
  gezogenen Karte relativ zum Ziel.
- Wohin ein Punkt fällt:
  - Eine Pause wird immer plenar.
  - Eine Session in der Plenumszone wird plenar.
- Tastatur:
  - Der `coordinateGetter` rechnet `keyboardStep` in Pixel um: x aus den
    `droppableRects` der Raumspalten, y über `PX_PER_MINUTE`.
  - Per Tastatur sind nur eingeplante Karten ziehbar (Entscheidung 4).
- `accessibility.announcements` laufen über i18n und nennen Titel, Raum und Uhrzeit.

**Liste „Noch nicht eingeplant“** (rechts)
- Inhalt: angenommene, uneingeplante Sessions und Pausen mit Dauer.
- Ein Filter nach Track.
- Die Einträge lassen sich mit der Maus ziehen und haben einen Knopf „Einplanen…“.

**Leiste „Hinweise (n)“**
- Sie ist aufklappbar.
- Ein Klick wechselt den Tag-Reiter und setzt den Fokus auf die Karte.

- [ ] **Step 1: Tests in `applyMove.test.ts`**
  - Erfolg: `plan` kommt aus `placeItem`, `reloaded: false`.
  - `stale`: `getPlan` wird aufgerufen, Ergebnis `reloaded: true` mit dem Fehler.
  - Andere Fehler: kein Neuladen, der Fehler wird weitergereicht.
- [ ] **Step 2: Fehlschlag sehen** mit `npm test`.
- [ ] **Step 3: Implementieren.**
- [ ] **Step 4: Prüfen.**
  - `npm test`, `npx tsc -b` und `npm run check:dialogs` sind grün.
  - `npm run build && npm run check:bundle` ist grün, ohne `@dnd-kit` im öffentlichen
    Bundle.
  - Der Importgrenzen-Test ist grün.
- [ ] **Step 5: Commit** `feat(frontend): Programmplaner mit Raster, Ziehen und Hinweisen`

---

### Task 9: Dialoge: Einplanen, Pause/Session, Räume & Tracks, Takt, Tage entfernen

**Files:**
- Create:
  - `frontend/src/pages/events/program/PlaceDialog.tsx`
  - `frontend/src/pages/events/program/NewItemDialog.tsx`
  - `frontend/src/pages/events/program/RoomsTracksDialog.tsx`
  - `frontend/src/lib/programDays.ts` und `programDays.test.ts`
- Modify:
  - `frontend/src/pages/events/EventProgram.tsx`
  - `frontend/src/pages/events/EventEditor.tsx` (Rückfrage beim Speichern)
  - `frontend/src/locales/de/translation.json`

**Interfaces:**
- **`removedDatesWithItems(oldDays: {date: string}[], newDays: {date: string}[],
  placedByDate: Record<string, number>) -> number`:**
  - Summiert die eingeplanten Punkte an den Daten, die wegfallen.
- **Dialog „Einplanen…“:**
  - Felder:
    - Tag (Select);
    - Uhrzeit (Select aus `timeOptions`). Eine gespeicherte Zeit, die nicht in der
      Liste steht, kommt als zusätzliche Option hinzu.
    - „Raum“ (Select) oder „Plenum (alle Räume)“. Bei Pausen steht fest „Plenum“.
  - Knöpfe:
    - „Speichern“ ruft `applyMove`.
    - „Aus dem Plan nehmen“ fragt per `useConfirm` nach und schickt dann alle
      Platzierungswerte als `null`.
    - „Abbrechen“.
- **Dialoge „Pause hinzufügen“ und „Session anlegen“:**
  - Felder:
    - Titel (de/en);
    - Dauer;
    - Tag und Uhrzeit, optional. Bei Pausen ist der Tag Pflicht.
  - Ablauf:
    1. `createItem`.
    2. Wenn ein Tag gewählt ist: `placeItem` mit der `version` aus der Antwort.
- **Dialog „Räume & Tracks“:**
  - Zwei Listen mit Anlegen, Umbenennen, Reihenfolge und Löschen.
  - Umbenennen auf Deutsch und Englisch mit Übersetzungsvorschlag, wie bei den Tracks
    in `EventContributions`.
  - Bei Tracks zusätzlich die Farbe.
  - Raum löschen:
    - Rückfrage per `useConfirm` mit der Zahl seiner eingeplanten Punkte: „Dieser Raum
      hat {{count}} eingeplante Punkte. Sie kommen zurück in ‚Noch nicht
      eingeplant'.“
    - Bei 0 Punkten eine einfache Rückfrage.
- **Takt:** Ein Select in der Kopfzeile mit 5, 10 und 15 Minuten. Er ruft
  `patchPlan` auf.
- **`EventEditor`:**
  - Wenn `removedDatesWithItems(...) > 0`: vor dem Speichern eine Rückfrage per
    `useConfirm`: „An den entfernten Tagen sind {{count}} Punkte eingeplant. Sie
    kommen zurück in ‚Noch nicht eingeplant'.“
  - Bei „Abbrechen“ wird nicht gespeichert.

- [ ] **Step 1: Tests in `programDays.test.ts`**
  - Kein Tag entfernt: 0.
  - Ein Tag mit 3 Punkten entfernt: 3.
  - Ein verschobenes Datum zählt als entfernt.
- [ ] **Step 2: Fehlschlag sehen.**
- [ ] **Step 3: Implementieren.**
- [ ] **Step 4: Prüfen.**
  - `npm test`, `tsc -b` und `check:dialogs` sind grün.
  - `check:bundle` ist nach dem Build grün.
- [ ] **Step 5: Commit** `feat(frontend): Dialoge zum Einplanen, Räume und Takt`

---

### Task 10: Vorschau des Vorschlags, Veröffentlichen, Vortragende informieren

**Files:**
- Modify:
  - `frontend/src/pages/events/EventProgram.tsx`
  - `frontend/src/locales/de/translation.json`
- Create:
  - `frontend/src/lib/suggestionPreview.ts`
  - `frontend/src/lib/suggestionPreview.test.ts`

**Interfaces:**
- **`previewItems(plan: Plan, s: Suggestion) -> PlanItem[]`:**
  - Kopien der vorgeschlagenen Punkte mit `date`, `start_time` und `room` aus dem
    Vorschlag und `plenary: false`.
  - Unbekannte IDs werden übersprungen.
- **„Vorschlag machen“:**
  - `getSuggestion` holt den Vorschlag. Die Vorschau geht als `preview` an
    `PlannerGrid`; diese Karten sind gestrichelt und nicht ziehbar.
  - Ein Hinweis nennt die Zahl der Vorschläge. Darunter steht „Passt nicht: …“ mit den
    Titeln.
  - „Übernehmen“ ruft `applySuggestion` mit den Einträgen samt `version` auf.
  - „Verwerfen“ blendet die Vorschau aus.
  - Bei `stale`: neu laden, Vorschau verwerfen, `errorText` zeigen.
  - Solange die Vorschau zu sehen ist, ist Ziehen gesperrt.
- **„Programm veröffentlichen“ bzw. „Veröffentlichung zurücknehmen“:**
  - Rückfrage per `useConfirm`. Der Text sagt, dass die öffentliche Ansicht mit einem
    späteren Update kommt.
  - Ein Badge zeigt „Veröffentlicht“ oder „Nicht veröffentlicht“.
- **„Vortragende über Zeiten informieren (n)“:**
  - Bei n = 0 deaktiviert.
  - Ablauf:
    1. Rückfrage per `useConfirm`.
    2. `notifySchedule`.
    3. Meldung „{{count}} Mails verschickt“.
    4. Neu laden.

- [ ] **Step 1: Tests in `suggestionPreview.test.ts`**
  - Die Werte aus dem Vorschlag werden übernommen.
  - Punkte, die nicht im Vorschlag stehen, sind nicht enthalten.
  - Unbekannte IDs werden übersprungen.
- [ ] **Step 2: Fehlschlag sehen.**
- [ ] **Step 3: Implementieren.**
- [ ] **Step 4: Prüfen.**
  - `npm test`, `tsc -b` und `check:dialogs` sind grün.
  - `check:bundle` ist nach dem Build grün.
- [ ] **Step 5: Commit** `feat(frontend): Vorschlag, Veröffentlichen und Vortragende informieren`

---

### Task 11: Dokumentation, Demo-Daten, Nachlese

**Files:**
- Create:
  - `website/anleitung/programm.md`
  - `docs/superpowers/plans/2026-12-04-ticketbar-plan-3-planer-nachlese.md`
- Modify:
  - `website/mkdocs.yml`: Navigation, nach „Beiträge“.
  - `website/anleitung/beitraege.md`: Verweis auf den Planer.
  - `backend/events/management/commands/seed_demo.py`
- Test: `backend/events/tests/test_seed_demo.py`

**Inhalt:**
- **`programm.md`:**
  - Vorbereitung: Räume und Tracks anlegen, Pausen zuerst setzen, den Takt wählen.
  - Einplanen:
    - mit der Maus ziehen;
    - per Tastatur: Leertaste nimmt auf, Pfeile bewegen, Leertaste legt ab, Escape
      bricht ab;
    - über „Einplanen…“.
  - Die fünf Hinweise in Klartext.
  - Vorschlag, Veröffentlichen, die Markierung „geändert“ und Vortragende
    informieren.
  - Was bei gleichzeitigem Bearbeiten passiert.
  - Was beim Löschen von Räumen und Tagen passiert.
  - Dass die öffentliche Programmansicht mit einem späteren Update kommt.
- **`seed_demo`:** Die Veranstaltung `design-sprint` (zwei Tage) bekommt idempotent:
  - zwei Räume und zwei Tracks;
  - je Tag eine eingeplante Mittagspause;
  - drei angenommene Sessions, davon eine uneingeplant.
- **Nachlese:** Gliederung wie in Teilplan 2:
  - Was gebaut wurde;
  - Entscheidungen;
  - Offen;
  - Prüfungen.

- [ ] **Step 1: Test** `test_seed_demo_idempotent_program`: Zwei Läufe ergeben gleich
  viele Räume und Punkte.
- [ ] **Step 2: Fehlschlag sehen.**
- [ ] **Step 3: Implementieren und Doku schreiben.**
- [ ] **Step 4: Prüfen.**
  - Volle Suite:
    - Backend-Tests;
    - ruff;
    - `makemigrations --check`;
    - `npm test`;
    - `tsc -b`;
    - `check:dialogs`;
    - `check:bundle` nach dem Build.
  - `mkdocs build --strict`.
  - Die Verwaltung braucht eine Anmeldung über Keycloak. Ist die Sichtprüfung nicht
    möglich, steht das in der Nachlese.
- [ ] **Step 5: Commit** `docs: Anleitung Programmplaner und Nachlese Teilplan 3`
