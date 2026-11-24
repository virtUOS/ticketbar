# ticketBAR – Entwurf

Stand: 2026-11-24 · Status: Entwurf zur Freigabe

## 1. Worum es geht und warum

ticketBAR organisiert die **Anmeldung zu kostenlosen Veranstaltungen** der
Universität Osnabrück. Erster Nutzer ist das Projekt **House of Innovation
(HOI)** mit regelmäßigen Workshops und Veranstaltungen; später wird das Tool
**Kommunikation und Marketing (KM)** angeboten, die heute eine als kompliziert
empfundene WordPress-Lösung nutzen.

Heute läuft die Anmeldung bei HOI über **Powermail-Formulare in TYPO3**. Das
erzeugt drei Probleme, die ticketBAR lösen soll:

1. **Eine Veranstaltung einzurichten kostet zu viel.** Jedes Formular muss in
   TYPO3 aufwendig angelegt werden; echte Listen (CSV) kann nur der
   Powermail-Admin ziehen, und diese Rolle bleibt bewusst klein, weil sie
   schulungsintensiv ist.
2. **Keine Steuerung bei Andrang.** Man kann eine Veranstaltung nicht
   schließen, wenn schnell viele Anmeldungen kommen; Kontingente,
   automatische Annahme bis zu einer Grenze oder Nachrückerlisten gibt es nicht.
3. **Zuständigkeit und Kontakt zerfasern.** Anmeldemails landen in Znuny, es
   ist unklar, wer reagiert; den Kontakt zu den Angemeldeten halten Leute in
   eigenen Notizen und Excel-Dateien.

**Erfolg heißt:** Eine HOI-Mitarbeiterin ohne Schulung stellt in wenigen
Minuten einen Workshop online, die TYPO3-Seite zeigt ihn ohne weitere
TYPO3-Arbeit, und das ganze Team sieht jederzeit dieselbe aktuelle Liste mit
Status – ohne Excel nebenher. Teilnehmende wissen jederzeit, woran sie sind.

## 2. Ziele, Nicht-Ziele, Anti-Ziele

**Ziele**
- Veranstaltungen schnell und ohne Schulung anlegen, mit Ort, Beschreibung,
  Kontingenten und Annahmeregeln.
- Plätze steuern: Kontingente (Frühbucher, VIP-Reserve, Einladungscodes),
  automatische Annahme bis N, Prüfung durch das Team, Nachrückerliste, Not-Aus.
- Klarer Status für Teilnehmende, jederzeit abrufbar ohne Mail-Suche.
- Möglichst einfacher Anmeldeprozess, Konto optional.
- Erinnerungen, Kalendereinträge, QR-Tickets und Check-in.
- Kommunikation mit Teilnehmenden überwiegend über **Aktionen** (Nachfragen mit
  Antwort-Buttons, Mitteilungen) statt Mail-Pingpong.
- In TYPO3 einbettbar; eigenes Backend für Organisatoren im Stil der BAR-Tools.

**Nicht-Ziele**
- Jede Form von Bezahlung oder Abrechnung. Es geht nur um kostenlose
  Veranstaltungen.
- Ein eigener Posteingang oder Helpdesk in ticketBAR. Freie Rückfragen
  bearbeitet man weiter in Znuny oder im eigenen Postfach.
- Wallet-Pässe (Apple/Google) in den ersten Stufen; sie kommen später (§9).
- Eine TYPO3-Extension in PHP.

**Anti-Ziele** (wäre ein Fehlschlag, selbst wenn es technisch funktioniert)
- ticketBAR wird so erklärungs- und schulungsbedürftig wie Powermail. Jede
  Funktion, die man erklären muss, ist ein Warnsignal; im Zweifel weglassen
  oder hinter eine sinnvolle Voreinstellung legen.
- ticketBAR wird eine weitere Webseite, die jemand regelmäßig auf neue
  Nachrichten kontrollieren muss.
- Teilnehmende werden bevormundet: Freie Antworten per Mail bleiben erlaubt,
  auch wenn Buttons der bevorzugte Weg sind.
