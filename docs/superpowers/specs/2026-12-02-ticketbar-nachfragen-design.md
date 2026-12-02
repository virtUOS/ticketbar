# ticketBAR – Nachfragen (Design)

Stand: 2026-12-02, Entwurf. Gehört zu Stufe 2 („Betreuung“) des Hauptentwurfs
`2026-11-24-ticketbar-design.md` (§6.5).

## Warum

Das Team merkt nach dem Start der Anmeldung oft, dass eine Angabe fehlt, zum
Beispiel vergessene Ernährungseinschränkungen. Heute bleibt dann nur eine Rundmail
und Mail-Pingpong. Mit einer Nachfrage stellt das Team eine Frage an die bereits
Angemeldeten. Die Antwort erfolgt mit einem Klick und landet direkt in der
Teilnehmerliste und im Export.

## Ziele

- Das Team schickt eine Frage der Veranstaltung als Nachfrage an alle Angemeldeten
  oder an eine Auswahl (nach Status oder per Häkchen).
- Die Mail enthält je Antwort einen Link (bei Ja/Nein und Einfachauswahl) oder
  einen Link „Antworten“ (bei Mehrfachauswahl und Freitext).
- Ein Link öffnet „Meine Anmeldung“ mit vorausgewählter Antwort. Gespeichert wird
  erst mit „Absenden“ (POST).
- Offene Nachfragen stehen auf „Meine Anmeldung“ oben unter „Bitte beantworten“.
- Antworten lassen sich bis zum Beginn ändern.
- Auswahlfragen können die Option „Sonstiges“ mit Freitext anbieten, das gilt auch
  im Anmeldeformular.
- Eine Frage kann aus dem Anmeldeformular ausgeblendet sein (einmalige Umfrage,
  z. B. „Kommen Sie zum Abendessen?“).
- Das Team sieht je Frage, wie viele geantwortet haben (z. B. „34 von 50“), und
  welche Nachfragen wann an wie viele gingen.

## Nicht-Ziele

- Keine automatische Erinnerung an Unbeantwortete. Das Team kann erneut senden,
  dabei werden alle übersprungen, die schon geantwortet haben.
- Keine Antwort per Mail-Reply (der Mail-Eingang kommt in einem eigenen Schritt).
- Keine HTML-Mails. Echte Knöpfe kommen mit dem eigenen Schritt „HTML-Mails“ für
  alle ticketBAR-Mails. Bis dahin sind die Antworten Links in der Textmail.
- Kein allgemeines „Aktionen“-Gerüst. Die Zusage bleibt, wie sie ist.

## Anti-Ziele (das wäre ein Fehlschlag, auch wenn es technisch läuft)

- Ein Aufruf per GET speichert eine Antwort. Link-Scanner rufen jeden Link vorab
  auf.
- Jemand bekommt dieselbe Nachfrage-Mail doppelt, oder bekommt eine Nachfrage nach
  der Absage.
- Eine Antwort ist im Export nicht lesbar, z. B. als interner Schlüssel statt als
  Text.
- Neue Anmeldungen müssen eine Frage beantworten, die nur als einmalige Umfrage
  gedacht war.

## Ansätze

- **A. Eigenes Objekt „Nachfrage“, aufgebaut wie die Mitteilungen**
  (gewählt, „A, wie vorgeschlagen“). Ein neues Modell merkt sich Frage,
  Empfängerauswahl, Absender, Anzahl und Zeitpunkt. Jede Empfänger-Anmeldung
  bekommt einen Verlaufseintrag, aus dem die Mail entsteht. Die Antwort wird wie
  heute in `Registration.answers` gespeichert. Empfängerauswahl, Versand im
  Hintergrundlauf und Verlauf werden von den Mitteilungen übernommen.
- **B. Nur Verlaufseinträge, kein eigenes Objekt.** Weniger Code, aber keine
  Übersicht „Nachfrage vom 3.12. an 48 Personen“. Verworfen.
- **C. Allgemeines Aktionen-Gerüst für Nachfrage und Zusage.** Dafür müsste die
  gerade fertige Zusage umgebaut werden. Zu viel Abstraktion für zwei Fälle.
  Verworfen.

Grundentscheidung des Teams: **Eine Nachfrage ist eine Frage der Veranstaltung**
(Variante A der ersten Rückfrage). Neue Anmeldungen sehen sie im Formular,
sofern sie nicht ausgeblendet ist. Bereits Angemeldete bekommen sie als Nachfrage.
Die Antworten landen in derselben Spalte.

## Entwurf

### 1. Fragen bekommen zwei Eigenschaften

Die Felder liegen auf `QuestionFields`, gelten also auch für Fragenvorlagen.

