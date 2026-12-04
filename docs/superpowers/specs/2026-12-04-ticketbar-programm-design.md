# ticketBAR – Programm, Einreichungen und Hinweisseiten (Design)

Stand: 2026-12-04, Entwurf. Branch `feature/programm`.

## Warum

Indico aus der Academic Cloud wird zum 01.01.2027 abgeschaltet. Eine dreitägige
wissenschaftliche Tagung im Oktober 2027 in der Schloss-Aula hatte damit geplant,
und ConfTool kommt nicht infrage. Auch die regelmäßig mitorganisierten
Opencast-Konferenzen brauchen ein Programm, später zusätzlich eine Unconference.

Die Anmeldung kann ticketBAR schon. Was fehlt:
- Seiten, die das Programm und weitere Hinweise zeigen (Anfahrt, Hotels,
  Barrierefreiheit). Sie sollen eigenständig und als Einbettung in die Uni-Website
  funktionieren.
- Angemeldete sollen Beiträge einreichen können. Das Team wählt Beiträge aus und
  plant sie in einem Zeitplan ein.

## Ziele

1. **Hinweisseiten je Veranstaltung:**
   - Beliebig viele Seiten mit Titel, formatiertem Text, Reihenfolge und zwei
     Sprachen.
   - Eine Seite ist öffentlich oder nur für Angemeldete. Letzteres ist z. B. für
     Hotel-Kontingentlinks gedacht.
2. **Einreichung:** Angemeldete reichen über „Meine Anmeldung“ einen oder mehrere
   Beiträge ein. Sie können sie bearbeiten oder zurückziehen, solange noch nicht
   entschieden ist.
3. **Auswahl:** Das Team nimmt Beiträge an oder lehnt sie ab und teilt die
   Entscheidungen gesammelt per Mail mit. Eine Begutachtung findet nicht statt.
4. **Eigene Programmpunkte:** Das Team legt selbst Sessions an (Keynotes, Begrüßung)
   und auch Pausen. Vortragende müssen dafür nicht angemeldet sein.
5. **Planungshilfe:**
   - Ein Zeitplan je Tag mit den Räumen als Spalten.
   - Pausen legt das Team meist zuerst an; sie bilden das Raster.
   - Sessions kommen per Drag-and-Drop oder per Tastatur aus der Liste „Noch nicht
     eingeplant“ an ihren Platz.
6. **Vorschlag:** Ein Knopf verteilt die noch nicht eingeplanten Sessions auf freie
   Lücken. Das Ergebnis erscheint als Vorschau, die das Team übernimmt oder
   verwirft.
7. **Warnungen statt Verbote:** Planungskonflikte werden markiert, aber nie
   blockiert. Ein Konflikt liegt vor, wenn
   - eine Person in zwei gleichzeitigen Sessions steht,
   - sich Sessions im selben Raum überschneiden,
   - eine Session in eine Pause oder über das Tagesende hinaus reicht,
   - eine vortragende Person ihre Anmeldung storniert hat.
8. **Öffentliches Programm:**
   - Wird erst nach „Programm veröffentlichen“ sichtbar.
   - Hat Tage als Reiter, parallele Sessions nebeneinander und einen Filter nach
     Track.
   - Ist eigenständig und eingebettet nutzbar und auf dem Handy lesbar.
   - Bleibt immer auf dem aktuellen Stand. Kürzlich geänderte Sessions sind
     markiert.

## Nicht-Ziele (dieses Projekt)

- Keine Begutachtung durch Gutachtende (Punkte, Kommentare, Anonymität). Sie kommt
  in einem eigenen späteren Schritt.
- Keine Unconference-Besonderheiten (Einreichen vor Ort, Planwand für den Beamer).
  Sie kommen in einem eigenen späteren Schritt und bauen auf diesem Modell auf.
- Keine Teilnahmegebühren und keine Bezahlung.
- Keine Anmeldung zu einzelnen Sessions (z. B. platzbeschränkte Workshops).
- Kein persönlicher Zeitplan, keine Favoriten, keine Kalenderdatei je Session.
- Kein Datei-Upload (Folien, Volltexte) und keine eigenen Konten für Vortragende.
- Keine Raumbuchung über das Uni-System.

