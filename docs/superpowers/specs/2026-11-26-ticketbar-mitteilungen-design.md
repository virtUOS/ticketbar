# ticketBAR – Mitteilungen an Teilnehmende

Stand: 2026-11-26, Entwurf zur Freigabe. Grundlage: `2026-11-24-ticketbar-design.md`
(§6.5 Mitteilung, §6.8 Datenschutz, §7 Stufe 2 Betreuung).

## Warum

Das Team einer Veranstaltung muss Angemeldeten Hinweise geben können, etwa
„Bitte Laptop mitbringen“ oder „Einlass erst ab 17:45“. Heute geht das nur
außerhalb von ticketBAR. Dann fehlt der Hinweis im Verlauf, Nachzügler bekommen
ihn nie, und die Adressen werden aus der Teilnehmerliste kopiert. Spec §6.5:
„Nachricht des Teams an alle oder an eine Auswahl nach Status … Wird im Verlauf
jeder Anmeldung vermerkt und auf ‚Meine Anmeldung‘ angezeigt.“

## Ziele

- Das **Team der Veranstaltung** schreibt eine Mitteilung an
  - **Statusgruppen:** Bestätigt, Vorläufig (`pending`), Nachrückerliste. Bestätigt
    und Vorläufig sind vorausgewählt.
  - **oder an Ausgewählte:** markierte Personen aus der Teilnehmerliste
    („Mitteilung an Ausgewählte“).
- **Zweisprachig:** Betreff und Text auf Deutsch (Pflicht) und optional auf
  Englisch, mit Übersetzungsvorschlag wie beim vorhandenen `TranslatableField`.
  Jede Person bekommt die Fassung in der Sprache ihrer Anmeldung. Fehlt die
  englische Fassung, bekommt sie die deutsche. Die englische Fassung hat entweder
  Betreff und Text oder keins von beiden, sonst Fehler an den Feldern
  (meine Wahl: keine Mail mit englischem Betreff und deutschem Text).
- **Versand per Mail** im gewohnten Rahmen: Anrede, Mitteilungstext, Link auf
  „Meine Anmeldung“, Antwortadresse = Kontaktadresse der Veranstaltung.
- **Im Verlauf** jeder empfangenden Anmeldung vermerkt (Teilnehmerdetail).
- **Auf „Meine Anmeldung“** ein eigener Abschnitt „Mitteilungen“, die neueste
  zuerst.
- **Nachzügler** sehen Hinweise auch (Entscheidung des Menschen):
  - Eine **Statusmitteilung** gilt für alle, die jetzt *oder später* in einer der
    gewählten Gruppen sind. Wer sich später anmeldet oder nachrückt, sieht sie auf
    „Meine Anmeldung“, bekommt aber **keine eigene Mail** dafür.
  - Eine **Mitteilung an Ausgewählte** bleibt bei den Ausgewählten.
  - Bereits **zugestellte** Mitteilungen bleiben für ihre Empfänger sichtbar,
    auch nach einem Statuswechsel.
- Eine **Übersicht** im Editor der Veranstaltung (neuer Reiter „Mitteilungen“):
  Datum, Betreff, Empfängerzahl, Autor.

## Nicht-Ziele

- Keine Nachfragen mit Antwortknöpfen, keine Erinnerungen, kein Mail-Eingang,
  kein Check-in (andere Teile von Stufe 2).
- Keine Themenbereiche oder Abos und kein Schreiben an Abonnierende (Stufe 3).
- Kein Bearbeiten und kein Zurückziehen nach dem Versand. Eine Korrektur ist eine
  neue Mitteilung.
- Kein zeitversetzter Versand, keine Entwürfe.
- Kein HTML oder Rich Text. Die Mitteilung ist reiner Text, Links bleiben als
  Text stehen.
- Keine Anhänge.

## Anti-Ziele

- **Kein neues Postfach, das jemand prüfen muss.** Teilnehmende brauchen kein
  Konto. Alles steht in der Mail und auf „Meine Anmeldung“.
- **Keine Mailflut für Nachzügler.** Wer spät kommt, bekommt keinen Stapel
  nachgeschickter Mails.
- **Nur das Team der Veranstaltung** schreibt und sieht Mitteilungen samt
  Empfängern (§6.8). Eine Mitgliedschaft in der Einrichtung reicht nicht.
- **Keine Mail an Personen ohne bestätigte Adresse** (wenn die Veranstaltung
  eine Bestätigung verlangt) und keine Mail an Abgesagte oder Abgelehnte.
- **Kein Mailversand an der Verlaufslogik vorbei:** Jede Mail entsteht aus einem
  Verlaufseintrag, Schlüssel `tl:<id>` (CLAUDE.md).