- Personendaten werden heimlich veranstaltungsübergreifend zusammengeführt.

## 3. Rahmen und Vorgaben

- **Stack wie BasicBar** (`~/dev/basicbar`): Projektgerüst aus dem
  Copier-Template (`pipx run copier copy --vcs-ref HEAD …`), Django + DRF,
  React + Vite + Tailwind mit `@basicbar/ui`, `basicbar-auth` (OIDC über
  mozilla-django-oidc, Keycloak in der Entwicklung), Docker Compose, Caddy,
  Postgres. Paketcode wird nie lokal gepatcht (BasicBar-Grundregel).
- **Konventionen der BAR-Tools**: Apache-2.0 mit SPDX-Headern, UI-Texte
  Englisch als i18n-Key und Deutsch als Übersetzung, Oberfläche Deutsch und
  Englisch, keine Browser-Dialoge (`useConfirm`-Muster wie kalkulierBAR), jede
  Seite erklärt sich mit einem kurzen `intro`, Pflege im Frontend statt im
  Django-Admin (wie kalkulierBAR ADR-0004).
- **Organisatoren und Admins** melden sich ausschließlich per OIDC an.
- **Datenschutz**: Teilnehmerdaten gehören zur jeweiligen Veranstaltung (§6.8).
- Es gibt **keinen Termin** für die erste echte HOI-Veranstaltung; gebaut wird
  in sinnvoller Reihenfolge, jede Stufe für sich einsetzbar.

## 4. Gewählte Bauweise (Approaches)

Für drei Bauentscheidungen wurden Alternativen abgewogen; gewählt wurde
jeweils **A**.

**4.1 Kundenansicht in TYPO3**
- **A – iframe-Embed nach dem Muster von orientierBAR (gewählt).** Schlankes
  eigenes Bundle unter `/embed`, Höhenanpassung über `embed-resizer.js`,
  Freigabe der Ursprünge über eine `FRAME_ANCESTORS`-Einstellung (CSP
  `frame-ancestors`), Anleitung für die Redaktion wie
  `orientierbar/docs/embedding.md`. Unabhängig vom TYPO3-CSS, im Haus erprobt.
- B – Web-Component direkt im TYPO3-DOM: nativer, aber CSS-Kollisionen,
  CORS/Cookies, keine Vorlage im Haus.
- C – TYPO3-Extension gegen eine ticketBAR-API: am nativsten, aber
  PHP-Entwicklung in einem zweiten Ökosystem; für KM ohne Extension unpassend.

**4.2 Hintergrundjobs** (Erinnerungen, Nachrücken, Kontingentfreigaben,
Zusage-Fristen, Löschfristen, Mail-Abruf)
- **A – Cron + idempotente Management-Befehle (gewählt)**, wie
  `run_notifications` in kalkulierBAR und `desks_tick`/`desks_daily` in
  ausleihBAR: jede Mail über einen eindeutigen Schlüssel höchstens einmal,
  verpasste Läufe werden nachgeholt.
- B – Celery/Redis: feinerer Takt, aber ein neuer Betriebsbaustein, den kein
  BAR-Tool hat.

**4.3 Mail-Eingang**
- **A – IMAP-Funktionspostfach, das ticketBAR per Cron abruft (gewählt).**
  Die Uni muss nur ein Postfach einrichten. Zuordnung über eine Kennung in der
  Antwortadresse (Plus-Adresse `…+<token>@…`) bzw. ersatzweise im Betreff.
- B – Einlieferung per MTA-Pipe oder Webhook: sofort, aber braucht
  Mailserver-Konfiguration, die die Uni eher nicht macht.

**Weitere Grundsätze**
- **Eine Anwendung, zwei Oberflächen:** öffentliche Teilnehmerseiten (Embed
  plus eigenständige Seiten wie „Meine Anmeldung“, Nachfragen, Ticket) und das
  Organisatoren-Backend (SPA wie die anderen BAR-Tools). Der Embed-Code
  importiert nicht aus dem Backend-Teil (Import-Grenze wie orientierBAR).
