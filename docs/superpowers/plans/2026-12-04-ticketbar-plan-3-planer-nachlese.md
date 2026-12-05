# ticketBAR Teilplan 3 Planer und Vorschlag – Nachlese

Stand: 2026-12-05. Branch `feature/planer`, nicht gemergt, nicht gepusht.

## Was gebaut wurde

- **Modelle** in `program`: `Room` und für `Item` die Felder `date`, `start_time`,
  `room`, `plenary`, `version`, `changed_at` und `notified_placement`. Pausen
  gehören immer zum Plenum. Die Veranstaltung bekommt `program_published` und den
  Takt `program_snap_minutes` (5, 10 oder 15). `program/placement.py` hält die
  Hilfen zum Einplanen und zum Vermerk „zuletzt geändert“.
- **Planungskern ohne Django** in `program/engine/`:
  - `conflicts.check` liefert die fünf Hinweise: Person doppelt, Pause, Raum,
    außerhalb des Tages, Anmeldung beendet;
  - `suggest.suggest` verteilt unbesetzte Sessions auf freie Plätze.
- **Verwaltungs-API** (`program/planning.py`, `manage/views/planning.py`):
  Plan lesen, einzelnen Punkt einplanen oder herausnehmen, Vorschlag berechnen,
  Vorschlag gesammelt übernehmen, Veröffentlichen, Takt, Räume und
  „Vortragende informieren“. Jeder Schreibzugriff hält zuerst die Sperre der
  Veranstaltung, dann die der Punkte, und prüft den Änderungsstand (`version`).
- **Mail „Beitrag eingeplant“:** Sie entsteht wie alle Mails aus einem
  Verlaufseintrag (`contribution_scheduled`) und geht nur, wenn sich der Platz seit
  der letzten Mail geändert hat. Sessions des Teams, Pausen und beendete
  Anmeldungen bekommen keine.
- **Planer** im Reiter „Programm“ (`EventProgram.tsx`, `pages/events/program/`):
  - Raster mit Tagesauswahl, Räumen als Spalten und Plenum links;
  - Ziehen mit der Maus, Tastaturpfad (Leertaste, Pfeile, Escape) mit Ansagen;
  - Dialog „Einplanen…“ als dritter Weg, dazu „Pause hinzufügen“, „Neue Session“,
    „Räume & Tracks“ und der Takt;
  - Hinweisleiste, Vorschau des Vorschlags mit gestrichelten Karten,
    „Übernehmen“ und „Verwerfen“, „Programm veröffentlichen“ und
    „Vortragende über Zeiten informieren (n)“;
  - Rückfragen beim Löschen eines Raums und beim Entfernen von Tagen nennen die
    Zahl der betroffenen Punkte.
- **Doku:** Kapitel `website/anleitung/programm.md`, Verweis in `beitraege.md`,
  Navigationseintrag. `seed_demo` legt für den Design Sprint zwei Räume, zwei
  Tracks, je Tag eine Mittagspause und drei angenommene Sessions an, davon eine
  noch nicht eingeplant.

## Entscheidungen während der Umsetzung

1. **Arbeitsort:** Alles lief im Hauptverzeichnis auf `feature/planer`, ohne
   zusätzliches Worktree, weil der Docker-Stack dieses Verzeichnis einbindet.
2. **Reihenfolge der Hinweise:** Sie folgt der Aufgabe 2 (Person, Pause, Raum,
   außerhalb, Anmeldung). Die Liste der globalen Vorgaben zählt nur auf.
3. **Doppelte Ids bei „Übernehmen“:** Sie ergeben 400 `invalid`; die Prüfung
   stimmt zu.
4. **Fehlende Version:** Sie wird wie eine veraltete behandelt (409). Der Client
   lädt dann den Plan neu.
5. **Plenum links statt „oberhalb“:** Für das Ablegen braucht das Plenum die
   Zeitachse. Die Prüfung war einverstanden.
6. **Spalte beim Ziehen:** Maßgeblich ist die Spalte unter dem Zeiger
   (`pickLane`), nicht die linke Kante der Karte. Das war der wichtige Befund aus
   der Prüfung von Aufgabe 8.
7. **Verhalten beim Entfernen von Tagen:** Die Rückfrage braucht eine frische
   Zahl der eingeplanten Punkte (`placed_by_date`) und hat deshalb einen eigenen
   Verhaltenstest, obwohl die Aufgabe nur `programDays.test.ts` nannte.
