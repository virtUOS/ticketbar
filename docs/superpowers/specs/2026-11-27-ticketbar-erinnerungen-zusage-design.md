# ticketBAR – Erinnerungen, Teilnahme zusagen, Kalenderknöpfe

Stand: 2026-11-27, Entwurf zur Freigabe. Teil von Stufe 2 (Betreuung), siehe
Hauptdesign §6.2–6.4 und §7.

## Warum

Bei HOI-Veranstaltungen erscheint teils bis zu **die Hälfte der Angemeldeten
nicht**. Plätze bleiben leer, während andere auf der Nachrückerliste stehen.
Drei Hebel:

1. **Erinnerungen** (das Mindeste): Die Veranstaltung soll nicht in Vergessenheit
   geraten.
2. **Kalendereintrag leicht machen**: Wer den Termin im Kalender hat, kommt
   eher. An der Uni gibt es kein verbindliches Kalendersystem (SOGo wird
   angeboten, Studierende nutzen, was sie wollen).
3. **Teilnahme zusagen** (vom Team je Veranstaltung einschaltbar): Wer nicht
   bestätigt, dass er kommt, gibt den Platz frei, und die Nachrückerliste rückt
   nach.

## Ziele

- Erinnerungsmails an Bestätigte, Zeitpunkte je Veranstaltung einstellbar.
- Knöpfe „Google Kalender“, „Outlook / Microsoft 365“ und „Kalenderdatei (Apple,
  SOGo, Thunderbird …)“ überall dort, wo die Person ihren Platz sieht.
- Optionale Zusage mit Anfrage, Nachfass-Mail, Frist und automatischer
  Freigabe samt Nachrücken.
- Das Team sieht in Liste und Export, wer zugesagt hat und wer noch nicht.

## Nicht-Ziele

- **Kein Kalender-Abo** (`webcal://`) – kommt sinnvoll erst mit dem Kundenkonto
  (Stufe 3): ein Abo für alle eigenen Anmeldungen.
- **Keine Kalenderdatei an jeder Mail** (irritiert); Anhänge bleiben wie heute
  (Bestätigung, Änderung, Absage).
- Keine Erinnerungen an Vorläufige, Nachrückende oder Unbestätigte (Mail).
- Kein eigener Erinnerungstext des Teams (dafür gibt es Mitteilungen).
- Keine No-Show-Statistik (Stufe 3), kein Check-in (eigenes Vorhaben).

## Anti-Ziele

- Die Platzvergabe darf sich nicht verändern; Überbuchung bleibt ausgeschlossen.
- Niemand verliert seinen Platz, ohne vorher **zwei** Mails (Anfrage und
  Nachfassen) bekommen zu haben, außer die Frist ist dafür zu kurz (siehe
  Nachrücken).
- Kein GET ändert Zustand: Knöpfe in Mails öffnen „Meine Anmeldung“, gespeichert
  wird erst per POST.
- Keine Mail doppelt (Verlaufseintrag, Schlüssel `tl:<id>`).

## Ansätze

- **A – Zusage als Zusatzangabe an der Anmeldung (gewählt).** Status bleibt
  „Bestätigt“; die Anmeldung bekommt „Zusage fällig bis“ und „zugesagt am“.
  Anzeige „Zusage ausstehend bis …“ wird daraus abgeleitet. Platzvergabe,
  Zählung, Mitteilungs-Gruppen, Statistik bleiben unberührt.
- B – neuer Status „Zusage ausstehend“: begrifflich sauberer, aber jede Stelle,
  die Bestätigte zählt oder filtert, müsste ihn kennen. Verworfen wegen des
  Risikos für die Platzvergabe.
- C – allgemeiner Mail-Zeitplan je Veranstaltung: zu viel Gerüst für den Bedarf.

## Entwurf

### Einstellungen je Veranstaltung (Reiter „Einstellungen“ o. ä.)

| Einstellung | Vorgabe | Regel |
|---|---|---|
| Erinnerungen (Tage vor Beginn) | 7 und 1 | 0–3 Werte, je 1–60, verschieden; leer = keine |
| Teilnahme zusagen | aus | |
| Zusage anfragen (Tage vor Beginn) | 5 | nur wenn an; > Frist |
| Zusage-Frist (Tage vor Beginn) | 2 | nur wenn an; ≥ 1 |