- **Seiten, die man aus Mails heraus öffnet, laufen nicht im iframe**, sondern
  direkt auf ticketBAR.

## 5. Veranstalter und Rollen

**Eine Installation für die ganze Uni, gegliedert in Veranstalter**
(entschieden). Ein *Veranstalter* ist eine Einrichtung wie HOI oder KM und
existiert ab Stufe 1. Jede Veranstaltung, jeder Ort, jeder Themenbereich, jede
Einwilligung und jede Statistik gehört zu genau einem Veranstalter. Ein
Veranstalter hat einen Namen (der z. B. in der Einwilligung „HOI darf mich zu
Folgeformaten einladen“ steht), ein Logo optional und eine Standard-Kontaktadresse.

| Rolle | Wer | Anmeldung |
|---|---|---|
| Teilnehmende | jede Person | ohne Konto, optional Konto per Mail-Link oder OIDC |
| Organisator | Mitglied einer Gruppe, die beim Veranstalter freigegeben ist | nur OIDC |
| Team einer Veranstaltung | Organisatoren, die an einer Veranstaltung mitarbeiten | nur OIDC |
| Veranstalter-Admin | vom System-Admin je Veranstalter benannt | nur OIDC |
| System-Admin | IdP-Gruppe für Admins (Muster `basicbar-auth`) | nur OIDC |

- **System-Admins** legen Veranstalter an, benennen deren Admins, sehen die
  Gesamtstatistik und können jede Veranstaltung sperren oder löschen.
- **Veranstalter-Admins** pflegen für ihren Veranstalter Orte, Themenbereiche,
  Schreibrechte je Themenbereich, Gruppen mit Anlegerecht und sehen dessen
  Statistik; sie können Veranstaltungen ihres Veranstalters sperren oder
  löschen.
- Je Veranstalter wird festgelegt, **welche Gruppen Veranstaltungen anlegen
  dürfen**; „alle OIDC-Konten“ ist eine erlaubte Einstellung.
- Wer eine Veranstaltung anlegt, ist im Team. Alle im Team haben dieselben
  Rechte an der Veranstaltung.
- *(Entscheidung des Entwurfs)* **Team erweitern:** Personen, die sich schon
  einmal per OIDC angemeldet haben, über eine Personensuche; alle anderen
  über einen Einladungslink per Mail, der nach der ersten OIDC-Anmeldung
  einlöst.
- *(Entscheidung des Entwurfs)* **Teilnehmende und Organisatoren sind
  getrennt geprüft:** Ein OIDC-Login als Teilnehmerin (Stufe 3) gibt keinerlei
  Rechte im Backend. Organisatorenrechte entstehen nur über die
  Gruppenfreigabe des Veranstalters bzw. die Team-Mitgliedschaft. Es gibt ein
  User-Modell (auf `AbstractBasicUser`); die Rechte werden je Anfrage aus
  Gruppen und Mitgliedschaften abgeleitet.
- *Beim Bauen zu prüfen:* ob der Uni-IdP Gruppen-Claims liefert, die
  „Gruppen mit Anlegerecht“ abbilden können; `basicbar-auth` bildet heute nur
  eine Admin-Gruppe ab. Mögliche Paketerweiterung nach der Rule of Two.

## 6. Fachliche Bausteine

### 6.1 Veranstaltung
- Titel, Kurztext, Beschreibung (Rich Text, `RichTextEditor` aus
  `@basicbar/ui`), Bild optional, Beginn/Ende (auch mehrtägig), Ort (aus
  Ortsvorlage oder frei), Online-Link optional, Sprache(n), Themenbereiche,
  Team, Kontaktkanal für Rückfragen (§6.6), Anmeldezeitraum.
- Lebenszyklus: **Entwurf → veröffentlicht → (pausiert) → beendet**; außerdem
  **abgesagt** (alle Angemeldeten werden benachrichtigt). Admins können
  problematische Veranstaltungen sperren oder löschen.
- **Not-Aus:** Das Team kann die Anmeldung mit einem Klick pausieren und
  wieder öffnen.