## Anti-Ziele (das wäre ein Fehlschlag, auch wenn es technisch läuft)

- Der Planer verhindert eine Planung, die das Team bewusst so will. Konflikte sind
  Hinweise, keine Sperren.
- Der Planer ist nur mit der Maus bedienbar.
- Nicht angenommene oder abgelehnte Beiträge oder interne Notizen werden öffentlich
  sichtbar.
- Ein Zug im Planer geht durch ein gleichzeitiges Bearbeiten im Team verloren, ohne
  dass es jemand merkt.
- Das öffentliche Bundle sprengt das Budget von 120 KiB gzip.
- Das Team muss Slots vorab definieren, bevor es planen kann.

## Rahmenbedingungen (aus dem Projekt, siehe CLAUDE.md)

- Ein GET ändert nie Zustand. Einreichen, Zurückziehen und Entscheiden geschieht nur
  per POST, PATCH oder DELETE.
- Jede Mail entsteht aus einem Verlaufseintrag (`tl:<id>`).
- Fehler im UI laufen über `errorText`, Rückfragen über `useConfirm()`.
- Jede Seite hat ein `intro`.
- Für das öffentliche Bundle gilt die Importgrenze, und es fetcht mit
  `credentials: "omit"`.
- Nur `/embed` darf eingebettet werden.
- Teilnehmerdaten gehören zur jeweiligen Veranstaltung.
- Zweisprachige Inhalte laufen über modeltranslation, mit dem bestehenden Knopf
  „Übersetzungsvorschlag“ (LibreTranslate).

## Ansätze

**Zeitraster:**
- **Freie Zeiten im Takt (gewählt).** Eine Session beginnt zu jeder Uhrzeit und
  rastet im Takt der Veranstaltung ein (5, 10 oder 15 Minuten). Ihre Länge ist ihre
  Dauer. Pausen gelten für alle Räume, und die Lücken zwischen ihnen dienen dem
  Vorschlag als Slots.
  - Vorteil: Unterschiedliche Längen passen nebeneinander, es muss nichts vorab
    definiert werden, und das Umplanen ist leicht. Das ist wichtig für die spätere
    Unconference.
  - Nachteil: Überschneidungen sind möglich, werden aber markiert.
- **Festes Slot-Raster (verworfen).** Slots werden vorab angelegt, und eine Session
  belegt genau einen Slot × Raum.
  - Vorteil: aufgeräumter, und der Vorschlag ist einfacher.
  - Nachteil: Unterschiedliche Längen passen schlecht, und spontanes Umplanen ist
    mühsam.

**Drag-and-Drop:**
- **dnd-kit (gewählt).** Die Bibliothek bringt Tastatursteuerung und Ansagen für
  Bildschirmleser mit. Sie kostet etwa 15 KiB, aber nur im Verwaltungsteil.
- **Selbst gebaut (verworfen).** Es entsteht keine Abhängigkeit, aber die gesamte
  Barrierefreiheit müssten wir selbst bauen.

Beides hat der Auftraggeber so gewählt.

## Entwurf

### Datenmodell (neue App `program`)

- **`Page`** (Hinweisseite):
  - Felder: `event`, `slug` (eindeutig je Veranstaltung), `title`*, `body`*
    (bereinigtes HTML wie `Event.description`), `position`.
  - `visibility`: `public` | `registered`.
  - `is_published`.
  - Der Slug `program` ist reserviert.
- **`Room`**: `event`, `name`*, `position`.
  - Räume gibt es je Veranstaltung. Der Veranstaltungsort (`Venue`) bleibt, wie er
    ist.
- **`Track`**: `event`, `name`*, `color` aus einer festen Palette von etwa
  8 Ramp-Farben (kontrastgeprüft, hell und dunkel), `position`.
