# ticketBAR – Fragenvorlagen

Stand: 2026-11-27, Entwurf zur Freigabe. Grundlage: `2026-11-24-ticketbar-design.md`
(§6.1 Anmeldeformular, §6.8 Datenschutz).

## Warum

Wie gut eine Veranstaltung zum Beispiel nach Ernährung fragt, hängt heute vom
Wissensstand der Person ab, die das Formular anlegt. Die Antwortmöglichkeiten
sind vielfältig (vegetarisch, vegan, glutenfrei, laktosefrei, halal, koscher …),
und lange Listen wie Fächer oder Fachbereiche gibt jedes Team neu ein.
Fachleute sollen **einmal nach den Standards der Uni** festlegen, wie gefragt
wird, mit **geprüfter Übersetzung**. Die Teams übernehmen das mit einem Klick.

## Ziele

- **Hochschulweite Fragenvorlagen**, gepflegt von Systemadmins (die Fachleute
  bekommen dafür die Rolle oder geben ihre Texte an sie). Beispiele: Ernährung,
  Barrierefreiheit, Fachbereich, Berufsgruppe.
- Im Reiter „Fragen“ einer Veranstaltung: **„Aus Vorlage“** übernimmt eine Vorlage
  als normale Frage der Veranstaltung (Kopie).
- **Danach gehört die Frage dem Team** (Entscheidung des Menschen): Es darf sie
  ändern (z. B. „koscher“ streichen) oder löschen.
- Eigene Fragen gehen wie bisher; niemand muss Vorlagen nutzen.
- **Richtige Übersetzungen:** Beschriftung, Antwortoptionen und Hinweis gibt es
  auf Deutsch und Englisch. Englischsprachige sehen im Anmeldeformular die
  englischen Optionen.
- **Hinweistext** je Frage (optional, de/en), im Anmeldeformular unter der Frage,
  z. B. „Wir fragen das nur für die Verpflegung dieser Veranstaltung. Die Angabe
  wird nach der Veranstaltung gelöscht.“ Gilt für Vorlagen und eigene Fragen.

## Nicht-Ziele

- Keine Verknüpfung zwischen Frage und Vorlage: Änderungen an einer Vorlage
  wirken nur auf künftige Übernahmen, nie auf schon übernommene Fragen.
- Keine veranstaltungsübergreifende Auswertung der Antworten; sie bleiben bei der
  Veranstaltung und werden mit der Löschfrist gelöscht.
- Keine Vorlagenlisten je Einrichtung (später möglich).
- Keine neuen Fragetypen.
- Kein Nachfragen bei bereits Angemeldeten (das gehört zu „Nachfragen“, Stufe 2).

## Anti-Ziele

- Keine Daten über Veranstaltungen hinweg zusammenführen (§6.8).
- Eine Vorlage zu ändern oder zu löschen darf **nie** laufende Anmeldeformulare,
  gespeicherte Antworten oder Exporte verändern.
- Kein Zwang: Die Seite darf nicht so wirken, als seien Vorlagen Pflicht.

## Ansätze (gewählt: A)

- **A – Eigene Vorlagenliste in der Datenbank (gewählt).** Modell
  `QuestionTemplate` mit denselben Feldern wie eine Frage plus Hinweis; eigene
  Admin-Seite; „Aus Vorlage“ kopiert. Fachleute pflegen ohne Entwickler und ohne
  Deployment.
- B – Versteckte „Vorlagen-Veranstaltung“, deren Fragen als Vorlagen dienen.
  Verworfen: Die Sonderveranstaltung müsste in Listen, öffentlichem Bereich,
  Löschfrist und Rechten überall ausgenommen werden – fehleranfällig und
  verwirrend.
- C – Vorlagen als Datei im Repository. Verworfen: Jede Änderung braucht
  Entwickler und Deployment – genau das soll wegfallen.

## Entwurf

**Daten**
- `events.Question` bekommt:
  - `hint` (Text, optional, übersetzt `hint_de`/`hint_en`, max. 500 Zeichen).
  - `options_en` (Liste von Texten, optional). *(Meine Wahl.)* Ist sie gefüllt,
    hat sie dieselbe Länge wie `options` (Position i übersetzt Option i). Leer =
    alle sehen die deutschen Optionen (wie heute; bestehende Fragen bleiben
    unverändert).
  - Gespeichert wird wie heute **der deutsche Optionstext** als Antwort; das
    Formular zeigt Englischsprachigen die englische Beschriftung, sendet aber den
    deutschen Wert. So bleiben Prüfung, gespeicherte Antworten und Exporte
    unverändert.
- Neues Modell `events.QuestionTemplate` (meine Wahl: im App `events`, neben
  `Question`):
  - `label` (übersetzt, Deutsch Pflicht, max. 300), `kind`, `options`,
    `options_en`, `required`, `hint` (übersetzt), `position` (Reihenfolge in der
    Auswahl), `is_active` (ausgeblendete Vorlagen erscheinen nicht mehr in „Aus
    Vorlage“), `updated_at`, `updated_by` FK user SET_NULL.
  - Dieselben Prüfregeln wie `Question` (mind. zwei Optionen bei Auswahl,
    `options_en` leer oder gleich lang, keine leeren Optionen, keine doppelten
    Optionen).
