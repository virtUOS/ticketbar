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
11. **Übertrag aus Aufgabe 7:** Das Begrenzen der Startzeit auf den Tag
    (`clampStart`) und das Sortieren nach Beginn (`sortByStart`) wurden in
    Aufgabe 8 erledigt.

### Entscheidungen der Gesamtprüfung

12. **„Vortragende informieren“ erst nach mitgeteilter Entscheidung** (wichtiger
    Befund 2): Ein Beitrag zählt nur, wenn `decision_notified_at` gesetzt ist.
    Eine Zeitmail darf nie vor der (noch umkehrbaren) Annahme hinausgehen, Mails
    sind nicht rückholbar. Vortragende erfahren ihre Zeit also erst, nachdem
    ihnen die Entscheidung mitgeteilt wurde.
13. **Takt ab Mitternacht auch in den Auswahllisten** (wichtiger Befund 1):
    `timeOptions` beginnt bei der ersten Taktzeit ab Tagesbeginn; eine
    gespeicherte Zeit außerhalb des aktuellen Takts wird im Dialog durch die
    nächste Taktzeit ersetzt, mit Hinweis.
14. **Überlappende Karten nebeneinander:** Karten derselben Spalte (oder
    überlappende Plenumspunkte), die sich zeitlich überschneiden, teilen sich die
    Breite wie in einer Kalender-Tagesansicht (`laneColumns`). Damit bleibt jede
    Karte erreichbar. Weil eine Karte so nicht mehr an der linken Spaltenkante
    beginnt, liest die Spaltenwahl die Kante abzüglich des Versatzes beim Start
    des Ziehens (`homeShift`).
15. **`@dnd-kit/utilities` bleibt:** Die Installation war im Plan vorgegeben;
    das Entfernen über npm im Container hätte die Lockdatei umgewälzt. Kosten:
    eine ungenutzte Abhängigkeit.
16. **`seed_demo`:** überspringt das Programm nur, wenn schon Punkte da sind,
    nutzt vorhandene Räume und Tracks weiter und läuft atomar; so bekommt auch
    eine Entwicklungs-DB mit drei Tagen und Resten eines abgebrochenen Laufs ihr
    Programm.

## Offen / bewusst gelassen

- **Öffentliche Programmansicht:** Sie kommt mit dem nächsten Teilplan.
  „Veröffentlichen“ und die Markierung „geändert“ haben bis dahin keine sichtbare
  Wirkung.
- **Kleinere Punkte aus Aufgabe 8:**
  - Der Hinweis nach einem veralteten Stand behauptet das Neuladen, auch wenn es
    fehlschlug; der englische Text ist nicht auf den deutschen abgestimmt und
    wird vom Vorschlag mitbenutzt.
  - Die Ansage nach dem Ablegen kommt vor der Antwort des Servers.
  - Das Label der Karte nennt Raum und Beitragende nicht; Plenumskarten liegen
    außerhalb der Gruppe und in der Tab-Reihenfolge.
  - Die Größe der Ziehvorschau kommt vom Quellelement, nicht von der Dauer.
  - Es fehlt ein Komponententest für den veralteten Stand.
- **Kleinere Punkte aus Aufgabe 9:** „Räume & Tracks“ lädt nach einer
  abgebrochenen Rückfrage trotzdem neu. `COLOR_NAMES` und `TrackDot` kommen von
  Seite zu Seite aus `EventContributions`.
- **Pflichtmeldung im Titelfeld:** Die deutsche Übersetzung der Paketmeldung
  „A value in {{language}} is required.“ steht jetzt im Katalog. Die übrigen
  Editoren (Veranstaltung, Beiträge, Seiten) geben zusätzlich den Hinweis „Der
  deutsche Titel ist Pflicht.“ mit und zeigen damit zwei deutsche Zeilen; nur der
  Dialog „Neu“ im Planer wurde bereinigt. Weitere Paketschlüssel des
  `TranslatableField` fehlen im deutschen Katalog.
- **Tastaturziehen in einem Hintergrund-Tab:** In einem verborgenen
  Browserfenster gingen Tasten verloren, die schneller kamen als die Aktivierung
  des Ziehens. In einem sichtbaren Fenster wurde das nicht geprüft.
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

- **Backend:** 1017 Tests, ruff, `makemigrations --check`.
- **Frontend:** 507 Tests (vitest, 45 Dateien), `tsc -b`, `check:dialogs`.
- **Bundle:** 98455 B gzip gegen 122880 B Budget, nach `npm run build`.
- **Website:** `mkdocs build --strict` mit den festgelegten Versionen
  (mkdocs 1.6.1, Material 9.8.2) ohne Warnungen.
- **Prüfablauf:**
  - Jede Aufgabe wurde einzeln geprüft. Korrekturrunden brauchten:
    - Aufgabe 4: Politur nach der Freigabe;
    - Aufgabe 6: drei kleine Punkte;
    - Aufgabe 8: die Spalte beim Ziehen;
    - Aufgabe 9: veraltete Zahl in der Tage-Rückfrage;
    - Aufgabe 10: die Vorschau blendete eingeplante Punkte aus.
  - Gesamtprüfung: „bereit nach Korrekturen“ mit zwei wichtigen Befunden
    (Takt in den Auswahllisten, „Vortragende informieren“ vor der Entscheidung),
    dazu der Absturz von `seed_demo` auf einer bestehenden Entwicklungs-DB,
    überlappende Karten und kleinere Punkte; alle in einer Korrekturrunde
    erledigt.
- **Sichtprüfung:** Der Verwaltungsplaner wurde im Browser mit dem lokalen
  Login `admin-demo` ausprobiert:
  - Ziehen aus der Liste landet unter dem Zeiger;
  - Tastatur: Aufnehmen, Verschieben, Ablegen und Rückkehr des Fokus
    funktionieren;
  - eine gleichzeitige Änderung ergibt den Hinweis auf den veralteten Stand, der
    Plan wird neu geladen, nichts geht verloren;
  - Dialog „Pause hinzufügen“ und Hinweisleiste;
  - Vorschau des Vorschlags mit gestrichelten Karten und „Übernehmen“;
  - Rückfrage beim Veröffentlichen mit Fokus auf „Abbrechen“.

  Nach der Korrekturrunde wurden zusätzlich nebeneinanderstehende Karten (Raum
  und Plenum) angesehen und per Tastatur zwischen Spalten und im Plenum
  verschoben. Dabei fiel auf, dass die Ziehvorschau 16 px unter der Karte lag
  (Rand aus `space-y-4`) und die Ablagezeit beim Tastaturziehen um einen Takt
  verschob; behoben. Ziehen mit der Maus nach der Korrekturrunde und das
  automatische Scrollen wurden nicht erneut geprüft.