- „Tage vor Beginn“ = `starts_at − n × 24 h` (Beginn = erster Tag bei
  mehrtägigen Veranstaltungen).
- Liegt die Frist näher am Beginn als die Nachrück-Grenze
  (`promote_until_hours_before`), zeigt das Formular einen Hinweis (kein
  Fehler): frei werdende Plätze würden nicht mehr automatisch vergeben.
- Kopieren einer Veranstaltung übernimmt die Einstellungen.
- Gilt auch für bereits veröffentlichte Veranstaltungen. Einschalten wirkt ab dem
  nächsten Hintergrundlauf; Ausschalten löscht offene Fristen (niemand verliert
  danach noch seinen Platz). Änderungen der Tage wirken nur auf noch nicht
  verschickte Mails.

### Erinnerungen

- Empfänger: Anmeldungen mit Status **Bestätigt**, Mail bestätigt (bzw. keine
  Bestätigung nötig), Veranstaltung veröffentlicht und nicht begonnen.
- Fällig ist eine Erinnerung „n Tage“, sobald `starts_at − n Tage` erreicht ist.
  Eine Anmeldung, die erst **nach** diesem Zeitpunkt bestätigt wurde, bekommt
  diese Erinnerung nicht (sie hat gerade erst die Bestätigung bekommen).
- Sind mehrere Erinnerungen gleichzeitig fällig (z. B. nach Ausfall des
  Hintergrundlaufs), geht nur die **nächstgelegene** raus, die anderen gelten als
  erledigt.
- Jede Erinnerung höchstens einmal je Anmeldung und Tage-Wert (z. B. „7“); sie
  erscheint im Verlauf („Erinnerung verschickt“). Wird der Beginn verschoben,
  geht eine schon verschickte Erinnerung nicht erneut raus – darüber informiert
  bereits die Änderungsmail *(Entscheidung des Entwurfs)*.
- Fällt eine Erinnerung in die offene Zusagezeit dieser Anmeldung (Zusage
  angefragt, noch nicht zugesagt), entfällt sie – die Anfrage ersetzt sie.
- Inhalt: Titel, Zeit (alle Tage), Ort bzw. Online-Link, Kalenderknöpfe, Link
  auf „Meine Anmeldung“ mit Absagemöglichkeit („Sie können nicht? Bitte sagen
  Sie ab, damit jemand nachrücken kann.“). Sprache der Anmeldung.

### Teilnahme zusagen

Zustand an der Anmeldung: `attendance_due_at` (Frist, leer = keine Zusage nötig)
und `attendance_confirmed_at`.

1. **Anfrage** (Hintergrundlauf, ab „Zusage anfragen“): Jede bestätigte Anmeldung
   (Mail bestätigt bzw. nicht nötig) ohne Frist und ohne Zusage bekommt die
   Frist der Veranstaltung – bei verspätetem Einschalten mindestens „jetzt +
   48 h“, damit Nachfassen noch möglich ist; liegt das nicht vor dem Beginn, ist
   keine Zusage nötig *(Entscheidung des Entwurfs)* – und die Mail
   „Kommen Sie noch? Bitte bis <Datum> zusagen“ mit den Knöpfen „Ich komme“ und
   „Ich komme nicht“. Beide verlinken auf „Meine Anmeldung“ (mit vorgewählter
   Aktion); gespeichert wird erst per POST.
2. **Nachfassen**: 24 Stunden vor Fristende an alle, die noch nicht geantwortet
   haben – sofern die Anfrage mindestens 24 Stunden vorher verschickt wurde.
3. **„Ich komme“** setzt `attendance_confirmed_at`, Verlaufseintrag, keine Mail;
   „Meine Anmeldung“ zeigt „Teilnahme zugesagt“.
4. **„Ich komme nicht“** ist die bestehende Absage (sofortige Freigabe,
   Nachrücken, Absage-Mail).
5. **Frist verpasst** (Hintergrundlauf, unter `select_for_update()` der
   Veranstaltung): Anmeldung wird abgesagt mit eigenem Verlaufsgrund
   „Platz freigegeben – keine Zusage“, Mail an die Person, persönlicher Code wird
   wie bei anderen Absagen zurückgegeben, danach Nachrücken.
