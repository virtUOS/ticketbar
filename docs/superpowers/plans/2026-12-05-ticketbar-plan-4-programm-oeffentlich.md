# ticketBAR Teilplan 4: Öffentliches Programm – Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:**
- Nach „Programm veröffentlichen“ sehen alle das Programm unter `/e/<slug>/program`.
- Dasselbe Programm gibt es eingebettet unter `/embed?event=<slug>&view=program`.
- Wer einen angenommenen Beitrag hat, sieht unter „Meine Anmeldung“ Tag, Uhrzeit und
  Raum.

**Architecture:**
- **Backend:**
  - Ein neues Modul `program/public_program.py` liefert die Daten und die Ansicht
    `GET /api/public/events/<slug>/program/`.
  - Die öffentliche Veranstaltung und die öffentlichen Hinweisseiten melden mit
    einem Schalter `program`, ob es ein Programm gibt. Damit erscheint der Reiter
    „Programm“.
  - Die Beiträge unter „Meine Anmeldung“ bekommen ein Feld `placement`.
- **Frontend (öffentliches Bundle):**
  - Reine Funktionen in `src/public/lib/program.ts`: Tagesraster, Spalten und
    Filter.
  - Seite `src/public/pages/ProgramPage.tsx`:
    - breit ein Raster mit den Räumen als Spalten;
    - schmal eine Liste.
  - Die Überlappungslogik des Planers (`laneColumns` in `src/lib/planner.ts`) wird
    generisch gemacht und mitbenutzt. Es entsteht kein zweiter Algorithmus.
- **Verwaltung:** `EmbedCode` bietet den Einbettungscode für das Programm an.

**Tech Stack:** Django 5.2, DRF 3.18, modeltranslation; React 18, react-router;
vitest.

**Spec:** `docs/superpowers/specs/2026-12-04-ticketbar-programm-design.md`.

Für diesen Teilplan gelten:
- **Ziel 8.**
- **Abschnitte:**
  - „Öffentliches Programm“;
  - aus „Hinweisseiten“ die Reiterreihenfolge und die Einbettung;
  - aus „Einreichung“ der Satz zu Tag, Uhrzeit und Raum nach dem Veröffentlichen.
- **Festlegungen:** 6 (`no-cache`), 8 (Ortszeit), 9 (Sprachrückfall) und 10
  (Routen).

Teilplan 3 (Planer) ist gemergt (main `2096fed`).

## Entscheidungen beim Planen (Ergänzungen zur Spezifikation)

1. **Nicht mitgeteilte Entscheidungen bleiben unsichtbar.**
   - Öffentlich erscheint ein Punkt nur, wenn alles gilt:
     - `status="accepted"`;
     - eingeplant;
     - `decided_at` ist leer (vom Team angelegt, auch Pausen) oder
       `decision_notified_at` ist gesetzt.
   - So erfährt niemand aus dem Programm von einer Annahme, bevor die Mail
     verschickt ist. Das ist dieselbe Regel wie `_shown_status` in Teilplan 2.
2. **Unveröffentlichtes Programm einer öffentlichen Veranstaltung: 200 statt 404.**
   - Die API antwortet mit `published: false` und leeren Listen.
   - Die Seite zeigt dann „Das Programm ist noch nicht veröffentlicht.“
   - Grund: Ein Einbettungscode, der vor dem Veröffentlichen in TYPO3 steht, soll
     eine verständliche Meldung zeigen und keinen Fehler.
   - Bei einer nicht öffentlichen oder unbekannten Veranstaltung bleibt es bei 404
     `not_found`.
3. **Schalter `program`** in der öffentlichen Veranstaltung und in öffentlichen
   Seiten:
   - Er ist wahr, wenn das Programm veröffentlicht ist und mindestens einen
     sichtbaren Punkt hat.
   - Ein veröffentlichtes, aber leeres Programm bekommt keinen Reiter.
4. **`changed` rechnet der Server.** Das Feld ist wahr, wenn
   `now - changed_at < 24 h`. So spielt die Uhr des Browsers keine Rolle.
5. **Zeiten als Ortszeit-Text.**
   - Alle Zeiten kommen als `"HH:MM"` in Europe/Berlin und das Datum als
     `"YYYY-MM-DD"`.
   - Das Frontend reicht sie nie durch `Date` (keine Zeitzonenverschiebung).
   - Ein Ende nach Mitternacht kommt als `"24:30"` usw., wie bei `plan_days`.
6. **Kein Lazy-Loading vorab.**
   - Die Programmseite wird zunächst statisch importiert. Der Spielraum beträgt
     etwa 24 KiB gzip.
   - Wird `check:bundle` rot, wird `ProgramPage` per `React.lazy` geladen.
   - `check-bundle.mjs` bleibt unverändert. Das Budget gilt laut CLAUDE.md für den
     Einstieg.