- **Anmeldeformular**: Name und E-Mail fest; weitere Fragen je Veranstaltung
  aus einem kleinen Satz Feldtypen (Auswahl, Mehrfachauswahl, Ja/Nein, kurzer
  Text). Fragen lassen sich auch **nachträglich** hinzufügen; dann werden sie
  zur Nachfrage an bereits Angemeldete (§6.5).
- Veranstaltung **kopieren** als Vorlage für die nächste Ausgabe.
- *(Entscheidung des Entwurfs, bitte prüfen)* **Ein Termin = eine
  Veranstaltung.** Mehrtägige Veranstaltungen haben eine Anmeldung, ein Ticket
  und einen Check-in je Tag ist nicht vorgesehen. Wiederkehrende Workshops
  entstehen per Kopieren und lassen sich über einen Themenbereich bündeln.
  Reihen mit einer Anmeldung für mehrere Termine sind vorerst nicht geplant.
- **Begleitpersonen** (entschieden): Eine Anmeldung ist immer genau eine
  Person. Optional erlaubt eine Veranstaltung bis zu N Begleitpersonen je
  Anmeldung (Anzahl, ggf. Namen). Sie belegen Plätze im selben Kontingent,
  haben aber keinen eigenen Status, kein eigenes Ticket und keine eigene
  Mailadresse; der Check-in erfasst die Anzahl der erschienenen Personen. Je
  Veranstaltung und Mailadresse ist nur eine aktive Anmeldung erlaubt.

### 6.2 Kontingente und Annahme
Eine Veranstaltung hat ein oder mehrere Kontingente. Gesamtkapazität = Summe
der Kontingente. Jedes Kontingent hat:

- **Plätze** (Anzahl).
- **Zugang:** öffentlich oder **nur mit Einladungscode**. Codes sind
  personalisiert (eine Person, einmal einlösbar) oder als Sammelcode (N
  Einlösungen); sie lassen sich per Mail aus ticketBAR verschicken oder als
  Link/Code kopieren, um sie per Messenger o. Ä. selbst weiterzugeben. Codes
  können befristet sein.
- **Zeitfenster** optional (z. B. Frühbucher bis Datum X).
- **Annahme:**
  - *automatisch*: angenommen, solange Plätze frei sind;
  - *nach Prüfung*: vorläufig, bis das Team annimmt oder ablehnt;
  - *automatisch bis N, danach Prüfung*.
- **Wenn voll:** Nachrückerliste oder geschlossen.
- **Was nach Ablauf passiert:** Freie Plätze eines befristeten Kontingents
  (Frühbucher, nicht eingelöste VIP-Codes) gehen zum eingestellten Datum in ein
  anderes Kontingent über.

**Bestätigung durch die Person**, je Veranstaltung einschaltbar:
- **Mailadresse bestätigen** (Double-Opt-in): Erst nach dem Klick zählt die
  Anmeldung; unbestätigte verfallen nach einer Frist und belegen bis dahin
  einen Platz.
- **Teilnahme zusagen**: X Tage vorher „Kommen Sie noch?“; ohne Zusage bis zur
  Frist wird der Platz frei.

**Nachrückerliste:** Wird ein Platz frei (Absage, Ablehnung, verfallene
Zusage), rückt die nächste Person automatisch nach und wird benachrichtigt;
bei Kontingenten mit Prüfung wird sie stattdessen als „zur Prüfung“ markiert.
Je Veranstaltung einstellbar: Nachrücken bis zu einem Zeitpunkt vor Beginn,
danach nur noch manuell.

**Regeln der Platzvergabe** *(Entscheidung des Entwurfs)*:
- Es gibt **eine Nachrückerliste je Veranstaltung**; jeder Eintrag merkt sich
  das Kontingent, in das er gehört.
- Eine öffentliche Anmeldung landet im offenen öffentlichen Kontingent, das
  **zuerst ausläuft** (Frühbucher vor allgemein). Wer einen Code einlöst,
  landet im Kontingent des Codes.