8. **Vorschau:** Entgegen dem Plantext zeigt sie die eingeplanten Punkte weiter,
   nur die Vorschläge sind gestrichelt. Nur so lässt sich der Vorschlag am
   bestehenden Plan beurteilen. Einplanen, neue Punkte und Räume sind während der
   Vorschau gesperrt.
9. **Veröffentlichen:** Es setzt nur eine Markierung und hat bis zur öffentlichen
   Programmansicht keine sichtbare Wirkung. Die Rückfrage sagt das. Die Anleitung
   auch.
10. **Markierung „geändert“:** `changed_at` wird nur bei veröffentlichtem Programm
    gesetzt. Im Planer wird sie noch nicht angezeigt.

## Offen / bewusst gelassen

- **Öffentliche Programmansicht:** Sie kommt mit dem nächsten Teilplan.
  „Veröffentlichen“ und die Markierung „geändert“ haben bis dahin keine sichtbare
  Wirkung.
- **Planer noch nicht im Browser erprobt.** Die Verwaltung braucht eine
  Anmeldung über Keycloak, deshalb ist die Sichtprüfung offen. Es gab nur Tests
  mit jsdom. Vor dem Mergen muss jemand Ziehen, Tastatur und das
  automatische Scrollen im Browser durchspielen.
- **Kleinere Punkte aus Aufgabe 8:**
  - Der Hinweis nach einem veralteten Stand behauptet das Neuladen, auch wenn es
    fehlschlug; der englische Text ist nicht auf den deutschen abgestimmt und
    wird vom Vorschlag mitbenutzt.
  - Die Ansage nach dem Ablegen kommt vor der Antwort des Servers.
  - Überlappende Karten liegen übereinander statt nebeneinander.
  - Das Label der Karte nennt Raum und Beitragende nicht; Plenumskarten liegen
    außerhalb der Gruppe und in der Tab-Reihenfolge.
  - Die Größe der Ziehvorschau kommt vom Quellelement, nicht von der Dauer.
  - Es fehlt ein Komponententest für den veralteten Stand.
- **Kleinere Punkte aus Aufgabe 9:** „Räume & Tracks“ lädt nach einer
  abgebrochenen Rückfrage trotzdem neu. `COLOR_NAMES` und `TrackDot` kommen von
  Seite zu Seite aus `EventContributions`. Der Dialog „Neu“ prüft einen leeren
  Titel nicht im Browser.
- **Kleinere Punkte aus Aufgabe 10:** Es gibt keine Komponententests für
  „Übernehmen“ und „Vortragende informieren“.
- **Aus den Aufgaben 1, 3 und 6:**
  - Das Herausnehmen setzt `changed_at` auch bei Punkten mit Datum, aber ohne
    Platz, und verlangt, dass der Aufrufer die Sperre hält.
  - Ein Takt von 0 oder weniger ist nicht abgefangen, kommt aber nur aus den
    drei festen Auswahlwerten.
  - In Tests fehlen zwei Fälle: zwei Personen mit offenem Status, und der Raum
    vorgezogen bei Vorschlägen.
  - Ein Punkt über Mitternacht wird nicht gesondert behandelt, und `updated_at`
    ändert sich beim Setzen von `notified_placement`.

## Prüfungen

- **Backend:** 1012 Tests, ruff, `makemigrations --check`.
- **Frontend:** (nach Gesamtprüfung) vitest, `tsc -b`, `check:dialogs`.
- **Bundle:** (nach Gesamtprüfung) gzip gegen 122880 B Budget, nach `npm run build`.
- **Website:** `mkdocs build --strict` mit den festgelegten Versionen
  (mkdocs 1.6.1, Material 9.8.2) ohne Warnungen.
- **Prüfablauf:**
  - Jede Aufgabe wurde einzeln geprüft. Korrekturrunden brauchten:
    - Aufgabe 4: Politur nach der Freigabe;
    - Aufgabe 6: drei kleine Punkte;
    - Aufgabe 8: die Spalte beim Ziehen;
    - Aufgabe 9: veraltete Zahl in der Tage-Rückfrage;
    - Aufgabe 10: die Vorschau blendete eingeplante Punkte aus.
  - Gesamtprüfung: (nach Gesamtprüfung)
- **Sichtprüfung:** Der Planer wurde noch nicht im Browser geprüft (siehe „Offen“).
  Die Anleitung beschreibt, was der Code tut, nicht, was jemand am Bildschirm
  gesehen hat.