## Ansätze (gewählt: A)

- **A – Mitteilung als eigener Datensatz der Veranstaltung, dazu ein Verlaufseintrag je
  Empfänger (gewählt).** Die Mitteilung hält Text und Zielgruppe. Beim Versand
  bekommt jede empfangende Anmeldung einen Verlaufseintrag, und die Mail läuft
  über den vorhandenen Weg `on_timeline`. „Meine Anmeldung“ zeigt die eigenen
  zugestellten Mitteilungen und dazu passende Statusmitteilungen. Das deckt
  Nachzügler ohne nachgeschickte Mails ab.
- B – Wie A, Nachzügler bekommen die Mitteilungen bei Anmeldung oder Nachrücken
  aber zusätzlich per Mail. Verworfen: Mailflut direkt nach der Bestätigung, und
  es bleibt unklar, was beim Nachrücken schon geschickt wurde.
- C – Den Text nur in den Verlaufseintrag jeder Anmeldung kopieren. Verworfen:
  Nachzügler könnten nichts sehen, und es gibt keine Übersicht je Veranstaltung.
- (Ein eigener Massenversand am Verlauf vorbei verstößt gegen die
  Mail-Konvention.)

## Entwurf

**Daten**
- Neues Modell `Message` (meine Wahl: im App `registrations`, weil es eng am
  Verlauf hängt):
  - `event` FK CASCADE
  - `subject` (max. 200), `body` (Text, max. 5000 Zeichen), beide übersetzbar
    wie die Felder von `Event` (modeltranslation, `_de`/`_en`)
  - `audience` ∈ {`statuses`, `selected`}
  - `statuses`: Liste aus {`confirmed`, `pending`, `waitlisted`}, nur bei
    `statuses`
  - `author` FK user SET_NULL
  - `created_at`
  - `recipient_count`, beim Versand festgehalten
- Neue Verlaufsart `TimelineEntry.Kind.MESSAGE` mit `data = {"message_id": <id>}`.
  Der Text wird nicht kopiert, er gehört zur Mitteilung.
- Löschfrist (`registrations/retention.py`): `purge_event` löscht die
  Mitteilungen der Veranstaltung mit. Der Text kann Personen nennen,
  Datensparsamkeit (meine Wahl).

**Empfänger beim Versand** (unter `select_for_update()` der Veranstaltung, damit
Empfängerzahl und Einträge zum selben Stand passen)
- Nur aktive Anmeldungen (bestätigt, vorläufig, Nachrückerliste), deren Adresse
  bestätigt ist, sofern die Veranstaltung das verlangt.
- `statuses`: alle solchen Anmeldungen mit einem der gewählten Status.
  Mindestens ein Status muss gewählt sein.
- `selected`: die übergebenen Anmeldungs-IDs dieser Veranstaltung, gefiltert wie
  oben. Ausgefilterte werden übersprungen, die Antwort nennt ihre Zahl. Obergrenze
  wie bei Sammelaktionen (`BULK_MAX`).
- Null Empfänger → Fehler `no_recipients`, es wird nichts gespeichert.
- Je Empfänger ein `TimelineEntry(kind=MESSAGE, actor=Autor)`.
- **Versand im Hintergrund** (Entscheidung des Menschen): Die Anfrage speichert
  nur die Mitteilung und die Verlaufseinträge, sie verschickt keine Mails. Für
  `MESSAGE` wird also kein `on_commit`-Versand angemeldet. Die Mails verschickt
  der `tick`-Lauf (alle 5 Minuten) über `on_timeline`, z. B. über `catch_up` oder
  einen eigenen Schritt davor. So bricht Senden bei großen Veranstaltungen oder
  langsamem Mailserver nicht ab. Jede Mail geht höchstens einmal raus
  (`tl:<id>`). Die Mitteilung steht sofort auf „Meine Anmeldung“.
- Ein `tick`-Lauf darf nicht an einer langen Mitteilung hängen bleiben, die nach
  drei Tagen aus dem `catch_up`-Fenster fällt. Ein Eintrag wird verschickt, bis er
  eine `SentMail` hat; das Fenster für `MESSAGE` muss das sicherstellen.

**Mail**
- `choose_template`: `MESSAGE` → Vorlage `mailing/message.txt`, sofern die
  Anmeldung beim Versand noch aktiv ist (sonst keine Mail, wie bei
  `event_changed`).
- Betreff: der Betreff der Mitteilung in der Sprache der Anmeldung, mit dem
  Titel der Veranstaltung davor, z. B. „Workshop KI: Bitte Laptop mitbringen“.