- **`Item`** (Programmpunkt):
  - Inhalt: `event`, `kind` (`session` | `break`), `title`*, `abstract`* (Klartext,
    höchstens 3000 Zeichen), `duration_minutes`, `track` (optional).
  - Herkunft und Auswahl:
    - `status` ist `submitted` | `accepted` | `rejected` | `withdrawn`.
    - Vom Team angelegte Punkte sind sofort `accepted`.
    - `submitted_by` verweist auf eine Registration (optional).
    - `decision_notified_at` hält fest, wann die Entscheidung mitgeteilt wurde.
    - `internal_note` ist nur für das Team sichtbar.
  - Platzierung:
    - `day` verweist auf einen `EventDay` (optional), dazu `start_time` (optional).
    - `room` (optional) oder `plenary` (bool). `plenary` gilt für alle Räume; bei
      Pausen ist es immer gesetzt, bei Sessions z. B. für eine Keynote.
    - Ein Punkt gilt als eingeplant, wenn `day` und `start_time` gesetzt sind und
      dazu entweder `room` oder `plenary`.
  - Öffentlich: `changed_at` (siehe Markierung „geändert“) und `version`
    (Ganzzahl, für die Erkennung gleichzeitiger Änderungen).
- **`Contributor`** (beitragende Person):
  - Felder: `item`, `position`, `name`, `affiliation`, `registration` (optional).
  - Wer einreicht, wird automatisch als erste Person eingetragen.
  - Die Konfliktprüfung erkennt eine Person über `registration`. Ist keine
    hinterlegt, gilt der normalisierte Name (Kleinschreibung, Leerraum
    zusammengefasst).
- **Felder an `Event`:**
  - `submissions_enabled`, dazu `submissions_open_at` und `submissions_close_at`
    (beide optional).
  - `submission_durations`: eine Liste wählbarer Dauern, z. B. `[20, 45, 90]`.
  - `submission_limit`: Höchstzahl je Anmeldung (optional).
  - `submission_hint`* (Text über dem Einreichungsformular).
  - `program_snap_minutes`: 5 | 10 | 15, Vorgabe 15.
  - `program_published`.

Die mit * markierten Felder sind zweisprachig (modeltranslation).

### Hinweisseiten

- **Verwaltung:**
  - Neuer Bereich „Seiten“ an der Veranstaltung: Liste mit Reihenfolge und Editor
    wie für die Beschreibung, mit Übersetzungsvorschlag.
- **Öffentlich:**
  - Die Seite liegt unter `/e/<slug>/<seite>`.
  - Die Veranstaltungsseite bekommt eine Reiterleiste: Übersicht, Programm (wenn
    veröffentlicht), dann die öffentlichen Seiten.
- **Nur für Angemeldete:**
  - Diese Seiten erscheinen nur unter „Meine Anmeldung“ (`/r/<token>/<seite>`).
  - Die Bestätigungsmail nennt sie mit Link auf „Meine Anmeldung“. So stehen
    Kontingentlinks nie öffentlich.
- **Einbettung:**
  - `/embed?event=<slug>&page=<seite>` bettet eine Hinweisseite ein,
    `/embed?event=<slug>&view=program` das Programm.
  - Der Code-Generator `EmbedCode` bietet beides an.

### Einreichung (Teilnehmende)

- **Wer und wann:**
  - Einreichen können Anmeldungen mit Status bestätigt oder auf der Warteliste,
    wenn die Einreichung aktiviert ist und im Zeitfenster liegt.
  - Die Zahl der Einreichungen ist durch `submission_limit` begrenzt. Zurückgezogene
    Beiträge zählen dabei nicht.
- **Formular unter „Meine Anmeldung“:**
  - Titel und Kurzfassung.
  - Dauer aus `submission_durations`.
  - Track, falls Tracks existieren.
  - Weitere Beitragende mit Name und Einrichtung.
  - Häkchen „Name und Einrichtung aller Beitragenden dürfen im öffentlichen Programm
    erscheinen; ich habe die Zustimmung der weiteren Beitragenden.“ Ohne das
    Häkchen ist kein Absenden möglich.
- **Nach dem Absenden:**
  - Solange der Beitrag `submitted` ist, kann die einreichende Person ihn bearbeiten
    oder zurückziehen. Danach nicht mehr.
  - Bei einem angenommenen Beitrag sieht sie unter „Meine Anmeldung“ den Status und,
    sobald das Programm veröffentlicht ist, Tag, Uhrzeit und Raum.
