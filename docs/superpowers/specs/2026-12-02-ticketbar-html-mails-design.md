# ticketBAR – HTML-Mails (Design)

Stand: 2026-12-02, Entwurf. Eigener Schritt nach den Nachfragen (dort als
„HTML-Mails als eigener Schritt danach“ vereinbart).

## Warum

Die Mails sind heute reiner Text. Aktionen stehen als Linkliste darin
(„Ich komme: https://…“, „Ja: https://…“). Das funktioniert, wirkt aber nicht
wie Knöpfe und ist bei Nachfragen und Zusagen schwer zu überblicken. Alle
ticketBAR-Mails bekommen deshalb einen gestalteten HTML-Teil mit echten Knöpfen.
Die Textfassung geht weiter mit (multipart/alternative) und sagt dasselbe.

## Ziele

- Alle 17 Mailarten (14 Teilnehmer-Mails aus `notify.py`, Team-Einladung,
  Veranstalter-Einladung, Einladungscode) haben eine HTML- und eine Textfassung.
- Beide Fassungen entstehen aus **einer** Beschreibung je Mail (Bausteine), damit
  sie nie auseinanderlaufen.
- Aktionen sind Knöpfe; jeder Abschnitt mit Knöpfen hat einen kurzen Erklärtext.
- Gestaltung wie der freigegebene Entwurf
  `2026-12-02-ticketbar-html-mails-entwurf.html` (Variante „C2 · Weiß mit roter
  Kante“).

## Nicht-Ziele

- Keine neuen Mailarten, keine geänderten Auslöser, Betreffzeilen oder Anhänge.
- Keine Formatierung (Markdown o. Ä.) für Texte, die das Team selbst schreibt
  (Mitteilungen, Fragen, Hinweise).
- Keine Vorschau der Mails in der Verwaltung.

## Anti-Ziele (wäre ein Fehlschlag, auch wenn es technisch läuft)

- Bilder oder Schriften, die beim Öffnen von außen nachgeladen werden (Tracker,
  Datenschutz; gilt wie für das öffentliche Bundle).
- Ein Knopf, der beim Anklicken Zustand ändert. Knöpfe sind Links (GET) und
  öffnen dieselben Seiten wie heute; entschieden wird erst dort per POST.
- HTML, das in Outlook oder im Dunkelmodus unlesbar wird.
- Text und HTML sagen Unterschiedliches.
- Eine Mail geht wegen eines HTML-Fehlers gar nicht raus.

## Gestaltung (freigegeben)

Vorlage ist der Entwurf `2026-12-02-ticketbar-html-mails-entwurf.html`:

- Grauer Hintergrund, weiße Karte, höchstens 600 px breit.
- Kopf: Logo (Favicon) klein, daneben „ticketBAR“ in Uni-Rot `#ad1034`.
- Anrede und Einleitungssatz.
- **Eintrittskarte:** weiße Karte mit roter Kante links (4 px `#ad1034`),
  oben der Status in Großbuchstaben, darunter der Titel fett, darunter Termin(e)
  und Ort. Rechts ein grauer Abriss, gestrichelt abgetrennt, mit gelbem Punkt
  und „TICKET“ (senkrecht). Wo das Mailprogramm senkrechte Schrift oder
  gestrichelte Ränder nicht kann (Outlook), entfällt das ersatzlos.
- **Abschnitte**, durch feine Linien getrennt: fette Überschrift, grauer
  Erklärtext, Knöpfe.
- **Knöpfe:** höchstens einer je Abschnitt voll Uni-Rot mit weißer Schrift
  (Hauptaktion), übrige weiß mit rotem Text und blassroter Umrandung.
  Icons als Schriftzeichen, keine Bilder: „✓ Ich komme“, „✕ Ich kann nicht“,
  „📅“ vor der Kalender-Überschrift.
- **Fußzeile:** „Fragen? Antworten Sie einfach auf diese Mail oder schreiben
  Sie an <Kontakt>.“ und „ticketBAR · Universität Osnabrück“.
- Deutsch in der Sie-Form wie die bestehenden Übersetzungen.

## Ansätze

1. **Zweite Vorlage je Mail** (`.html` neben `.txt`). Wenig Umbau, aber jede Mail
   doppelt; neue Sätze in zwei Fassungen pflegen, Fassungen laufen auseinander.
2. **Eine Beschreibung, zwei Ausgaben** (gewählt). Jede Mail wird als Folge von
   Bausteinen beschrieben; zwei allgemeine Vorlagen machen daraus HTML und Text.
   Größerer einmaliger Umbau, dafür sagen beide Fassungen immer dasselbe.
3. HTML automatisch aus dem Text erzeugen: verworfen, ergibt keine Abschnitte
   und Knöpfe.

Gewählt wurde 2, weil es viele Mails sind, sie sich oft ändern und Text und
HTML nicht auseinanderlaufen sollen.

## Bausteine

Eine Mail ist eine Liste von Bausteinen (Datenklassen, reines Python, ohne
Django-Import, damit sie leicht testbar sind):

| Baustein | Inhalt | HTML | Text |
|---|---|---|---|
| `Greeting` | Anrede („Hallo Alex Muster,“ / „Hallo,“) | Absatz | Zeile |
| `Paragraph` | Fließtext | Absatz | Absatz |
| `Ticket` | Status (Wort + Farbe), Titel, Termine, Ort, optional Code | Eintrittskarte | Block „Status: … / Titel / Wann: … / Wo: …“ wie heute `_details.txt` |
| `Section` | Überschrift, Erklärtext, Knöpfe | Abschnitt mit Linie | Überschrift, Text, je Knopf „Beschriftung: URL“ |
| `Button` | Beschriftung, URL, Haupt-/Nebenknopf, Icon | Knopf | „✓ Ich komme: https://…“ |
| `TeamText` | vom Team geschriebener Text | maskiert, Zeilenumbrüche als `<br>`, URLs klickbar | unverändert |
| `Footer` | Kontaktadresse (optional) | Fußzeile | Fußzeile |

Status-Farben auf der Karte (Vorschlag, Entscheidung des Builders im Rahmen):
bestätigt grün mit „✓“, vorläufig/Mail unbestätigt bernstein, Nachrückerliste
grau-blau, abgelehnt/abgesagt/Veranstaltung abgesagt grau. Der Statustext ist
derselbe wie heute (`status_line`, inkl. Zusage-Zusatz).

## Die Mails im Einzelnen

Inhalte bleiben wie in den heutigen `.txt`-Vorlagen; neu sind Abschnitte mit
Erklärtext. Wiederkehrende Abschnitte:

- **Kalender** (bei confirmed, reminder, attendance_request – wie heute
  `CALENDAR_TEMPLATES`): Überschrift „📅 In den Kalender eintragen“, Erklärtext
  („Ein Klick öffnet den Termin in Ihrem Kalender. Die Kalenderdatei (.ics) passt
  für Apple Kalender, Thunderbird und andere Programme.“ – Zusatz „Sie hängt
  auch an dieser Mail.“ nur, wenn sie tatsächlich anhängt). Bei eintägigen
  Veranstaltungen Knöpfe Google Kalender, Outlook, Kalenderdatei; bei
  mehrtägigen Knopf Kalenderdatei und Hinweis, dass „Meine Anmeldung“ jeden
  Tag einzeln anbietet (wie heute).
- **Meine Anmeldung** (alle Teilnehmer-Mails außer verify): Überschrift,
  Erklärtext („Dort sehen Sie Ihre Angaben und Mitteilungen des Teams, können
  Antworten ändern oder sich abmelden.“), Nebenknopf „Meine Anmeldung öffnen“.
  Bei abgelehnt/abgesagt/Veranstaltung abgesagt kürzerer Text ohne „abmelden“.
- **Mitteilungs-Hinweis** (`has_messages`, wie heute): ein Satz im Abschnitt
  „Meine Anmeldung“.

Je Mail:

- **verify:** Karte (Status „E-Mail nicht bestätigt“), Abschnitt „Bitte
  bestätigen Sie Ihre E-Mail-Adresse“ mit Hauptknopf „E-Mail bestätigen“ und
  Hinweis zum Verfall. Kein Abschnitt „Meine Anmeldung“.
- **confirmed:** Karte, ggf. Abschnitt „Kommen Sie?“ (Frist, Folgen, Knöpfe
  ✓/✕), Kalender, Meine Anmeldung. Erwähnt den Anhang wie heute.
- **pending, waitlisted:** Karte, Meine Anmeldung.
- **rejected, cancelled, event_cancelled, attendance_released:** Karte, Meine
  Anmeldung (kurz). event_cancelled erwähnt die anhängende Absage für den
  Kalender wie heute.
- **event_changed:** Karte mit aktuellen Daten, Einleitung nennt was sich
  geändert hat, Meine Anmeldung.
- **reminder:** Karte, Kalender, Abschnitt „Sie können nicht kommen?“ mit
  Nebenknopf zu Meine Anmeldung („Bitte melden Sie sich ab, damit jemand
  anderes nachrücken kann.“). Kein zusätzlicher Abschnitt „Meine Anmeldung“.
- **attendance_request, attendance_nudge:** Karte, Abschnitt „Kommen Sie?“ mit
  ✓/✕, (request: Kalender), Meine Anmeldung.
- **message:** Karte wie üblich, dann Abschnitt
  „Mitteilung des Teams“ mit `TeamText`, Satz zur Herkunft wie heute, Meine
  Anmeldung.
- **inquiry:** Einleitung „Das Team von … hat eine Frage an Sie:“, Abschnitt mit
  Frage als Überschrift, Hinweis als Erklärtext (`TeamText`), je Antwort ein
  Nebenknopf (Ja/Nein, Optionen, „Sonstiges“, „Antworten“), Erklärsatz „Ein
  Klick öffnet Ihre Anmeldung mit der Antwort vorausgewählt; gespeichert wird
  erst mit ‚Absenden‘.“, Meine Anmeldung. Keine Karte nötig; Titel steht in der
  Einleitung (Entscheidung des Builders, ob eine kleine Karte ohne Status
  besser aussieht).
- **invite_code:** Karte mit Titel, Termin(en), Ort, Status-Zeile „Einladung“,
  im Abriss bzw. in der Karte gut lesbar der Code. Abschnitt „Jetzt anmelden“
  mit Hauptknopf „Zur Anmeldung“, Gültigkeit als Erklärtext. Fußzeile ohne
  Kontaktadresse („Fragen? Antworten Sie einfach auf diese Mail.“).
- **team_invitation, organizer_invitation:** keine Karte. Einleitung wie heute,
  Abschnitt „Einladung annehmen“ mit Hauptknopf und Gültigkeit, Fußzeile
  „Fragen? Antworten Sie einfach auf diese Mail, um <Einladende> zu erreichen.“

Wörtliche Texte legt der Plan fest; die Sätze oben sind die inhaltliche
Vorgabe. Englisch ist die Quellsprache (i18n-Key), Deutsch steht in
`backend/locale/de/LC_MESSAGES/django.po`.

## Technik

- **Beschreibung je Mail:** eine Funktion je Mailart liefert die Bausteinliste
  aus dem heutigen Kontext (`notify.on_timeline`, `invitations`,
  `invite_codes`). Die heutige Logik, welche Mail wann geht, bleibt unverändert.
- **Ausgabe:** zwei Vorlagen (`mailing/layout.html`, `mailing/layout.txt`) oder
  gleichwertige Renderer erzeugen aus der Liste HTML und Text. Die
  `.txt`-Vorlagen je Mail entfallen.
- **HTML-Technik:** Tabellen-Layout und Inline-Styles (Outlook, Gmail),
  Systemschrift, keine `<style>`-Blöcke als einzige Quelle für Wichtiges, keine
  neue Bibliothek nötig. `<meta name="color-scheme" content="light">`; Farben so
  wählen, dass erzwungenes Invertieren (Outlook/Gmail dunkel) lesbar bleibt
  (keine weiße Schrift auf Bild, Logo mit eigenem rotem Grund). Ein unsichtbarer
  Vorschautext (Preheader) mit dem Einleitungssatz.
- **Maskieren:** alles, was aus Daten kommt (Name, Titel, Ort, Teamtexte,
  Optionen), wird im HTML maskiert. Nur `TeamText` macht Zeilenumbrüche und
  `http(s)`-URLs zu HTML.
- **Logo:** `favicon-32`-Motiv als PNG (z. B. 44 px für hohe Auflösung),
  im Repo unter `backend/mailing/static/` o. Ä., beim Versand als eingebettetes
  Bild angehängt (`multipart/related`, `Content-ID`, `inline`). Wird nicht in
  `SentMail` gespeichert.
- **Speichern:** `SentMail` bekommt `body_html` (`TextField`, leer erlaubt) per
  Migration. `send_once(..., html=...)` speichert es; `_deliver` baut eine
  `EmailMultiAlternatives` mit Text als Hauptteil und HTML als Alternative,
  Logo und Kalenderanhang wie bisher. Zeilen ohne `body_html` (vor dem Umbau
  angelegt) gehen als reiner Text raus.
- **Robustheit:** scheitert das Erzeugen des HTML oder das Einbetten des Logos,
  geht die Mail als reiner Text (geloggt). Scheitert schon das Zusammenstellen
  der Bausteine, gilt der heutige Weg: `on_timeline_id` fängt den Fehler,
  `catch_up` versucht es erneut. Eine zweite Text-Notfassung ohne Bausteine gibt
  es nicht (Entscheidung beim Schreiben, siehe unten).
- **Löschen/Aufbewahrung:** `body_html` enthält personenbezogene Daten und wird
  wie `body_text` mit der Anmeldung gelöscht (Kaskade besteht schon).

## Prüfen

- Tests je Mailart: beide Fassungen werden erzeugt, enthalten dieselben URLs,
  der Text enthält alle Knopf-URLs, das HTML enthält keine nicht maskierten
  Daten (Test mit `<script>` im Titel/Namen/Teamtext).
- Test: Mail ohne `body_html` geht als reiner Text; Mail mit HTML ist
  `multipart/alternative` mit eingebettetem Logo und unverändertem ICS-Anhang.
- Test: HTML-Fehler → Textmail geht trotzdem.
- Bestehende Tests, die Mailtexte prüfen, werden an die neue Textfassung
  angepasst, nicht abgeschwächt.
- Für das Ansehen in echten Programmen: Mailpit als Dienst in
  `docker-compose.yml` (nur Entwicklung) – Entscheidung des Builders, ob das
  in diesen Schritt gehört oder ein Befehl genügt, der alle Mailarten als
  `.eml` in einen Ordner schreibt. Sichtprüfung in Outlook (Web/Desktop),
  Apple Mail, Thunderbird, Gmail, jeweils hell und dunkel, ist Teil der
  Abnahme; durchgeführt vom Menschen, nicht automatisiert.

## Dem Builder überlassen

- Namen und Ablage der Module und Datenklassen.
- Ob die Ausgabe über Django-Vorlagen oder Python-Renderer läuft.
- Feinwerte (Abstände, Grautöne, Statusfarben) im Rahmen des Entwurfs.
- Wörtliche Erklärtexte im Rahmen der Vorgaben oben.

## Entscheidungen beim Schreiben (zur Prüfung)

- Keine Text-Notfassung neben den Bausteinen; Fehler beim Zusammenstellen laufen
  über die bestehende Wiederholung (`catch_up`).
- Die Textfassung bekommt die neuen Überschriften und Erklärtexte; Tests prüfen
  URLs und Aufbau weiterhin streng.
- Teamtexte bleiben ohne Formatierung; im HTML werden nur Zeilenumbrüche und
  Links übernommen.
- Logo als eingebettetes Bild (Content-ID), nicht nachgeladen.
- Mailpit oder `.eml`-Export zum Ansehen: Entscheidung im Plan.