- Veranstaltung kopieren übernimmt auch `hint_*` und `options_en`.

**Rechte**
- Vorlagen anlegen, ändern, ausblenden, löschen: nur Systemadmins.
- Aktive Vorlagen lesen und übernehmen: alle, die die Fragen einer Veranstaltung
  bearbeiten dürfen (Team, Admins der Einrichtung, Systemadmins), wie beim
  Anlegen einer Frage.
- Löschen einer Vorlage ist unbedenklich, weil Fragen Kopien sind.

**Übernehmen**
- `POST …/events/<id>/questions/` mit `{"template": <id>}` legt eine Frage an,
  deren Felder aus der Vorlage kopiert sind; Position = ans Ende. Weitere
  Felder im selben Aufruf sind nicht erlaubt (erst übernehmen, dann ändern).
  *(Meine Wahl; die genaue Form ist dem Umsetzenden überlassen.)*
- Danach ist sie eine normale Frage: gleiche Bearbeitung, gleiches Löschen.
- **Ändern nach Anmeldungen:** Wie heute darf das Team Optionen auch dann
  ändern oder streichen, wenn schon Antworten vorliegen (nur der Typ ist dann
  gesperrt). Gespeicherte Antworten bleiben unverändert und werden, wenn ihre
  Option nicht mehr existiert, als gespeicherter Text angezeigt. *(Meine Wahl:
  das bisherige Verhalten bleibt; keine neue Sperre.)*
- Mehrfach übernehmen ist erlaubt (kein Schutz gegen Dubletten; das Team sieht
  die Liste).
- Für Fragen, die nachträglich zu einer Veranstaltung mit Anmeldungen kommen,
  gilt dasselbe wie bei eigenen Fragen heute.

**Oberfläche**
- Admin-Bereich: neue Seite **„Fragenvorlagen“** (`/admin/fragenvorlagen`, nur
  Systemadmins, Eintrag neben „Veranstalter“), mit `intro`:
  ```
  Fragenvorlagen                                   [Vorlage anlegen]
   Ernährung          Mehrfachauswahl  8 Optionen  de/en   [Bearbeiten] [Ausblenden]
   Barrierefreiheit   Mehrfachauswahl  5 Optionen  de/en
   Fachbereich        Auswahl         10 Optionen  de/en
   Berufsgruppe       Auswahl          6 Optionen  nur de
  ```
  Formular wie bei Fragen: Beschriftung (`TranslatableField`, Übersetzungsvorschlag),
  Typ, Optionen mit je einem englischen Feld daneben (Vorschlag übersetzen für
  alle Optionen), Pflichtfeld, Hinweis (`TranslatableField`, mehrzeilig).
  Reihenfolge per Hoch/Runter wie bei Fragen. Löschen und Ausblenden mit
  `useConfirm()`.
- Reiter „Fragen“ der Veranstaltung: neben „Frage hinzufügen“ ein Menü
  **„Aus Vorlage“** mit den aktiven Vorlagen (Beschriftung, Typ). Auswahl →
  Frage erscheint am Ende der Liste und kann sofort bearbeitet werden. Ohne aktive
  Vorlagen fehlt das Menü. Das Fragenformular bekommt die Felder „Hinweis“ und
  „Englische Optionen“.
- Öffentliches Anmeldeformular: Beschriftung, Optionen und Hinweis in der Sprache
  der Seite (Rückfall auf Deutsch); der Hinweis steht als kleiner Text unter der
  Frage (`aria-describedby`). „Meine Anmeldung“ zeigt Beschriftungen und Antworten
  wie heute in der Sprache der Seite; die gespeicherte (deutsche) Option wird über
  ihre aktuelle Position in `options` nachgeschlagen und übersetzt, sonst
  unverändert angezeigt. *(Meine Wahl: keine Sprachmischung auf einer Seite.)*
- Der Hinweis erscheint nur im Bearbeitungsformular und im öffentlichen
  Anmeldeformular, nicht in Teilnehmerdetail oder Export. *(Meine Wahl.)*
- Export und Teilnehmerdetail zeigen weiter die deutschen Optionen.

**Demo**
- `seed_demo` legt die vier Beispielvorlagen an (Ernährung, Barrierefreiheit,
  Fachbereich, Berufsgruppe) mit Platzhalter-Optionen; die echten Inhalte liefern
  die Fachleute. *(Meine Wahl.)*

## Dem Umsetzenden überlassen

- Genaue API-Pfade der Vorlagenverwaltung (unter `/api/manage/question-templates/`
  o. ä.) und die Form der Antworten.
- Ob Vorlage und Frage einen gemeinsamen Validierungshelfer bekommen (empfohlen).
- Ob die Reihenfolge der Vorlagen per Hoch/Runter oder per Zahl gepflegt wird.
- Zusammenführung mit dem noch offenen Branch `feature/stufe2-mitteilungen`
  (berührt `manage/serializers/events.py`, `REQUIRED_TRANSLATIONS`); wer später
  merged, löst den kleinen Konflikt.