- **Eingangsbestätigung:** ein Verlaufseintrag `contribution_submitted`, aus dem
  eine Mail entsteht.

### Auswahl (Team)

- **Bereich „Beiträge“:**
  - Liste mit Filtern nach Status und Track, Detailansicht und interner Notiz.
  - Knöpfe „Annehmen“ und „Ablehnen“. Beides lässt sich ändern, solange die
    Entscheidung noch nicht mitgeteilt ist.
- **Entscheidungen mitteilen:**
  - Entscheidungen werden zunächst still gespeichert. Erst „Entscheidungen
    mitteilen (n)“ schickt eine Mail an alle Einreichenden, deren Entscheidung
    noch nicht mitgeteilt wurde (Rückfrage per `useConfirm`).
  - Dabei entstehen die Verlaufseinträge `contribution_accepted` bzw.
    `contribution_rejected` mit einem optionalen gemeinsamen Begleittext.
- **Export:** CSV der Beiträge mit Status, Track, Dauer, Beitragenden und
  Platzierung.

### Planung (Team)

- **Bereich „Programm“:**
  - Reiter je Tag. Die Zeitachse reicht von Beginn bis Ende des `EventDay`.
  - Die Räume bilden die Spalten. Plenare Punkte und Pausen laufen über alle Spalten.
  - Rechts steht die Liste „Noch nicht eingeplant“ mit den angenommenen Sessions.
    Sie ist nach Track filterbar und zeigt die Dauer.
  - Knöpfe: „Pause hinzufügen“, „Session anlegen“, „Räume & Tracks“,
    „Vorschlag machen“, „Programm veröffentlichen“ bzw. „Veröffentlichung
    zurücknehmen“.
- **Verschieben:**
  - Per Drag-and-Drop rastet ein Punkt im Takt der Veranstaltung ein, der Raum
    ergibt sich aus der Spalte.
  - Per Tastatur funktioniert das über den Tastatursensor von dnd-kit. Zusätzlich
    öffnet jede Karte den Dialog „Einplanen…“ mit Tag, Uhrzeit und Raum (oder
    Plenum). Dort gibt es auch „Aus dem Plan nehmen“.
- **Speichern:**
  - Jeder Zug wird sofort per PATCH gespeichert, mit `version`.
  - Ist die Version veraltet (jemand anderes hat den Punkt geändert), antwortet der
    Server mit 409 und dem Code `stale`. Das UI lädt den Plan neu und meldet das;
    der Zug wird nicht stillschweigend übernommen.
- **Warnungen:**
  - Folgende Fälle werden geprüft:
    1. Person gleichzeitig in zwei Punkten.
    2. Überschneidung im selben Raum.
    3. Überschneidung mit einer Pause oder einem plenaren Punkt.
    4. Ende nach Tagesende oder Beginn vor Tagesbeginn.
    5. Die verknüpfte Anmeldung ist storniert oder abgelehnt.
  - Betroffene Karten bekommen ein Warnsymbol mit Text.
  - Eine Leiste „Hinweise (n)“ listet alle Warnungen und springt zur betroffenen
    Karte.
  - Die Prüfung ist eine reine Funktion. Das Backend liefert die Warnungen mit dem
    Plan aus; dieselbe Logik läuft nicht doppelt im Frontend.
- **Vorschlag:**
  - Eine reine Funktion in `program/engine/` ohne Django-Import, wie bei
    `registrations/engine`.
  - Eingabe: Tage, Räume, die bestehenden (fest eingeplanten) Punkte und die
    uneingeplanten angenommenen Sessions.
  - Sie füllt Lücken zwischen Pausen und plenaren Punkten je Raum:
    - längste Sessions zuerst;
    - keine Personenkonflikte;
    - möglichst nicht zwei Sessions desselben Tracks gleichzeitig;
    - ein Track möglichst im selben Raum.
  - Bereits eingeplante Punkte verschiebt sie nie. Was nicht passt, bleibt
    uneingeplant und wird genannt.
  - Ergebnis: eine Vorschau (gestrichelte Karten) mit „Übernehmen“ und „Verwerfen“.
    „Übernehmen“ speichert in einer Anfrage.