- `in_form` (Vorgabe an): Die Frage erscheint im Anmeldeformular. Ist sie aus,
  wird sie dort nicht gezeigt, und `validate_answers` lehnt eine Antwort auf sie
  bei der Anmeldung ab. Gilt sie als Pflichtfrage, wird sie bei der Anmeldung
  trotzdem nicht verlangt.
- `allow_other` (Vorgabe aus, nur bei Einfach- und Mehrfachauswahl): Neben den
  Optionen ist auch ein eigener Text erlaubt.
  - **Speicherung (meine Entscheidung):** Der Freitext steht direkt als Antwort,
    so wie heute eine Option. Bei Einfachauswahl ist das eine Zeichenkette, bei
    Mehrfachauswahl ein Listeneintrag. Erlaubt ist höchstens ein Text, der keine
    Option ist, mit bis zu 200 Zeichen.
  - Liste, Export und Anzeige brauchen dafür keine Änderung. Ist ein Text
    zufällig gleich einer Option, ist er eben diese Option.
  - Im Formular erscheint die Wahl als „Sonstiges: [______]“.

### 2. Modell `Inquiry` (Nachfrage)

Felder: `event`, `question` (FK, `PROTECT`), `audience` (wie
`Message.Audience`: nach Status / Auswahl), `statuses`, `author`,
`recipient_count`, `created_at`.

- Eine Frage, an der eine Nachfrage hängt, kann nicht gelöscht werden. Der Fehler
  lautet `question_has_inquiries`. Ausblenden über `in_form` bleibt möglich.

### 3. Senden

`send_inquiry(event, question, *, author, audience, statuses=None, ids=None)`
läuft analog zu `send_message`, unter `select_for_update()` der Veranstaltung.

- **Empfänger:** `eligible_registrations(event)` (bestätigt, Bearbeitung,
  Nachrückerliste, mit bestätigter Mail), gefiltert nach Status oder Auswahl.
  Übersprungen wird, wer die Frage schon beantwortet hat (Schlüssel in
  `answers`).
- **Bleibt niemand übrig:** Fehler `no_recipients`.
- **Nach Beginn der Veranstaltung:** Fehler `event_started`, es gibt keine
  Nachfragen mehr.
- **Vorgabe im Dialog:** Status „Bestätigt“ und „Nachrückerliste“.
- Je Empfänger wird ein Verlaufseintrag `INQUIRY` geschrieben, mit
  `data = {"inquiry_id", "question_id"}`.
- Die Mail verschickt der Hintergrundlauf über denselben Schritt wie die
  Mitteilungen (`send_messages` nimmt `INQUIRY` mit auf), also höchstens einmal
  je Eintrag (`tl:<id>`).
- **Sammelaktion in der Teilnehmerliste:** „Nachfrage senden“ mit den
  angehakten Anmeldungen (Empfängerauswahl „Auswahl“).

### 4. Mail

- **Vorlage** `inquiry.txt`:
  - Anrede.
  - Satz „Das Team von „<Titel>“ hat eine Frage an Sie:“.
  - Frage und Hinweistext in der Sprache der Anmeldung (`label_en`, `options_en`
    mit Rückfall auf Deutsch).
  - Die Antwort-Links.
  - Fußzeile.
- **Betreff:** „Eine Frage zu %(title)s“ / „A question about %(title)s“.
- **Links:**
  - Einfachauswahl: je Option `manage_url?q=<frage_id>&a=<index>` (0-basiert).
  - Ja/Nein: `a=1` (Ja) und `a=0` (Nein).
  - Bei `allow_other` zusätzlich „Sonstiges: `?q=<id>`“.
  - Mehrfachauswahl und Freitext: ein Link „Antworten: `?q=<id>`“.
- **`choose_template`** schickt nur, solange beim Versand gilt: Die Anmeldung ist
  aktiv, die Frage ist noch unbeantwortet und die Veranstaltung hat nicht
  begonnen. Sonst geht keine Mail raus, so wie bei Mitteilungen.
- Keine Kalenderdatei im Anhang.

### 5. „Meine Anmeldung“ (öffentlich)

- **API** `my_registration` liefert zusätzlich:
  - `questions`: alle Fragen, die diese Person sehen darf. Das sind Fragen mit
    `in_form` sowie ausgeblendete Fragen, die ihr als Nachfrage geschickt wurden.
    Jeweils mit Typ, Text, Optionen, `allow_other`, der eigenen Antwort und dem
    Kennzeichen `open`.
  - `open` ist wahr, wenn die Frage dieser Anmeldung als Nachfrage geschickt
    wurde und noch unbeantwortet ist.
  - `can_answer`: Die Anmeldung ist aktiv und die Veranstaltung hat noch nicht
    begonnen.