- Ein frei gewordener Platz geht zuerst an Wartende **desselben
  Kontingents**, danach an die öffentliche Warteliste in Anmeldereihenfolge.
- Wechseln Plätze nach Ablauf in ein anderes Kontingent, rücken dort
  Wartende in Anmeldereihenfolge nach.
- „Automatisch bis N, danach Prüfung“ zählt **je Kontingent**.
- Begleitpersonen zählen mit; reichen die freien Plätze nicht für die ganze
  Anmeldung, wartet sie.

**Absagen durch Teilnehmende** sind jederzeit bis zum Beginn über „Meine
Anmeldung“ möglich.

### 6.3 Status für Teilnehmende
Einheitliche Statusnamen in UI, Mails und Export:

| Status | Bedeutung |
|---|---|
| Mail unbestätigt | Double-Opt-in steht aus |
| Vorläufig | wird vom Team geprüft |
| Bestätigt | Platz sicher |
| Zusage ausstehend | Teilnahme muss bis Datum zugesagt werden |
| Nachrückerliste (Platz n) | wartet auf freien Platz |
| Abgelehnt | vom Team nicht angenommen |
| Abgesagt | von der Person oder wegen Absage der Veranstaltung |
| Eingecheckt | vor Ort erschienen |

Jeder Statuswechsel landet im Verlauf der Anmeldung (wer, wann, warum).

### 6.4 Teilnehmerseite
- **Anmeldung**: im Embed oder auf der Veranstaltungsseite von ticketBAR;
  möglichst wenige Felder; mit Konto vorausgefüllt.
- **„Meine Anmeldung“** über einen persönlichen, nicht erratbaren Link (in
  jeder Mail, als Lesezeichen nutzbar, ohne Login): Status, Ort mit Anfahrt
  und Karte, Zeit, Ticket mit QR-Code, Kalendereintrag, offene Nachfragen,
  Mitteilungen des Teams, Absagen.
- **Kalendereintrag** (ICS) zum Herunterladen und als Anhang der
  Bestätigungsmail; bei Änderungen von Zeit oder Ort wird eine aktualisierte
  Version (gleiche UID, höhere Sequenz) verschickt.
- **Ticket**: QR-Code auf „Meine Anmeldung“, in der Bestätigungsmail und als
  PDF.
- **Erinnerungen** per Mail, je Veranstaltung einstellbar (Voreinstellung
  z. B. 7 Tage und 1 Tag vorher), mit Ort, Zeit und Link auf „Meine
  Anmeldung“.
- **Kundenkonto (Stufe 3)**: ohne Passwort, Anmeldung per Mail-Link oder
  Uni-OIDC. Zeigt alle eigenen Anmeldungen und Tickets, füllt Formulare vor,
  verwaltet Abos und Einwilligungen. Anmeldungen ohne Konto mit derselben,
  bestätigten Mailadresse werden dem Konto zugeordnet.

### 6.5 Kommunikation: Nachfragen und Mitteilungen
**Leitgedanke:** Kommunikation läuft über Aktionen, nicht über Mail-Pingpong –
ohne die Teilnehmenden zu bevormunden.

- **Nachfrage**: Das Team stellt eine Frage mit vorgegebenen Antworten
  (optional „Sonstiges“ mit Freitext) an alle oder eine Auswahl der
  Angemeldeten, z. B. vergessene Ernährungseinschränkungen. Die Mail zeigt die
  Antworten als Buttons. **Ein Button öffnet eine kleine Seite mit
  vorausgewählter Antwort und einem „Bestätigen“-Knopf; gespeichert wird erst
  beim Absenden (POST).** Grund: Link-Scanner (z. B. Microsoft Safe Links)
  rufen jeden Link vorab auf; ein GET darf nie etwas ändern. Das gilt
  ausnahmslos auch für Absage, Zusage und Mail-Bestätigung. Antworten
  erscheinen sofort in Teilnehmerliste und Export.