### Öffentliches Programm

- **Ort und Inhalt:**
  - Das Programm liegt unter `/e/<slug>/program` und ist als Einbettung verfügbar.
  - Es zeigt nur angenommene und eingeplante Punkte, und nur, wenn das Programm
    veröffentlicht ist.
  - Interne Notizen, Einreichungen, Status und Anmeldeverknüpfungen erscheinen nie.
- **Darstellung:**
  - Reiter je Tag und Filter nach Track.
  - Breite Bildschirme: Raster mit den Räumen als Spalten.
  - Schmale Bildschirme: chronologische Liste mit Raum- und Track-Etikett.
  - Ein Punkt klappt auf und zeigt dann Kurzfassung, Beitragende und Einrichtung.
- **Markierung „geändert“:**
  - Wird ein Punkt nach der Veröffentlichung verschoben oder geändert, setzt das
    `changed_at`.
  - In den folgenden 24 Stunden trägt der Punkt das Etikett „geändert“.
  - Es geht keine Rundmail an alle.
- **Vortragende informieren:**
  - Der Knopf „Vortragende über Zeiten informieren (n)“ schickt allen
    angemeldeten Beitragenden eine Mail mit Tag, Uhrzeit und Raum, deren
    Platzierung sich seit der letzten Mitteilung geändert hat.
  - Grundlage ist der Verlaufseintrag `contribution_scheduled`.
  - Beitragende ohne Anmeldung (vom Team angelegt) bekommen keine Mail.
- **Budget:** Programm- und Seitenansicht kommen ins öffentliche Bundle.
  `check:bundle` muss grün bleiben, eventuell mit Lazy-Loading der Programmansicht.

### Rechte

- Seiten, Räume, Tracks, Beiträge und Planung darf bearbeiten, wer die
  Veranstaltung bearbeiten darf. Die bestehende Prüfung in `manage/permissions.py`
  bzw. `accounts/roles.py` wird wiederverwendet.

### Datenschutz und Löschung

- **Was bei der Löschung der Teilnehmerdaten passiert** (`personal_data_deleted_at`):
  - Nicht angenommene Beiträge (eingereicht, abgelehnt, zurückgezogen) werden
    gelöscht.
  - Bei angenommenen Beiträgen wird die Verknüpfung `submitted_by` bzw.
    `registration` gelöscht.
  - Das veröffentlichte Programm mit Namen und Einrichtungen bleibt erhalten. Dafür
    liegt die Einwilligung über das Häkchen beim Einreichen vor.
- Die Datenschutzerklärung (`/datenschutz`) bekommt einen Absatz zu Einreichungen.

### Mails (neue Verlaufsarten)

- `contribution_submitted`: Eingangsbestätigung.
- `contribution_accepted` und `contribution_rejected`: Entscheidung, mit
  optionalem Begleittext.
- `contribution_scheduled`: Zeit und Raum.

Alle Mails folgen dem Baustein-System aus `mailing/compose.py`, in Text und HTML,
mit einem Link auf „Meine Anmeldung“. `mail_samples` wird um die vier Arten
ergänzt.

## Festlegungen nach der Gegenlese

Diese Punkte hat die Gegenlese aufgeworfen. Es sind meine Entscheidungen; der
Auftraggeber sollte sie prüfen.

1. **Seiten „nur für Angemeldete“** sehen nur bestätigte Anmeldungen. Die Warteliste
   sieht sie nicht, damit Hotelkontingente nicht an Leute ohne Platz gehen.
   Stornierte, abgelehnte und abgelaufene Anmeldungen sehen sie ebenfalls nicht.
2. **Einreichende mit beendeter Anmeldung** (storniert, abgelehnt, abgelaufen):
   - Sie können ihre Beiträge weder einreichen noch bearbeiten noch zurückziehen.
     Die Beiträge bleiben bestehen.
   - Angenommene Beiträge bleiben im Plan, mit Warnung 5. Ob ein solcher Beitrag
     herausfällt, entscheidet das Team.
   - Sie bekommen keine Mails zu Beiträgen.
   - `submission_limit` zählt alle Beiträge außer den zurückgezogenen.