6. **Wer nach der Anfrage bestätigt wird** (Nachrücken, Annahme durch das Team):
   Frist = später von Veranstaltungsfrist und „jetzt + 24 h“. Liegt das nicht vor
   dem Beginn, ist keine Zusage nötig. Die Bestätigungsmail enthält dann den
   Zusage-Hinweis statt einer separaten Anfrage.
7. **Wer sich nach der Anfrage neu anmeldet** und direkt bestätigt ist, gilt als
   zugesagt (die Anmeldung ist die Zusage). Ebenso, wer nach der Anfrage seine
   Mailadresse bestätigt, und eine erneute Anmeldung nach einer Absage (neue
   Anmeldung). Wer nachrückt oder vom Team angenommen wird, fällt unter 6.
8. **Team**: kann an einer aktiven Anmeldung „Zusage eintragen“ (z. B. nach
   Telefonat), mit Verlaufseintrag; eine bereits freigegebene (abgesagte)
   Anmeldung bleibt abgesagt. Die Teilnehmerliste zeigt „zugesagt“ / „Zusage offen bis
   …“, filterbar; der Export bekommt eine Spalte „Zusage“.
9. Ändert sich der Beginn der Veranstaltung, werden offene Fristen auf die neue
   Veranstaltungsfrist gesetzt (mindestens „jetzt + 24 h“, sonst entfällt die
   Pflicht). Ändert das Team nur die Zusage-Tage, bleiben gespeicherte Fristen
   unverändert; Nachfassen richtet sich immer nach der gespeicherten Frist
   *(Entscheidung des Entwurfs)*.
10. Anfrage, Nachfassen und Erinnerungen nur bei **veröffentlichten**
   Veranstaltungen; Freigaben bei veröffentlichten und pausierten (wie
   Nachrücken). Bei abgesagten oder beendeten Veranstaltungen passiert nichts.

Statusanzeige (UI, Mails, Export): „Bestätigt – Zusage ausstehend bis <Datum>“
bzw. „Bestätigt – Teilnahme zugesagt“.

### Kalenderknöpfe

- Drei Knöpfe: **Google Kalender** (vorausgefüllte Vorlage), **Outlook /
  Microsoft 365** (vorausgefüllter Entwurf in Outlook im Web) und
  **Kalenderdatei** (bestehender Download `calendar.ics`).
- Wo: „Meine Anmeldung“ (nur bei Status Bestätigt), Bestätigungsmail,
  Erinnerungen, Zusage-Anfrage.
- Mehrtägige Veranstaltungen: Die Kalenderdatei enthält alle Tage (wie heute);
  Google/Outlook-Links können nur einen Termin – je Tag ein Link („Tag 1“, „Tag 2“
  …) auf „Meine Anmeldung“; in Mails bei mehreren Tagen nur Kalenderdatei und
  Link auf „Meine Anmeldung“.
- Die Links baut das Backend (eine Quelle für Mails und Seite); „Meine Anmeldung“
  bekommt sie über die bestehende API. Kein Aufruf fremder Dienste, bevor die
  Person klickt (öffentliches Bundle: keine Tracker, Links nur als `<a>`).
- Inhalt der Einträge: Titel, Zeit, Ort/Online-Link, Link auf „Meine
  Anmeldung“ in der Beschreibung.

## Rahmen

- Hintergrundlauf `tick` alle 5 Minuten: neue Schritte für Erinnerungen,
  Anfragen, Nachfassen und Freigaben (Freigaben vor `promote`).
- Jede Mail aus einem Verlaufseintrag (`tl:<id>`); neue Verlaufsarten für
  Erinnerung, Anfrage, Nachfassen, Zusage, Freigabe.
- Neue Mail-Texte Deutsch/Englisch nach Sprache der Anmeldung.
- Öffentliches Bundle bleibt unter 120 KiB gzip; Import-Grenze unverändert.

## Dem Entwickler überlassen

- Speicherform der Erinnerungstage (z. B. JSON-Liste am Event) und wie „schon
  verschickt“ festgehalten wird (Verlaufseintrag mit Tag-Angabe genügt, solange
  es unter Sperre geprüft wird).
- Genaue URL-Formate der Google- und Outlook-Vorlagen, Platzierung der Knöpfe.
- Mengenbegrenzung je Hintergrundlauf (wie bei Mitteilungen).
- Ob „Zusage eintragen“ im Team auch rückgängig gemacht werden kann.
