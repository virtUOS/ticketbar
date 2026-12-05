# ticketBAR Teilplan 4 Öffentliches Programm – Nachlese

Stand: 2026-12-05. Branch `feature/programm-oeffentlich`.

## Was gebaut wurde

- **Öffentliche Programm-API** `GET /api/public/events/<slug>/program/`:
  - Die Daten stammen aus `program/public_program.py`, die Sichtbarkeitsregeln aus
    `program/visibility.py`.
  - Gezeigt werden nur angenommene und eingeplante Punkte. Eine Einreichung
    erscheint erst, wenn die Entscheidung mitgeteilt ist. Sessions des Teams und
    Pausen erscheinen sofort.
  - Zeiten kommen als Ortszeit `"HH:MM"`. Ein Ende nach Mitternacht steht z. B.
    als `"25:00"`.
  - „geändert“ gilt 24 Stunden nach `changed_at`.
  - Die Antwort trägt `Cache-Control: no-cache`.
  - Bei unveröffentlichtem Programm kommt 200 mit `published: false`. Bei nicht
    öffentlicher Veranstaltung kommt 404.
- **Schalter `program`** in der öffentlichen Veranstaltung und in öffentlichen
  Seiten. Er steuert den Reiter „Programm“ zwischen Übersicht und Seiten.
- **„Meine Anmeldung“:**
  - Angenommene und mitgeteilte Beiträge zeigen Tag, Uhrzeit und Raum, sobald das
    Programm veröffentlicht ist und die Veranstaltung öffentlich ist.
  - Darunter steht der Link „Gesamtprogramm“.
- **Programmseite** `/e/<slug>/program` und Einbettung
  `/embed?event=<slug>&view=program`:
  - Tagreiter (Pfeiltasten) und Trackfilter.
  - Breit ein Raster mit den Räumen als Spalten, schmal eine Liste.
  - Punkte klappen auf zu Kurzfassung und Beitragenden mit Einrichtung.
  - Ein leerer Tag zeigt einen Hinweis.
  - Rasterlogik als reine Funktionen in `src/public/lib/program.ts`. Die
    Überlappungslogik des Planers (`laneColumns`) wird mitbenutzt.
- **Einbettungscode:** `EmbedCode` bietet „Programm“ an, mit dem Hinweis, dass es
  erst nach dem Veröffentlichen erscheint.
- **Doku:** `programm.md` (Abschnitt „Öffentliches Programm“), `einbinden.md`,
  `meine-anmeldung.md`.
- **Demo-Daten:** `seed_demo` veröffentlicht das Demo-Programm.

## Entscheidungen während der Umsetzung

1. **Raster nach 5-Minuten-Zeilen:**
   - Überlappung wird auf den gerundeten Zeilen bestimmt. Zwei Punkte, die sich
     nur in einer gerundeten Zeile berühren, stehen deshalb nebeneinander.
   - Ein Raum bekommt so viele Teilspalten wie das kgV seiner Lane-Zahlen.
2. **Gemischte Gruppen:**
   - Überlappt ein Plenumspunkt mit anderen Punkten, wird die ganze
     zusammenhängende Gruppe zu einer Zelle über alle Spalten.
   - Die Punkte stehen darin nebeneinander, jeweils mit Raumetikett.
3. **Zeilen wachsen mit dem Inhalt** (`minmax(0.375rem, auto)`). Aufgeklappte
   Details schneiden nichts ab. Das Raster ist dafür nicht streng maßstäblich.
4. **Trackfilter:** Plenumspunkte ohne Track bleiben sichtbar. Alle anderen Punkte,
   auch Pausen mit Track, nur beim passenden Track.
5. **`router.tsx`** exportiert die Routenliste. So lässt sich die Reihenfolge
   (`/e/:slug/program` vor `/e/:slug/:page`) testen.
6. **Kein Lazy-Loading:** Das Bundle liegt bei 103781 B gzip von 122880 B.
7. **Screenreader:** Im Raster werden Raum und Track für Screenreader genannt,
   weil sie dort nur über Spalte und Farbpunkt sichtbar sind.

## Offen / bewusst gelassen

- Schlägt nach einem Sprachwechsel das Neuladen fehl, bleibt die alte Ansicht ohne
  Fehlermeldung stehen.
- `einbinden.md` spricht vom Raster, eingebettet erscheint auf schmalen Seiten aber
  die Liste.
- Im Raster gibt es keine Legende der Trackfarben. Der Trackname steht im Filter
  und in der Liste.
- Die Tagreiter kennen Pos1 und Ende nicht.
- Die eingebettete Programmansicht hat keinen Link zurück zur Veranstaltungsliste,
  wie die eingebettete Hinweisseite.
- Für die Zeitzeile unter „Meine Anmeldung“ und den leeren Tag gibt es keinen
  Komponententest. Die Logik dahinter ist getestet.

## Prüfungen

- **Backend:** 1043 Tests, ruff.
- **Frontend:** vitest 534 Tests, `tsc -b`, `check:dialogs`.
- **Bundle:** `check:bundle` 103781 B gzip.
- **Website:** `mkdocs build --strict`.
- **Prüfablauf:**
  - Jede Aufgabe wurde einzeln geprüft.
  - Eine Korrekturrunde gab es bei Aufgabe 4: Der Raum wurde im Raster nicht
    vorgelesen.
  - Die Gesamtprüfung fand zwei wichtige Punkte:
    - Aufgeklappte Details standen außerhalb der Karte.
    - Ein leerer Tag zeigte keinen Hinweis.
  - Dazu kamen eine falsche Doku zum Trackfilter und die fehlende Prüfung auf eine
    öffentliche Veranstaltung bei der Platzierung. Alles ist behoben und
    nachgeprüft.
- **Sichtprüfung im Browser:**
  - `/e/design-sprint/program` breit und mit 375 px Breite.
  - Tagreiter, Aufklappen und leerer Tag.
  - Einbettung mit `view=program` und die Links der Reiter in der Einbettung.
  - Die Verwaltung (Einbettungscode) wurde nicht im Browser geprüft.