- **Mitteilung**: Nachricht des Teams an alle oder an eine Auswahl nach Status
  (z. B. nur Bestätigte, nur Nachrückerliste), etwa kurzfristige Hinweise,
  Raumänderung, Teaser. Wird im Verlauf jeder Anmeldung vermerkt und auf
  „Meine Anmeldung“ angezeigt.
- **Interne Notiz** des Teams an einer Anmeldung (nie für Teilnehmende
  sichtbar) – ersetzt die privaten Notizen und Excel-Listen.

### 6.6 Mail-Eingang und Weiterleitung
- Jede ausgehende Mail hat eine Antwortadresse mit Kennung der Anmeldung.
- ticketBAR ruft das IMAP-Postfach ab, ordnet die Mail zu und **leitet sie
  weiter an den Kontaktkanal der Veranstaltung**: eine Znuny-Queue-Adresse
  oder die Mailadressen des Teams (je Veranstaltung eingestellt).
- Die weitergeleitete Mail bekommt oben einen Kontextblock: Veranstaltung,
  Name, Status, offene Nachfragen, Link zur Anmeldung im Backend. Reply-To
  zeigt auf die teilnehmende Person, damit man aus Znuny oder dem Postfach
  direkt antworten kann.
- Im Verlauf der Anmeldung steht nur „Antwort per Mail eingegangen,
  weitergeleitet an …“ – **ohne Inhalt**. ticketBAR speichert eingehende
  Mails nicht dauerhaft.
- Nicht zuordenbare Mails gehen an eine zentrale Adresse aus der
  Konfiguration. Automatische Antworten (Abwesenheit, Bounces) werden erkannt
  und nicht weitergeleitet; Bounces markieren die Adresse der Anmeldung als
  problematisch.
- In jeder Mail steht zusätzlich die Kontaktadresse der Veranstaltung.

### 6.7 Check-in
Das Team checkt vor Ort mit dem Smartphone ein: QR-Code scannen (Kamera im
Browser) oder in der Liste suchen und abhaken. Doppelte Scans, falsche
Veranstaltung und nicht bestätigte Anmeldungen werden deutlich angezeigt.

### 6.8 Datenschutz und Einwilligungen
- Teilnehmerdaten gehören zur **jeweiligen Veranstaltung**. Das Team sieht nur
  die Anmeldungen seiner Veranstaltungen.
- Veranstaltungsübergreifend sichtbar wird eine Person **nur mit
  ausdrücklicher Einwilligung** bei der Anmeldung, z. B. „<Veranstalter> darf
  mich zu Folgeformaten einladen“. Gespeichert werden Zeitpunkt und Wortlaut;
  Widerruf jederzeit mit einem Klick.
- Veranstaltungsübergreifende Einwilligungen gelten **je Veranstalter**.
- Personendaten einer Anmeldung werden eine einstellbare Frist nach der
  Veranstaltung gelöscht bzw. anonymisiert (Cron-Job, **je Anmeldung**).
  *(Entscheidung des Entwurfs)* Vor dem Löschen schreibt der Job die
  Statistikzahlen fest (Anmeldungen, Auslastung, Nachrückende, No-Shows je
  Veranstaltung) – schon ab Stufe 1, weil sie sich danach nicht mehr
  rekonstruieren lassen.
- Konto, Abo und Einwilligung haben eigene Fristen: bis zum Widerruf bzw. zur
  Löschung durch die Person, Konten außerdem nach z. B. 2 Jahren Inaktivität
  (mit Ankündigung per Mail). Die Löschung einer Anmeldung berührt sie nicht.
- Abos (§6.9) setzen eine bestätigte Mailadresse voraus; Abbestellen mit einem
  Klick in jeder Mail (über eine Bestätigungsseite, siehe GET-Regel §6.5).
- Datenschutz- und Barrierefreiheitserklärung wie bei orientierBAR.

### 6.9 Themenbereiche und Abos
- **Themenbereich** (Arbeitsbegriff; Alternativen „Reihe“, „Kanal“) wird von
  Admins angelegt, z. B. „Gründung“, „KI-Werkstatt“. Veranstaltungen gehören
  zu einem oder mehreren Themenbereichen.