7. **`EmbedCode` bietet den Programmcode immer an,** mit dem Hinweis „Zeigt das
   Programm, sobald es veröffentlicht ist.“
   - Die Verwaltungs-API bekommt dafür kein neues Feld.
   - Der Veranstaltungszustand im Editor muss nach dem Veröffentlichen im Planer
     nicht nachgezogen werden.
8. **Raumname unter „Meine Anmeldung“** steht in der Anmeldesprache, mit Rückfall
   (`services.text_in`). Das ist dieselbe Regel wie beim Titel.
9. **Demo-Daten:** `seed_demo` setzt beim Anlegen des Demo-Programms
   `program_published=True`. So gibt es eine öffentliche Ansicht zum Ausprobieren.

## Global Constraints

- **Konventionen:**
  - SPDX-Header in jeder neuen Datei.
  - Commit-Trailer genau `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
  - `package-lock.json` nicht von npm umschreiben lassen. Es werden keine
    Abhängigkeiten hinzugefügt.
- **Sichtbarkeit:**
  - Öffentlich nur, wenn `event_is_public(event)` gilt (`program/services.py`).
  - Sonst 404 `{"code": "not_found"}`, nie 403.
- **Niemals öffentlich:**
  - `internal_note`, `status`, `version`, `submitted_by`, `consent_at`,
    `decided_at`, `decision_notified_at`, `notified_placement`;
  - Anmeldungs-IDs, `own`, Mailadressen;
  - nicht angenommene oder nicht eingeplante Punkte.
- **Ein GET ändert nie Zustand.**
- **Cache:** Die Programm-API antwortet mit `Cache-Control: no-cache`. Es gibt kein
  Polling.
- **Sprache:**
  - `?lang=de|en` wie bei den anderen öffentlichen Ansichten (`_request_language`).
  - Titel, Kurzfassung, Raum- und Tracknamen fallen bei leerem Feld auf die andere
    Sprache zurück (`services.text_in(obj, field, lang)`).
- **Öffentliches Bundle:**
  - Importgrenze: nie aus `src/pages`, `src/components`, `src/api/manage.ts`,
    `src/session.ts`. Der Test `src/public/imports.test.ts` erzwingt das.
  - `src/lib/*` ist erlaubt.
  - Fetch mit `credentials: "omit"` über das vorhandene `request<T>()` in
    `src/public/api.ts`.
  - Budget 120 KiB gzip: `npm run build && npm run check:bundle`.
  - Texte in `src/public/locales/de.json` und `en.json`, Englisch als Schlüssel.
- **Verwaltung:**
  - Texte in `src/locales/de/translation.json`.
  - Fehler über `errorText`.
  - Keine Browser-Dialoge.
- **Reiter:** Reihenfolge Übersicht, Programm (falls `program`), dann die
  öffentlichen Seiten.
- **Befehle:**
  - `docker compose exec backend python manage.py test`
  - `docker compose exec backend sh -c "pip install -q ruff==0.14.14 && ruff check ."`
  - `docker compose exec frontend npx tsc -b`
  - `docker compose exec frontend npm test`
  - `docker compose exec frontend npm run check:dialogs`
  - `docker compose exec frontend sh -c "npm run build && npm run check:bundle"`

## Review Focus

Der Planer blockiert nie. Deshalb trifft das öffentliche Raster auf jede dieser
Eingaben.

1. **Zwei Punkte überlappen im selben Raum (Warnung 2).**
   - Erwartung: Beide stehen lesbar nebeneinander, keiner verdeckt den anderen.
   - Test: Task 3 (`dayGrid`, Fall Überlappung).
2. **Ein Plenumspunkt (z. B. eine Pause) liegt neben Raumpunkten.**
   - Erwartung: Er geht über alle Raumspalten.
   - Überlappt er mit einem Raumpunkt, werden beide geteilt dargestellt. Nichts wird
     verdeckt.
   - Test: Task 3.
3. **Ein Punkt liegt außerhalb der Tageszeiten oder reicht über Mitternacht
   (Warnung 4).**
   - Erwartung: Das Raster wächst mit und schneidet nichts ab.
   - Test: Task 3 (Bereich aus Punkten und Tag).
4. **Ein Titel oder Raumname ist nur in einer Sprache gepflegt.**
   - Erwartung: Der Rückfall auf die andere Sprache, nie ein leeres Feld.
   - Test: Task 1 (Programm-API) und Task 2 (Raum unter „Meine Anmeldung“).
5. **Eine angenommene Einreichung ist noch nicht mitgeteilt.**
   - Erwartung: Sie fehlt im öffentlichen Programm und unter „Meine Anmeldung“.
   - Team-Sessions und Pausen erscheinen trotzdem.
   - Test: Task 1 und Task 2.

---

### Task 1: Öffentliche Programm-API und Schalter `program`

**Files:**
- Create:
  - `backend/program/visibility.py`: `visible_items`, `is_publicly_visible`,
    `has_public_program`. Importiert nur Modelle, damit `public.py` und
    `public_program.py` es ohne Importkreis nutzen.
  - `backend/program/public_program.py`: `public_program_payload` und
    `PublicProgramView` (importiert `public_pages` aus `public.py`).
  - `backend/program/test_public_program.py`
- Modify:
  - `backend/registrations/urls.py`: Route
    `events/<slug:slug>/program/` vor `events/<slug:slug>/pages/…`.
  - `backend/registrations/serializers.py`: `public_event()` bekommt `"program"`.
    Der Import erfolgt lokal wie bei `public_pages`.
  - `backend/program/public.py`:
    - `_page_payload(event, page, pages, program)` bekommt den Schalter.
    - `PublicPageView` reicht `has_public_program(event)` durch.
    - `RegistrationPageView` reicht `False` durch.

**Interfaces:**
- Produces (in `program/visibility.py`):
  - `visible_items(event) -> QuerySet[Item]`:
    - Bedingungen:
      - angenommen;
      - eingeplant;
      - Entscheidung 1;
      - nur bei `event.program_published`.
    - Lädt `room`, `track` und `contributors` vor.
    - Die Bedingung „eingeplant“ steht im Filter: `date`, `start_time` gesetzt und
      `room` oder `plenary`.
  - `is_publicly_visible(item) -> bool`: dieselbe Regel für einen einzelnen Punkt
    (ohne Blick auf `program_published`). `visible_items` und Task 2 nutzen sie bzw.
    ihr Filter-Gegenstück; ein Test prüft, dass beide übereinstimmen.
  - `has_public_program(event) -> bool`: `event.program_published` und
    `visible_items(event).exists()`.
- Produces (in `program/public_program.py`):
  - `public_program_payload(event, lang, now) -> dict` in genau dieser Form:

    ```json
    {
      "event": {"slug": "…", "title": "…"},
      "pages": [{"slug": "…", "title": "…"}],
      "published": true,
      "days": [{"date": "2027-10-05", "start": "09:00", "end": "17:30"}],
      "rooms": [{"id": 1, "name": "Raum 1"}],
      "tracks": [{"id": 3, "name": "Methoden", "color": "blue"}],
      "items": [{
        "id": 7, "kind": "session", "title": "…", "abstract": "…",
        "date": "2027-10-05", "start": "10:00", "end": "11:00",
        "room": 1, "plenary": false, "track": 3,
        "contributors": [{"name": "…", "affiliation": "…"}],
        "changed": false
      }]
    }
    ```

    - `days`:
      - Die Plantage aus `planning.plan_days` mit `start` und `end` als
        `"HH:MM"`. Ein Ende über 24 Uhr bleibt, z. B. `"25:00"`.
      - Dazu kommt jedes Datum eines Punkts, das kein Plantag ist, mit
        `start`/`end` = `null`.
      - Nach Datum sortiert.
    - `rooms`: alle Räume in der Reihenfolge `position, id`.
    - `tracks`: nur Tracks, die ein sichtbarer Punkt nutzt.
    - `items`:
      - sortiert nach `date`, `start`, Plenum zuerst, Raumposition, `id`;
      - `end` = Beginn + Dauer als `"HH:MM"`, auch über `"24:00"` hinaus;
      - `room` ist `null` bei Plenum.
    - `published: false`: `days`, `rooms`, `tracks` und `items` sind leer. `pages`
      ist trotzdem gefüllt.
    - `pages`: `public_pages(event)`, also die aktive Sprache unter
      `translation.override(lang)`.
  - `PublicProgramView(_PublicView)`:
    - `get(request, slug)`.
    - 404, wenn die Veranstaltung nicht in `_public_events()` liegt.
    - Antwort mit `response["Cache-Control"] = "no-cache"`.
- Produces (bestehende Nutzlasten):
  - `public_event(event)["program"]: bool`
  - die Seitennutzlast `["program"]: bool`

- [ ] **Step 1: Tests schreiben** in `backend/program/test_public_program.py`:
  - `test_unknown_or_hidden_event_404`: Entwurf, `locked_by_admin` und
    unbekannter Slug ergeben jeweils 404 `{"code": "not_found"}`.
  - `test_unpublished_program_200_empty`: `program_published=False` mit
    eingeplanten Punkten ergibt 200, `published is False` und `items == []`.
  - `test_only_accepted_placed_and_announced`:
    - Sichtbar sind:
      - eine Team-Session (`decided_at=None`);
      - eine Pause;
      - eine angenommene, mitgeteilte Einreichung.
    - Unsichtbar sind:
      - eine angenommene, nicht mitgeteilte Einreichung (`decided_at` gesetzt,
        `decision_notified_at=None`);
      - ein uneingeplanter Punkt;
      - je ein Punkt mit `submitted`, `rejected` und `withdrawn`.
  - `test_item_keys_exact`: `set(item) == {"id","kind","title","abstract","date",
    "start","end","room","plenary","track","contributors","changed"}`, und
    `set(contributor) == {"name","affiliation"}`.
  - `test_top_level_keys_exact`: `{"event","pages","published","days","rooms",
    "tracks","items"}`.
  - `test_language_fallback`:
    - Punkt nur mit `title_de`, Raum nur mit `name_en`.
    - Mit `?lang=en` kommt der deutsche Titel, mit `?lang=de` der englische
      Raumname.
  - `test_times_local_and_past_midnight`:
    - Ein Punkt um 23:30 mit 90 Minuten hat `end == "25:00"`.
    - `start` ist Ortszeit, kein UTC.
  - `test_changed_within_24h`: `changed_at = now - 23h` ergibt `True`,
    `now - 25h` ergibt `False`, `None` ergibt `False`.
  - `test_days_include_item_dates_outside_plan`:
    - Ein Punkt hat ein Datum, das kein Plantag ist (direkt in der DB gesetzt).
    - Dieser Tag steht mit `start is None` in `days`.
  - `test_tracks_only_used`: Ein Track ohne sichtbaren Punkt fehlt.
  - `test_visible_items_matches_helper`: Für alle Punkte des Falls oben gilt
    `item in visible_items(event)` genau dann, wenn `is_publicly_visible(item)`
    (bei veröffentlichtem Programm).
  - `test_cache_control_no_cache`
  - `test_get_does_not_write`: `Item.updated_at` und die Anzahl der
    `TimelineEntry` bleiben unverändert.
  - `test_public_event_program_flag`:
    - unveröffentlicht ergibt `False`;
    - veröffentlicht ohne sichtbaren Punkt ergibt `False`;
    - veröffentlicht mit Punkt ergibt `True`.
    - Dasselbe gilt für die Nutzlast einer öffentlichen Seite.
- [ ] **Step 2: Fehlschlag sehen**:
  `docker compose exec backend python manage.py test program.test_public_program`.
- [ ] **Step 3: Implementieren:**
  - `public_program.py` mit den Funktionen aus *Interfaces*.
  - Die Route in `registrations/urls.py`.
  - Die Schalter in `public_event` und `_page_payload`.
  - Zeiten mit `planning._minutes` / `planning._hhmm` rechnen. Die Hilfsfunktionen
    nicht kopieren, sondern importieren.
- [ ] **Step 4: Prüfen:** volle Backend-Suite und ruff.
- [ ] **Step 5: Commit** `feat(program): öffentliche Programm-API`.

---

### Task 2: Tag, Uhrzeit und Raum unter „Meine Anmeldung“

**Files:**
- Modify:
  - `backend/program/public.py`:
    - `_item_payload` bekommt `"placement"`.
    - `submissions_payload` lädt `room` vor (`select_related("track",
      "submitted_by", "room")`).
- Test: `backend/program/test_public_contributions.py`

**Interfaces:**
- Consumes: `is_publicly_visible(item)` aus `program/visibility.py` (Task 1 (nicht neu formulieren).
- Produces:
  - Jeder Beitrag in `submissions.items` trägt
    `placement: {"date": "YYYY-MM-DD", "start": "HH:MM", "end": "HH:MM",
    "room": str | None, "plenary": bool} | None`.
  - Der Wert ist nur gesetzt, wenn gilt:
    - `event.program_published`;
    - der Punkt ist öffentlich sichtbar, nach derselben Regel wie Task 1.
  - Sonst ist er `None`.
  - `room` ist der Raumname in `registration.language` mit Rückfall, `None` bei
    Plenum.

- [ ] **Step 1: Tests:**
  - `test_placement_shown_when_published_and_announced`: angenommen, mitgeteilt,
    eingeplant und veröffentlicht. `placement` hat `date`, `start`, `end` und den
    Raumnamen.
  - `test_placement_hidden_unpublished`: dasselbe mit `program_published=False`
    ergibt `None`.
  - `test_placement_hidden_until_decision_notified`: `decision_notified_at=None`
    ergibt `None`, der Status bleibt `submitted`.
  - `test_placement_plenary_room_none`
  - `test_placement_room_language_fallback`: Anmeldesprache `en`, der Raum hat nur
    `name_de`. Ergebnis ist der deutsche Name.
- [ ] **Step 2: Fehlschlag sehen.**
- [ ] **Step 3: Implementieren.**
- [ ] **Step 4: Prüfen:** volle Backend-Suite und ruff.
- [ ] **Step 5: Commit** `feat(program): Platzierung unter „Meine Anmeldung“`.

---

### Task 3: Frontend-Grundlagen: API, Typen, reine Funktionen, Reiter

**Files:**
- Create:
  - `frontend/src/public/lib/program.ts`
  - `frontend/src/public/lib/program.test.ts`
- Modify:
  - `frontend/src/lib/planner.ts`: `laneColumns` wird generisch. Bestehende Tests
    bleiben grün.
  - `frontend/src/public/api.ts`: `getProgram`.
  - `frontend/src/public/lib/tabs.ts`, `tabs.test.ts`: Programmreiter und
    `view`.
  - `frontend/src/public/lib/form.ts`: `PublicEvent.program?: boolean`.
  - `frontend/src/public/lib/contribution.ts`: `ContributionItem.placement`.

**Interfaces:**
- Consumes: Nutzlasten aus Task 1 und Task 2.
- Produces:
  - `laneColumns<T extends { id: number; start_time: string | null; duration_minutes: number }>(items: T[], range?: (item: T) => [number, number]): Map<number, LaneSlot>`.
    Nur die Typen ändern sich, das Verhalten nicht. `program.ts` bildet
    `ProgramItem` vorher auf `{ id, start_time: start, duration_minutes: toMinutes(end) - toMinutes(start) }`
    ab.
  - In `program.ts`:
    - Typen `ProgramDay`, `ProgramRoom`, `ProgramTrack`, `ProgramItem` und
      `ProgramData`, genau nach der Form aus Task 1.
    - `toMinutes(hhmm: string): number`, auch für `"25:00"` (= 1500). Darf aus
      `src/lib/planner.ts` re-exportiert werden.
    - `itemsOfDay(data: ProgramData, date: string, track: number | null): ProgramItem[]`.
      Filtert nach Datum und Track (`null` = alle). Plenumspunkte bleiben bei
      einem Trackfilter nur, wenn sie keinen Track haben oder den gewählten.
    - `dayRange(day: ProgramDay, items: ProgramItem[]): { start: number; end: number }`.
      Minimum und Maximum aus Tageszeiten und Punkten, auf volle halbe Stunden
      nach außen gerundet.
    - `dayGrid(items: ProgramItem[], rooms: ProgramRoom[], range: { start: number; end: number }): DayGrid`
      mit `DayGrid = { columns: { room: ProgramRoom | null; span: number }[]; cells: GridCell[] }`
      und `GridCell = { items: ProgramItem[]; rowStart: number; rowEnd: number; colStart: number; colSpan: number }`
      (Gitterlinien 1-basiert, ohne die Zeitspalte; die Seite addiert sie):
      - **Zeilen:** eine je 5 Minuten ab `range.start`;
        `rowStart = floor((start - range.start) / 5) + 1`,
        `rowEnd = ceil((end - range.start) / 5) + 1`, mindestens `rowStart + 1`.
      - **Spalten je Raum:** Überlappungsgruppen eines Raums kommen aus
        `laneColumns`. Der Raum bekommt `span = kgV` der Lane-Zahlen seiner Gruppen
        (ohne Überlappung 1). Ein Punkt in Lane `l` von `n` hat
        `colSpan = span / n` und `colStart = Raumbeginn + l * span / n`.
      - **Plenum ohne Überlappung:** eine Zelle über alle Spalten.
      - **Gemischte Gruppe:** Überlappt ein Plenumspunkt mit Raumpunkten (oder mit
        einem anderen Plenumspunkt), wird die ganze zusammenhängende Gruppe zu
        *einer* Zelle über alle Spalten, von ihrem frühesten Beginn bis zum spätesten
        Ende. `items` enthält dann alle Punkte der Gruppe nach Beginn; die Seite
        stellt sie in der Zelle nebeneinander dar, mit Raumetikett.
      - Ohne Raum (`rooms` leer) gibt es eine Spalte `{ room: null, span: 1 }`.
      - **Invariante:** Zwei Zellen, deren Zeilenbereiche sich überschneiden, haben
        disjunkte Spaltenbereiche.
    - `roomsOfDay(rooms: ProgramRoom[], items: ProgramItem[]): ProgramRoom[]`:
      Räume mit mindestens einem Punkt an dem Tag, in der Ursprungsreihenfolge.
      Gibt es nur Plenumspunkte, ist das Ergebnis `[]` (dann eine Spalte, siehe
      `dayGrid`).
    - `defaultDay(days: ProgramDay[], items: ProgramItem[], today: string): string | null`:
      `today`, wenn es ein Tag mit Punkten ist; sonst der erste Tag mit Punkten;
      sonst der erste Tag; ohne Tage `null`. Die Seite übergibt `today` als Datum in
      Europe/Berlin (vorhandenes `TIME_ZONE` aus `src/public/lib/format.ts`).
    - `formatProgramDay(date: string, lang: string): string`, z. B. „Di., 5. Okt.“
      bzw. „Tue, Oct 5“.
      - `Intl.DateTimeFormat` mit `timeZone: "UTC"` auf `Date.UTC(y, m-1, d)`, damit
        sich das Datum nie verschiebt.
    - `TRACK_DOT: Record<string, string>`: Klassen je Trackfarbe. Darf
      `TRACK_SWATCH` aus `src/lib/contributions.ts` wiederverwenden.
  - `getProgram(slug: string, lang: string): Promise<ProgramData>` in `api.ts`.
  - `eventTabs(pages, base, embedQuery?, lang?, program = false): EventTab[]`:
    - Ist `program` gesetzt, folgt nach der Übersicht der Reiter
      `{ key: "program", label: null, href }`.
    - Ohne Seiten und ohne Programm ist das Ergebnis `[]` wie bisher.
    - Mit Programm und ohne Seiten gibt es zwei Reiter.
    - Standalone ist der href `/e/<slug>/program`.
    - Eingebettet ist er `/embed?event=<slug>&view=program&…`. Für alle Reiter
      werden `event`, `page` und `view` aus der übernommenen Query entfernt.
      Reihenfolge: `event`, dann `page` oder `view`, dann der Rest.
  - `ContributionItem.placement: { date: string; start: string; end: string; room: string | null; plenary: boolean } | null`.

- [ ] **Step 1: Tests schreiben** in `program.test.ts` und `tabs.test.ts`:
  - `dayGrid`, Überlappung im selben Raum: zwei Punkte 10:00–11:00 und 10:30–11:30
    in Raum A (Räume A, B) ergeben `columns[0].span == 2`, die Zellen
    `colStart` 1 und 2 mit `colSpan` 1, Raum B `colStart` 3.
  - `dayGrid`, Gruppen mit 2 und 3 Lanes im selben Raum ergeben `span == 6` für
    diesen Raum.
  - `dayGrid`, Plenum neben Räumen: eine Pause 12:00–13:00 bei Räumen A und B (ohne
    Überlappung) ergibt eine Zelle mit `colStart: 1` über alle Spalten.
  - `dayGrid`, gemischte Gruppe: Pause 12:00–13:00 und Raumpunkt 12:30–13:30 in A
    ergeben *eine* Zelle mit beiden Punkten, Zeilen von 12:00 bis 13:30, über alle
    Spalten.
  - `dayGrid`, Zeilen: Bereich ab 09:00, Punkt 09:02–09:09 ergibt `rowStart 1`,
    `rowEnd 3`; Punkt 09:00–09:01 ergibt `rowEnd 2`.
  - `dayGrid`, Invariante: für ein gemischtes Beispiel (drei Räume, zwei
    Überlappungen, eine Pause) überschneiden sich zeitgleiche Zellen nie in den
    Spalten.
  - `defaultDay`: heute mit Punkten → heute; heute ohne Punkte → erster Tag mit
    Punkten; keine Punkte → erster Tag; keine Tage → `null`.
  - `dayRange`: Tag 09:00–17:00 und Punkt 23:30–25:00 ergeben `{start: 540, end: 1500}`.
  - `dayRange`, Tag mit `start: null`: der Bereich nur aus den Punkten.
  - `itemsOfDay` mit Trackfilter: ein Plenum ohne Track bleibt, ein Punkt mit einem
    anderen Track fällt weg.
  - `roomsOfDay`: Räume ohne Punkt fallen weg, die Reihenfolge bleibt.
  - `formatProgramDay("2027-10-05", "de")` enthält `5.` und `Okt`. Das gilt in jeder
    Zeitzone. Der Test setzt keine TZ und verlässt sich auf `timeZone: "UTC"`.
  - Tabs: `eventTabs([], "x", undefined, "de", true)` ergibt zwei Reiter, die Keys
    `""` und `"program"`, und den href `/e/x/program?lang=de`.
  - Tabs eingebettet, von Programm zu Übersicht: Die Query
    `event=x&view=program&organizer=o&lang=de` ergibt beim Übersichtsreiter
    `/embed?event=x&organizer=o&lang=de`, ohne `view`.
  - Tabs eingebettet, von Programm zu Seite: `/embed?event=x&page=anfahrt&organizer=o&lang=de`.
  - Tabs eingebettet, von Seite zu Programm: Die Query `event=x&page=anfahrt&lang=de`
    ergibt beim Programmreiter `/embed?event=x&view=program&lang=de`.
  - Die vorhandenen Tests zu `laneColumns` und `eventTabs` bleiben unverändert grün.
- [ ] **Step 2: Fehlschlag sehen:** `docker compose exec frontend npm test`.
- [ ] **Step 3: Implementieren.**
- [ ] **Step 4: Prüfen:** `npm test`, `tsc -b`.
- [ ] **Step 5: Commit** `feat(public): Grundlagen der Programmansicht`.

---

### Task 4: Programmseite, Route, Einbettung, Reiter

**Files:**
- Create: `frontend/src/public/pages/ProgramPage.tsx`
- Modify:
  - `frontend/src/public/router.tsx`: `{ path: "/e/:slug/program", element: <ProgramRoute /> }`
    vor `/e/:slug/:page`.
  - `frontend/src/public/pages/EmbedPage.tsx`: `view=program`.
  - `frontend/src/public/components/EventTabs.tsx`:
    - neue Prop `program: boolean`;
    - das Label des Programmreiters ist `t("Program")`.
  - `frontend/src/public/pages/EventPage.tsx`: `program={event.program ?? false}`.
  - `frontend/src/public/pages/InfoPage.tsx`: `program={data.program}`.
  - Der Typ `InfoPageData` bekommt `program: boolean`.
  - `frontend/src/public/locales/de.json`, `en.json`.

**Interfaces:**
- Consumes: alles aus Task 3.
- Produces:
  - `ProgramPage({ slug, variant }: { slug: string; variant: "page" | "embed" })`.
  - In `EmbedPage` gilt diese Vorrangregel:
    - `page` gesetzt: `InfoPage`;
    - sonst `view === "program"`: `ProgramPage`;
    - sonst: `EventPage`.

**Verhalten:**
- **Laden:**
  - Lädt mit `getProgram(slug, lang)` neu, wenn sich Sprache oder Slug ändern.
  - `variant="page"` nutzt `PageLayout`, `variant="embed"` nutzt `EmbedLayout`. Das
    ist dasselbe Muster wie in `InfoPage`.
- **Oben:**
  - `EventTabs` mit `active="program"` und `program`. Der Wert ist `true`, wenn
    `published` gilt und Punkte vorhanden sind.
  - Danach `h1` „Programm“ und darunter der Titel der Veranstaltung.
- **Leere Zustände:**
  - Bei `published: false` erscheint der Hinweis „The program has not been published
    yet.“
  - Bei einem veröffentlichten, leeren Programm erscheint „The program is still
    empty.“
- **404:** „Program not found“ mit derselben Darstellung wie „Page not found“ in
  `InfoPage`.
- **Tagreiter:**
  - Ab zwei Tagen gibt es eine Reiterleiste: `role="tablist"`, Pfeiltasten links und
    rechts, `aria-selected`.
  - Vorauswahl über `defaultDay` (Task 3).
  - Die Wahl steht nicht in der URL.
- **Trackfilter:**
  - Nur, wenn `tracks.length > 0`.
  - Eine `<select>`-Auswahl „All tracks“ / Trackname.
- **Breit** (`md:` und mehr):
  - CSS-Grid aus `dayGrid`: eine Zeitspalte, dann die Spalten aus `columns`
    (Raumköpfe über `span` Spalten); Lage jeder Zelle über `grid-row`/`grid-column`.
  - Zeilen: `grid-template-rows: repeat(n, minmax(0.375rem, auto))`. Inhalt, der
    nicht passt (kurzer Punkt, aufgeklappte Details), macht die betroffenen Zeilen
    höher; alle Spalten bleiben zeitlich bündig. Das Raster ist also nicht streng
    maßstäblich, schneidet aber nie etwas ab.
  - Uhrzeiten in der Zeitspalte zur vollen halben Stunde.
  - Die Rasterbreite hat ein Minimum von `min-w-[10rem]` je Raum. Bei vielen Räumen
    scrollt der Rasterbereich waagerecht (`overflow-x-auto`), die Seite selbst
    nicht.
- **Schmal** (unter `md:`):
  - Eine chronologische Liste mit Zeit, Titel und den Etiketten Raum (oder
    „Plenary“) und Track.
  - Beide Darstellungen sind im DOM und werden per CSS umgeschaltet. Es gibt kein
    `matchMedia`.
- **Punkt:**
  - Ein `<button aria-expanded>` mit Zeit, Titel, Trackpunkt und dem Etikett
    „changed“, wenn `changed` gilt.
  - Aufgeklappt zeigt er die Kurzfassung als Klartext mit `whitespace-pre-line`,
    außerdem „Name (Einrichtung)“ je beitragender Person.
  - Pausen ohne Kurzfassung und ohne Beitragende sind nicht aufklappbar. Sie sind
    dann ein `<div>`.
  - Raster und Liste stehen beide im DOM: IDs für `aria-controls` tragen je
    Darstellung ein eigenes Präfix (`grid-`/`list-`), damit sie eindeutig bleiben.
- **Einbettung:**
  - Höhenänderungen (Aufklappen, Tagwechsel, Filter) meldet der vorhandene
    `ResizeObserver` in `embed.ts`.
  - Es ist nichts zusätzlich nötig. Prüfen, ob der Beobachter am Wurzelelement
    hängt.
- **Neue Texte** (de/en):
  - „Program“
  - „All tracks“
  - „Track“
  - „Plenary“
  - „changed“
  - „Program not found“
  - „The program has not been published yet.“
  - „The program is still empty.“
  - „Days“
  - „Show details“
  - „Hide details“

- [ ] **Step 1: Test** in `src/public/embed.test.ts` oder einem neuen
  `src/public/pages/program.test.ts`, soweit ohne DOM möglich:
  - Die Routenreihenfolge: `/e/x/program` trifft `ProgramRoute`, nicht `InfoRoute`.
    Geprüft wird über `matchRoutes` aus react-router mit der exportierten
    Routenliste. Ist sie nicht exportiert, wird sie es.
  - `locales.test.ts` deckt die neuen Schlüssel ab. Er prüft, dass de und en gleich
    viele Schlüssel haben.
- [ ] **Step 2: Fehlschlag sehen.**
- [ ] **Step 3: Implementieren.**
- [ ] **Step 4: Prüfen:**
  - `npm test`, `tsc -b`, `check:dialogs`.
  - `npm run build && npm run check:bundle`. Die Größe in den Commit schreiben.
  - Ist das Budget überschritten: Entscheidung 6, also `ProgramPage` per
    `React.lazy` laden, und erneut prüfen.
- [ ] **Step 5: Commit** `feat(public): Programmansicht unter /e/<slug>/program und als Einbettung`.

---

### Task 5: Platzierung unter „Meine Anmeldung“ und Einbettungscode

**Files:**
- Modify:
  - `frontend/src/public/components/ContributionList.tsx`
  - `frontend/src/public/locales/de.json`, `en.json`
  - `frontend/src/lib/embedCode.ts`, `embedCode.test.ts`
  - `frontend/src/pages/events/EmbedCode.tsx`
  - `frontend/src/locales/de/translation.json`

**Interfaces:**
- Consumes:
  - `ContributionItem.placement` (Task 3);
  - `formatProgramDay` (Task 3).
- Produces:
  - `programSnippet(origin: string, slug: string, title: string, lang: EmbedLang): string`.
  - Query `event=<slug>&view=program&lang=<lang>`.
  - iframe-Titel `"Programm: <title>"` bzw. `"Program: <title>"`.

**Verhalten:**
- **`ContributionList`:**
  - Unter der Zeile mit Status und Dauer steht bei `placement` eine weitere Zeile:
    `formatProgramDay(date) · start–end · Raum`. Bei Plenum steht dort `t("Plenary")`.
  - Dazu kommt ein Link „Full program“ auf `/e/<slug>/program?lang=<lang>`.
    - Der Slug steht in `MyRegistration`.
    - Ist er in `ContributionList` nicht verfügbar, wird er als Prop durchgereicht.
- **`EmbedCode`:**
  - Ein dritter Baustein „Program“ nach „This event“.
  - Der Hinweis „Shows the program once it is published.“
  - Neue Verwaltungstexte stehen in `translation.json`.

- [ ] **Step 1: Tests** in `embedCode.test.ts`:
  - `programSnippet("https://t.example/", "conf-27", "Konferenz <27>", "de")` enthält
    `src="https://t.example/embed?event=conf-27&view=program&lang=de"`.
  - Der Titel ist escaped: `title="Programm: Konferenz &lt;27&gt;"`.
  - Englisch ergibt `title="Program: …"`.
- [ ] **Step 2: Fehlschlag sehen.**
- [ ] **Step 3: Implementieren.**
- [ ] **Step 4: Prüfen:** `npm test`, `tsc -b`, `check:dialogs`, Build und
  `check:bundle`.
- [ ] **Step 5: Commit** `feat: Programmzeit unter „Meine Anmeldung“ und Einbettungscode fürs Programm`.

---

### Task 6: Dokumentation, Demo-Daten, Nachlese

**Files:**
- Create: `docs/superpowers/plans/2026-12-05-ticketbar-plan-4-programm-oeffentlich-nachlese.md`
- Modify:
  - `website/anleitung/programm.md`:
    - Abschnitt „Öffentliches Programm“ mit Adresse, Reitern, Trackfilter,
      Handyansicht, „geändert“ und der Regel für noch nicht mitgeteilte
      Entscheidungen.
    - Der Satz „kommt mit einem späteren Update“ entfällt.
  - `website/anleitung/einbinden.md`: der Programmcode.
  - `website/anleitung/meine-anmeldung.md`: Tag, Uhrzeit und Raum bei angenommenen
    Beiträgen.
  - `backend/events/management/commands/seed_demo.py`: Entscheidung 9.
- Test: `backend/events/tests/test_seed_demo.py`

- [ ] **Step 1: Test** `test_seed_demo_publishes_program`: Nach dem Lauf gilt
  `program_published` für die Demo-Veranstaltung, und `has_public_program(event)`
  ist wahr.
- [ ] **Step 2: Fehlschlag sehen.**
- [ ] **Step 3: Implementieren und Doku schreiben.**
- [ ] **Step 4: Prüfen:**
  - **Volle Suite:**
    - Backend-Tests, ruff, `makemigrations --check`;
    - `npm test`, `tsc -b`, `check:dialogs`;
    - `check:bundle` nach dem Build;
    - `mkdocs build --strict`.
  - **Sichtprüfung im Browser:** Eine bestehende Entwicklungsdatenbank hat das
    Demo-Programm schon (`_program` überspringt dann); dort vorher im Planer
    „Programm veröffentlichen“ klicken oder `program_published` per Shell setzen.
    - `/e/design-sprint/program`: breit und schmal (375 px), Tagreiter,
      Trackfilter, Aufklappen.
    - `/embed?event=design-sprint&view=program` und die Reiterwechsel in der
      Einbettung.
  - **Nachlese:** gegliedert wie in Teilplan 2 und 3.
- [ ] **Step 5: Commit** `docs: Anleitung öffentliches Programm und Nachlese Teilplan 4`.
