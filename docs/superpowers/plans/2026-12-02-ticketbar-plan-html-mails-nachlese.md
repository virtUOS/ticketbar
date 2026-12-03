# ticketBAR HTML-Mails – Nachlese

Stand: 2026-12-02. Branch `feature/html-mails`, nicht gemergt.

## Was gebaut wurde

- **Alle 17 Mails** gehen als `multipart/alternative` raus: Textfassung plus gestaltetes HTML nach dem Entwurf C2 (weiße Karte mit roter Kante, Abriss „TICKET“, Abschnitte mit Erklärtext, Knöpfe). Betroffen sind die 14 Teilnehmer-Mails, die Team- und die Veranstalter-Einladung sowie der Einladungscode.
- **Eine Beschreibung, zwei Ausgaben:**
  - Jede Mail ist eine Liste von Bausteinen (`mailing/blocks.py`), gebaut in `mailing/compose.py`.
  - `mailing/render.py` und `templates/mailing/layout.html` machen daraus Text und HTML.
  - Die `.txt`-Vorlagen je Mail sind gelöscht.
  - Ein Test prüft für jede Mail, dass Text und HTML dieselben Links enthalten.
- **Neue Abschnitte:**
  - „In den Kalender eintragen“ mit Erklärung; bei mehrtägigen Veranstaltungen nur die Kalenderdatei.
  - „Meine Anmeldung“ mit Erklärtext.
  - „Kommen Sie?“ mit ✓/✕-Knöpfen.
  - „Sie können nicht kommen?“ in der Erinnerung.
  - „Einladung annehmen“ und „Jetzt anmelden“.
  - Bei Nachfragen ein Knopf je Antwort.
- **Teamtexte** (Mitteilungen, Fragen, Hinweise) werden im HTML maskiert. Zeilenumbrüche werden zu `<br>`, nur `http(s)`-Links werden klickbar. Satzzeichen und Anführungszeichen am Linkende gehören nicht zum Link.
- **Versand:**
  - `SentMail.body_html` (Migration `0003`).
  - Das Logo ist eingebettet (`cid:ticketbar-logo`, `multipart/related`), die Kalenderdatei hängt wie bisher an.
  - Mails ohne HTML (vor dem Umbau angelegt) gehen als reiner Text raus.
  - Scheitert das HTML, geht die Mail ebenfalls als reiner Text raus. Das gilt beim Erzeugen, beim Logo und beim Zusammensetzen.
- **Outlook:**
  - Eigene Tabelle mit 600 px Breite und Schriftvorgabe nur für Outlook.
  - Knöpfe mit Grundfarbe in der Zelle, damit nie weiße Schrift auf Weiß steht.
  - Der Abriss entfällt in Outlook ganz.
  - Knöpfe brechen auf schmalen Bildschirmen um.
- **Mails ansehen:**
  - Mailpit ist Entwicklungsdienst, erreichbar unter http://localhost:8025. Entwicklungs-Mails gehen fest dorthin.
  - `python manage.py mail_samples [--lang en]` verschickt 18 Mustermails: alle Arten plus eine mehrtägige Bestätigung. Nur mit `DEBUG`, ohne Datenbank.

## Abweichungen vom Plan und Entscheidungen während der Umsetzung

- **Knöpfe als Tabellenzelle** statt Stil am Link. Grund ist Outlook, das Hintergrund und Abstand an Links verwirft. Jeder Knopf hat eine eigene kleine Tabelle, damit die Knöpfe umbrechen können. Eine erste Fassung mit allen Knöpfen in einer Zeile wäre bei Nachfragen mit vielen Antworten auf dem Handy zu breit geworden.
- **Einladungscode:** Die Karte zeigt den Termin bei eintägigen Veranstaltungen jetzt mit Beginn und Ende, wie bei Teilnehmer-Mails. Vorher stand dort nur der Beginn. Der Code ist fett und in Festbreitenschrift gesetzt.
- **Bewusst neu formulierte Sätze:** „Ich kann nicht“ statt „Ich komme nicht“, „Sie können nicht kommen?“, „jeden Tag einzeln“. Drei bestehende Testprüfungen wurden entsprechend angepasst, keine abgeschwächt.
- **Die Nachlese entstand nach der Gesamtprüfung**, damit sie den Stand nach der Korrekturrunde beschreibt.
- **Leere Kalenderlisten** erzeugen keinen Kalender-Abschnitt.

## Offen / bewusst nicht gemacht

- **Sichtprüfung durch dich:**
  - Programme: Outlook (Windows und Web), Apple Mail, Thunderbird, Gmail, jeweils hell und dunkel, dazu ein Handy.
  - Vorgehen: `mail_samples` laufen lassen, die Mails in Mailpit als `.eml` herunterladen und öffnen.
  - Besonders ansehen:
    - Abriss „TICKET“ in Gmail (senkrechte Schrift wird dort vermutlich nicht unterstützt).
    - Schrift und Breite im klassischen Outlook.
    - Erzwungener Dunkelmodus in Outlook.com und iOS.
- **ruff:** Die CI installiert ruff ohne feste Version. Mit der aktuellen Version 0.17.6 meldet `ruff check .` 86 Fundstellen, alle aus der Zeit vor diesem Branch (meist RUF012/RUF059). Drei davon liegen in Dateien, die der Branch berührt, aber in älteren Zeilen: `mailing/models.py`, `mailing/notify.py`, `mailing/tests/test_mailing.py`. Eine feste ruff-Version oder ein Aufräumen ist ein eigener Schritt.
- **`.po`-Datei:** Sie enthält noch msgids der gelöschten Vorlagen. Das nächste `makemessages` räumt sie auf. Es wurde bewusst nicht ausgeführt, weil es die ganze Datei umformatiert.
- **Mustermails:** Die Kalenderdatei der Muster nutzt immer `METHOD:PUBLISH`, auch bei der Absage. Das betrifft nur die Entwicklung.
- **Kleinere Testlücken, bewusst gelassen:** Statusfarben, Einladungscode ohne Ablaufdatum, Einladende mit HTML im Namen. Die Maskierung ist über denselben Weg bereits geprüft.

## Prüfungen

Diese Prüfungen sind grün:
- Backend: 799 Tests, `makemigrations --check`, `msgfmt --check`.
- Frontend: vitest 402 Tests und `tsc -b`.
- Mailpit: `mail_samples` → 18 Mails.

Jede Aufgabe wurde einzeln geprüft. Aufgabe 1 brauchte zwei Korrekturrunden: Abriss und Knöpfe in Outlook, danach umbrechende Knöpfe. Die Gesamtprüfung auf dem stärksten Modell fand vier wichtige Punkte. Alle sind behoben und nachgeprüft:
- Links im Teamtext mit Satzzeichen am Ende.
- Breite und Schrift im klassischen Outlook.
- Rückfall auf reinen Text bei jedem HTML-Fehler.
- Neue ruff-Meldungen.

## Nachtrag 2026-12-03: kein Logo-Bild mehr

Auf Wunsch entfällt das eingebettete Logo. Der Kopf zeigt nur noch den Schriftzug „ticketBAR“ in Uni-Rot.
Die Mail besteht damit aus `text/plain` und `text/html` ohne `multipart/related`, und in Mailprogrammen
erscheint kein Bildanhang mehr. `mailing/assets/logo.png` ist gelöscht. Die Angaben zum Logo im Design
(`2026-12-02-ticketbar-html-mails-design.md`) sind damit überholt.