- Abonnieren mit oder ohne Konto (Double-Opt-in). Abonnentinnen und
  Abonnenten erhalten Hinweise auf neue Veranstaltungen des Themenbereichs und
  Nachrichten berechtigter Personen (§5).
- Ein Embed kann eine einzelne Veranstaltung oder die Liste eines
  Themenbereichs zeigen.

### 6.10 Admin-Funktionen
Jeweils für den eigenen Veranstalter (System-Admins für alle, §5):
- **Orte als Vorlagen**: Name, Adresse, Raum, Anfahrt, Hinweise zur
  Barrierefreiheit, Kartenlink.
- Themenbereiche und Schreibrechte je Themenbereich.
- Gruppen, die Veranstaltungen anlegen dürfen.
- Veranstaltungen sperren oder löschen.
- **Statistik**: Veranstaltungen, Anmeldungen, Auslastung, Quote der
  Nachrückenden, No-Show-Quote, je Zeitraum und Themenbereich.

### 6.11 Backend für Organisatoren
Gestaltung nach den BAR-Tools (`@basicbar/ui`, eigene Akzentfarbe). Kern:
- Liste „Meine Veranstaltungen“ mit Auslastung je Kontingent auf einen Blick.
- Teilnehmerliste mit Status, Antworten, Notizen, Filter, Sammelaktionen
  (annehmen, ablehnen, Nachfrage, Mitteilung), Export CSV/XLSX.
- Verlauf je Anmeldung.
- Embed-Code zum Kopieren mit kurzer Anleitung.

## 7. Stufen

Jede Stufe ist für sich einsetzbar.

1. **Kern** – Veranstalter, Veranstaltungen, Orte, Begleitpersonen, Kontingente mit allen Annahmearten,
   Einladungscodes, Nachrückerliste, Anmeldung ohne Konto, Double-Opt-in,
   Status, Mails mit ICS, „Meine Anmeldung“, Team-Backend mit Liste, Notizen,
   Export, Embed, Rollen/Gruppenrechte, Löschfristen.
2. **Betreuung** – Nachfragen mit Buttons, Mitteilungen, Erinnerungen,
   Teilnahme zusagen, Mail-Eingang mit Weiterleitung, QR-Ticket und Check-in.
3. **Bindung** – Kundenkonto (Mail-Link/OIDC), Themenbereiche und Abos,
   Einwilligung für Folgeformate, Statistik.
4. **Später** – Wallet-Pässe (Apple braucht ein Developer-Zertifikat der Uni,
   Google ein Issuer-Konto; organisatorisch zu klären).

## 8. Dem Entwickler überlassen

- Datenmodell, App-Schnitt, API-Form und Komponenten im Detail.
- Ports: kollisionsfrei zu den anderen Tools wählen (belegt u. a.
  kalkulierBAR 5178/8006/8085/5437, orientierBAR 5180/8008/8087/5439).
- Akzentfarbe (OKLCH-Töne bei Copier) und Anmutung des Embeds.
- Gleichzeitigkeit bei der Platzvergabe (letzter Platz, parallele Anmeldungen)
  sicher lösen; Überbuchung darf nicht passieren.
- Spam-Schutz für die öffentliche Anmeldung (Drosselung, Honeypot wie
  orientierBAR).
- Mail-Versand (SMTP der Uni), Vorlagen, Mehrsprachigkeit der Mails nach
  Sprache der Anmeldung.
- Ob ein BasicBar-Paket etwas Neues braucht (Rule of Two: nur, was zwei Tools
  brauchen und eines erprobt hat).

## 9. Offen, organisatorisch

- IMAP-Funktionspostfach (mit Plus-Adressierung) beim Rechenzentrum beantragen.
- Wallet-Zertifikate/Konten (Stufe 4).
- Repo-Ort: Uni-GitLab (`virtuos/digitale-dienste/ticketbar`) wie
  kalkulierBAR, oder GitHub.
- Löschfrist-Voreinstellung mit dem Datenschutz abstimmen.