- Text: Anrede, Mitteilungstext, ein Satz „Diese Mitteilung kommt vom Team der
  Veranstaltung“, dann Footer mit Link auf „Meine Anmeldung“. Antwortadresse =
  Kontaktadresse. Kein ICS.
- Bestätigungs-, Vorläufig- und Nachrückermail bekommen einen Satz „Das Team hat
  Hinweise zu dieser Veranstaltung veröffentlicht, siehe ‚Meine Anmeldung‘“, wenn
  für die Anmeldung beim Versand mindestens eine Mitteilung sichtbar ist.

**Sichtbarkeit auf „Meine Anmeldung“** (`my_registration`)
- Neues Feld `messages: [{id, subject, body, created_at}]` in der Sprache der
  Anmeldung (mit Rückfall auf Deutsch), neueste zuerst.
- Enthalten sind:
  - jede Mitteilung, für die diese Anmeldung einen `MESSAGE`-Eintrag hat;
  - jede `statuses`-Mitteilung, deren Status den aktuellen Status der Anmeldung
    enthält, solange die Anmeldung aktiv ist und ihre Adresse (falls verlangt)
    bestätigt ist.
- Abgesagte oder abgelehnte Anmeldungen sehen nur ihre zugestellten
  Mitteilungen. Kein Autor im öffentlichen Teil.

**Verwaltung** (`/api/manage/`, nur Team der Veranstaltung wie bei der
Teilnehmerliste; Systemadmin und Admins der Einrichtung wie bei anderen
Teamseiten)
- Liste der Mitteilungen einer Veranstaltung: Datum, Betreff (de), Zielgruppe,
  Empfängerzahl, Autor.
- Detail: beide Fassungen und die Empfänger (Name, Status beim Lesen).
- Vorschau der Empfängerzahl für eine Zielgruppe, damit der Bestätigungsdialog
  die Zahl nennen kann. Ein GET ändert nichts.
- Senden (POST). Keine PATCH- oder DELETE-Route.
- Fehler als `{"code", "fields"?}`: z. B. `no_recipients`, Pflichtfelder,
  Längen, ungültiger Status.
- Gesperrte oder abgesagte Veranstaltungen: Senden folgt denselben Regeln wie
  andere Schreibaktionen (`check_event_writable`). Nach dem Ende der
  Veranstaltung ist Senden weiter erlaubt (z. B. „Folien unter …“), bis zur
  Löschfrist.

**Oberfläche**
- Neuer Reiter „Mitteilungen“ im Editor der Veranstaltung mit `intro`:
  ```
  Mitteilungen                                   [Neue Mitteilung]
   28.11., 14:05  Bitte Laptop mitbringen   Bestätigt, Vorläufig · an 23 · R. Rolf
   20.11., 09:12  Folien online              an 4 Ausgewählte · A. Beispiel
  ```
- „Neue Mitteilung“:
  ```
  An:      [x] Bestätigt (21)  [x] Vorläufig (2)  [ ] Nachrückerliste (4)
           Auch wer später dazukommt, sieht die Mitteilung auf „Meine Anmeldung“.
  Betreff: [TranslatableField de/en, Übersetzungsvorschlag]
  Text:    [TranslatableField mehrzeilig]
                                     [Abbrechen] [An 23 Personen senden]
  ```
  Die Zahlen schließen Personen mit unbestätigter Adresse aus. Vor dem Senden
  fragt `useConfirm()` mit der Empfängerzahl nach, der Fokus liegt auf
  „Abbrechen“. Danach meldet die Seite „Wird in den nächsten Minuten an
  23 Personen verschickt“. In der Liste steht, solange noch Mails offen sind,
  „wird verschickt (12 von 23)“.
- Teilnehmerliste: neue Sammelaktion „Mitteilung an Ausgewählte“. Sie öffnet
  dasselbe Formular mit „An: 7 ausgewählte Personen“ statt der Statuswahl.
- Teilnehmerdetail: Verlaufseintrag „Mitteilung: <Betreff>“, verlinkt auf das
  Detail.
- „Meine Anmeldung“ (öffentliches Bundle): Abschnitt „Mitteilungen“ mit Datum,
  Betreff und Text (Zeilenumbrüche erhalten, kein HTML). Er fehlt ganz, wenn
  es keine gibt.

## Dem Umsetzenden überlassen

- Genaue API-Pfade und Form der Antworten.
- Ob `Message` in `registrations` oder in einem eigenen kleinen App liegt.
- Ob die Statuszahlen der Vorschau aus einem eigenen Endpunkt oder aus dem
  Senden-Endpunkt mit `dry_run` kommen.
- Wie die Links im öffentlichen Text gezeigt werden (reiner Text genügt;
  automatische Verlinkung optional, nur wenn sicher und im Bundle-Budget).