3. **Mails gehen nur an die einreichende Person**, also an die Anmeldung in
   `submitted_by`.
   - Weitere Beitragende bekommen keine Mail; die einreichende Person ist für die
     Absprache mit ihnen zuständig.
   - Je Beitrag entsteht ein Verlaufseintrag und damit eine Mail. Bei mehreren
     Beiträgen gibt es also mehrere Mails.
4. **„Seit der letzten Mitteilung geändert“:**
   - `Item` erhält `notified_placement` (JSON mit Tag, Beginn, Raum bzw. Plenum,
     Dauer oder leer).
   - Ein Beitrag zählt für „Vortragende informieren“, wenn er eingeplant und
     angenommen ist und seine aktuelle Platzierung von `notified_placement`
     abweicht.
   - Beim Versand wird `notified_placement` gesetzt. Der Verlaufseintrag
     `contribution_scheduled` speichert die Platzierung in `data`.
5. **Löschung:** Die bestehende Routine `registrations/retention.py` wird
   erweitert. Sie löscht:
   - alle nicht angenommenen Punkte samt Beitragenden;
   - die `internal_note` aller Punkte;
   - die Verknüpfungen `submitted_by` und `Contributor.registration`;
   - `notified_placement`.
6. **`changed_at`:**
   - Wird gesetzt, wenn sich bei einem veröffentlichten Programm Tag, Beginn,
     Dauer, Raum bzw. Plenum oder der Titel ändern, oder wenn ein Punkt aus dem
     Plan genommen oder neu eingeplant wird.
   - Änderungen an Kurzfassung, Track oder Beitragenden setzen es nicht.
   - Beim ersten Veröffentlichen wird `changed_at` nicht gesetzt.
   - Die öffentliche API wird nicht zwischengespeichert (`Cache-Control: no-cache`).
     Ein Neuladen zeigt den aktuellen Stand; es gibt kein automatisches Polling.
7. **Gleichzeitige Änderungen:**
   - „Übernehmen“ des Vorschlags scheitert als Ganzes (409 `stale`), wenn auch nur
     ein Punkt veraltet ist.
   - Wird ein Raum gelöscht, verlieren seine Punkte die Platzierung und landen
     wieder in „Noch nicht eingeplant“. Davor kommt eine Rückfrage mit der Anzahl.
   - Das Gleiche gilt, wenn ein `EventDay` wegfällt oder sich seine Zeiten ändern
     und Punkte dadurch außerhalb liegen. Diese Punkte behalten ihre Platzierung
     und bekommen Warnung 4. Nur bei einem gelöschten Tag wird die Platzierung
     entfernt.
   - Ein Track wird beim Löschen bei seinen Punkten geleert.
   - Räume und Tracks haben keine `version`.
8. **Raster:** Die Zeiten sind lokale Zeiten der Veranstaltung (Europe/Berlin, wie
   bei `EventDay`). Der Takt rechnet ab Mitternacht, nicht ab Tagesbeginn.
9. **Sprache:**
   - Das Team hat bei Punkten, Räumen, Tracks und Seiten den
     Übersetzungsvorschlag.
   - Öffentlich gilt der Rückfall auf die andere Sprache, wenn ein Feld leer ist
     (modeltranslation-Fallback wie bei `Event`).
10. **Routen:**
    - Unter `/e/<slug>/` gibt es heute keine Unterrouten.
    - Reserviert werden die Slugs `program` und `register`, außerdem alles, was
      kein gültiger Slug ist.
    - Unter `/r/<token>/` ist `contributions` reserviert.

## Dem Bauenden überlassen

- Die genaue Aufteilung in Teilpläne. Vorschlag: (1) Seiten, (2) Einreichung und
  Auswahl, (3) Planer und Vorschlag, (4) öffentliches Programm.
- Die Darstellungsdetails im Planer (Zeilenhöhe, Farbgebung der Tracks innerhalb
  der Palette).
- Der genaue Algorithmus des Vorschlags, solange er die Regeln oben einhält und
  deterministisch ist (gleiche Eingabe, gleiches Ergebnis).
- Fehlercodes in `manage/errors.py` und ihre Texte.