- **Neu** `POST registrations/<token>/answers/` mit `{"question_id", "value"}`:
  - Prüft wie `_valid_answer`, einschließlich `allow_other`.
  - `value: null` löscht die Antwort, aber nur bei Fragen, die keine Pflicht
    sind.
  - Erlaubt nur, wenn die Anmeldung aktiv ist (bestätigt, Bearbeitung,
    Nachrückerliste), die Veranstaltung nicht begonnen hat und die Frage für
    diese Person sichtbar ist.
  - Fehler `not_answerable` (409) und `invalid_answers` (400).
  - Gleiche Basis und Drosselung wie Absagen und Zusagen.
- **Verlauf:** Eine stille Art `ANSWERED` mit `{"question_id"}`, ohne Inhalt und
  ohne Mail. So sieht das Team, wann jemand geantwortet oder eine Antwort
  geändert hat.
- **Seite:**
  - Block „Bitte beantworten“ ganz oben, mit allen offenen Nachfragen.
  - `?q=<id>&a=<index>` scrollt zur Frage und wählt die Antwort vor, ohne zu
    speichern. `?q=<id>` scrollt nur hin.
  - Beantwortete Fragen erscheinen bei „Ihre Angaben“ mit „Ändern“, bis die
    Veranstaltung beginnt.
  - Nach dem Absenden kommt eine kurze Bestätigung, und die Frage wandert nach
    „Ihre Angaben“.
- Die Formulare halten sich an die Bundle-Regeln (Import-Grenze, Budget).

### 6. Verwaltung

- **Fragen-Editor:**
  - Neue Schalter „Im Anmeldeformular zeigen“ und „Sonstiges mit Freitext
    erlauben“. Der zweite erscheint nur bei Auswahlfragen.
  - Je Frage stehen der Stand „34 von 50 haben geantwortet“ und der Knopf „Als
    Nachfrage senden“.
  - Bei „34 von 50“ zählen nur aktive Anmeldungen mit bestätigter Mail. Bei
    ausgeblendeten Fragen zählen nur diejenigen, denen die Frage geschickt wurde.
- **Dialog „Als Nachfrage senden“:**
  - Empfänger wie bei Mitteilungen: Status, Vorgabe Bestätigt und
    Nachrückerliste.
  - Vorschau der Anzahl, mit Hinweis „Wer schon geantwortet hat, bekommt keine
    Mail“.
  - Rückfrage per `useConfirm()`.
- **Bisherige Nachfragen** stehen je Frage: Datum, Absender, Empfänger,
  versendet.
- **Teilnehmerliste:** Sammelaktion „Nachfrage senden“ (Frage wählen, dann
  senden).
- **Verlauf** der Anmeldung: „Nachfrage gesendet: <Frage>“ und „Antwort
  gegeben: <Frage>“.

## Rahmen

- Ein GET ändert nie Zustand. Jede Mail entsteht aus einem Verlaufseintrag
  (`tl:<id>`). Fehler laufen im UI über `errorText`, Rückfragen über
  `useConfirm()`.
- Teilnehmerdaten bleiben bei der Veranstaltung. Nachfragen sind nur
  innerhalb einer Veranstaltung möglich.
- UI-Texte sind in Sie-Form.

## Entscheidungen nach der Durchsicht (meine Festlegungen, bitte prüfen)

- **„Beantwortet“** heißt: Der Schlüssel der Frage steht in `answers`. Das gilt
  für das Überspringen beim Senden, für `open`, für die Prüfung beim Mailversand
  und für die Zählung. Über `answers/` ist ein leerer Text oder eine leere Liste
  nicht erlaubt. Zum Löschen dient `null`.
- **Ausgeblendete Fragen** lehnt `validate_answers` nur bei der Anmeldung ab. Eine
  Bearbeitung von Antworten durch das Team gibt es nicht und kommt hier nicht
  dazu.
- **Werden Optionen geändert oder „Sonstiges“ ausgeschaltet**, nachdem Mails
  verschickt wurden, kann ein alter Link eine falsche Option vorauswählen. Ein
  gespeicherter Freitext passt dann auch zu keiner Option mehr. Das wird hingenommen,
  denn gespeichert wird erst nach „Absenden“, und die Seite zeigt die aktuelle Frage.
- **Rechte:** Wer Mitteilungen senden darf, darf auch Nachfragen senden. Es gilt
  dieselbe Prüfung, eine schreibbare Veranstaltung.

## Dem Entwickler überlassen

- Seitenaufteilung der Verwaltung, Wortlaut der Hilfetexte und genaue Abfragen
  für die Zählung.
- Ob `send_messages` umbenannt oder um `INQUIRY` erweitert wird.
- Migrationsdetails, Index-Format der Antwort-Links, solange es lesbar und stabil
  ist.
