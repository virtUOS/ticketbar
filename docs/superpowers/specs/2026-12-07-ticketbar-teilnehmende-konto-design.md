# Uni-Plätze, Konto für Teilnehmende, Themenbereiche – Design

Stand: 2026-12-07 · Status: Entwurf zur Freigabe · Anlass: manuelle Review
Grundlage: `2026-11-24-ticketbar-design.md` (§5, §6.2, §6.4, §6.8, §6.9, §7 Stufe 3)

## 1. Worum es geht und warum

Drei Wünsche aus der manuellen Review. Sie hängen über den Uni-Login zusammen.

1. **Plätze nur für Uni-Angehörige.** Ein Kontingent, das nur buchen kann, wer sich mit
   Uni-Login ausweist. Bei Bedarf gilt es nur für bestimmte Gruppen, z. B. nur
   Mitarbeitende für einen internen Workshop.
2. **Konto für Teilnehmende** (Stufe 3 der Ursprungs-Spec). Es braucht kein Passwort, man
   kommt per Uni-Login oder per Mail-Link hinein. Es zeigt alle eigenen Anmeldungen und
   füllt das Formular vor, auch mit freiwillig gemerkten Antworten auf häufige Fragen.
   Externe sind ausdrücklich gemeint: Mitglieder der Nachbarhochschule, Tagungsgäste,
   Bürgerinnen und Bürger, die öfter zu Veranstaltungen kommen.
3. **Themenbereiche mit Abo.** Das HOI will Menschen, die sich für „Startup, Gründung und
   Innovation“ interessieren, regelmäßig erreichen. Andere Themen wie „KI“ werden von
   mehreren Einrichtungen vertreten. Abos verwaltet man im Konto, sie gehen aber auch
   ohne Konto.

**Erfolg heißt:** Eine Uni-Angehörige bucht einen Uni-Platz auch auf der TYPO3-Seite mit
einem Klick, ohne Passwort, wenn sie schon am Uni-Login angemeldet ist. Ein Stammgast
sieht alle Anmeldungen an einem Ort und tippt Name und Ernährung nicht jedes Mal neu.
Wer „KI“ abonniert, bekommt höchstens einmal pro Woche eine Mail mit neuen
KI-Veranstaltungen, egal von welcher Einrichtung.

## 2. Ziele, Nicht-Ziele, Anti-Ziele

**Ziele**
- Kontingente lassen sich auf Uni-Konten beschränken, mit „Alle Uni-Konten“ oder
  Merkmal plus Werte wie bei den Login-Regeln.
- Der Uni-Login funktioniert auch im eingebetteten Formular (iframe in TYPO3).
- Konto ohne Passwort per Uni-Login oder Mail-Link, für Uni-Angehörige und Externe.
- Das Konto zeigt eigene Anmeldungen, merkt sich Name und freiwillig Antworten auf
  Fragen aus Vorlagen, verwaltet Abos und lässt sich löschen.
- Hochschulweite Themenbereiche mit betreuenden Einrichtungen, Abo mit oder ohne Konto,
  Wochen-Sammelmail und Nachrichten der Betreuenden.

**Nicht-Ziele**
- Kein Passwort, keine Zwei-Faktor-Anmeldung für Teilnehmende.
- Kein Zusammenführen mehrerer Adressen zu einem Konto: eine Adresse, ein Konto.
- Keine Einwilligung „darf mich zu Folgeformaten einladen“ je Einrichtung (§6.8 der
  Ursprungs-Spec). Das Konto bekommt nur einen Platz dafür. Die Abos decken den Hauptfall ab.
- Kein Embed für Themenbereichslisten (§6.9). Das kommt später.
- Keine Statistik zu Abos außer der Zahl der Abonnierenden.
- Keine Login-Pflicht für das normale öffentliche Formular.

**Anti-Ziele**
- Ein Konto gibt **keinerlei** Rechte in der Verwaltung, auch nicht durch einen Fehler in
  einer einzelnen Rechteprüfung (siehe §4, Bauweise 2).
- Daten werden nicht heimlich veranstaltungsübergreifend zusammengeführt. Gemerkt wird
  nur, was die Person ausdrücklich merken lässt, und sie sieht und löscht es im Konto.
- Niemand bekommt eine Liste der Abonnierenden, auch die Betreuenden nicht.
- Abos werden kein Spam: höchstens eine Sammelmail und eine Nachricht der Betreuenden je
  Thema pro Woche, Abbestellen mit einem Klick.
- Es entsteht kein Erklärungsbedarf: keine zweite Themen-Ebene, keine neue Rolle.

## 3. Rahmen und Vorgaben (gelten unverändert)

- **Ein GET ändert nie Zustand.** Mail-Link-Login, Abo-Bestätigung und Abbestellen
  zeigen eine Seite mit Knopf, gespeichert wird per POST.
- **Platzentscheidungen nur unter `select_for_update()` der Veranstaltung.** Auch die
  Prüfung des Uni-Nachweises gegen die Regel des Kontingents geschieht dort, in
  `services.register()`.
- Die Platzvergabe-Regeln bleiben im Django-freien Kern `registrations/engine/`.
- Das **öffentliche Bundle** bleibt ohne Cookies (`credentials: "omit"`), mit Import-Grenze
  und mit einem Budget von 120 KiB gzip. Neue öffentliche Seiten laden als eigene Chunks
  (`lazy`), damit das Formular nicht wächst.
- **Mails sind idempotent.** Mails zu einer Anmeldung entstehen weiter aus Verlaufseinträgen
  (`tl:<id>`). Die neuen Mails hängen an keiner Anmeldung und bekommen eigene Schlüssel
  (§8). Das erweitert die Regel in `CLAUDE.md`, die dort nachzutragen ist.
- **Hintergrundjobs** laufen über `python manage.py tick` (Host-Cron alle 5 Minuten).
- Paketcode von basicbar wird nicht lokal gepatcht (§5.1).
- UI-Texte Englisch als Key, Deutsch übersetzt; Rückfragen per `useConfirm()`; jede Seite
  mit `intro`.

## 4. Gewählte Bauweise (Approaches)

**Bauweise 1 – Wie das Formular (auch im iframe) vom Login erfährt**
- **A – Fenster plus kurzlebiger Nachweis (gewählt).** „Mit Uni-Login anmelden“ öffnet ein
  kleines Fenster auf ticketBAR. Dort läuft der OIDC-Login. Hat die Person schon eine
  Sitzung beim Uni-Login, ist das Fenster sofort wieder zu. Das Formular bekommt einen
  Nachweis (§5.2) und schickt ihn als Header mit. Das öffentliche Bundle bleibt cookiefrei
  und funktioniert in jedem Browser, auch eingebettet.
- B – Cookies im iframe (`SameSite=None`, Storage Access API): Der Login würde „bleiben“.
  Safari und Firefox spielen aber nur mit Hürden mit, und die einfache Regel „das
  öffentliche Bundle sendet nie Cookies“ fiele weg.
- C – Zum Login immer auf die ticketBAR-Seite wechseln: am einfachsten, aber man verlässt
  die TYPO3-Seite mitten in der Anmeldung. C bleibt als Ausweg, wenn Fenster blockiert sind.

**Bauweise 2 – Was ein Konto technisch ist**
- **A – Eigenes Teilnehmenden-Konto, getrennt vom Verwaltungs-`User` (gewählt).** Es hängt
  an einer geprüften Adresse und hat eine eigene Sitzung. Uni-Login und Mail-Link führen
  beide dorthin, aber nie zu einem `User` oder einer Verwaltungs-Sitzung. Damit ist die
  Spec-Regel „Teilnehmende haben keinerlei Rechte in der Verwaltung“ baulich gesichert.
  **Das ersetzt §5 der Ursprungs-Spec** („Es gibt ein User-Modell“) für Teilnehmende.
- B – Der vorhandene `User` für alle, Mail-Link-Konten ohne `subject`: Das spart ein
  Modell, aber die Trennung hinge an jeder einzelnen Rechteprüfung.

**Bauweise 3 – Themenbereiche**
- **A – Hochschulweiter Themenkatalog mit betreuenden Einrichtungen (gewählt).** Ein Thema
  heißt für alle gleich und wird genau einmal abonniert, egal wie viele Einrichtungen es
  bedienen.
- B – Themen je Einrichtung (Ursprungs-Spec §5/§6.9) plus übergreifende Schlagworte: zwei
  Ebenen, die man erklären muss. **A ersetzt** „jeder Themenbereich gehört zu genau einem
  Veranstalter“ aus §5 und §6.9 der Ursprungs-Spec.

## 5. Stufe A – Uni-Plätze

### 5.1 Uni-Login für Teilnehmende (Grundlage für alle Stufen)

Heute legt jeder OIDC-Callback (`basicbar_auth`, mozilla-django-oidc) per
`AUTHENTICATION_BACKENDS` einen `User` an und startet eine Verwaltungs-Sitzung. Für
Teilnehmende braucht es einen **zweiten Login-Weg**, der beides nicht tut:

- Eigene Views in ticketBAR, z. B. `/teilnahme/oidc/start/` und
  `/teilnahme/oidc/callback/`. Sie nutzen die Bausteine von mozilla-django-oidc
  (Autorisierungsanfrage mit `state`/`nonce`, Token-Tausch, Token- und Claim-Prüfung),
  rufen aber weder `auth.authenticate` noch `auth.login` auf. Es entsteht kein `User`, und
  `MAX_USERS` bleibt unberührt.
- Gleicher Client, gleiche Einstellungen (`OIDC_*`) wie für die Verwaltung. Beim IdP
  muss dafür eine **zweite Redirect-URI** eingetragen werden (Betrieb, §11).
- Ein Versuch mit `prompt=none` (stilles SSO, wie `SilentLoginView`) zuerst; klappt er
  nicht, folgt der normale Login im selben Fenster.
- Das Ergebnis ist ein **Uni-Login-Ereignis**: Login-Merkmale (`claims`), E-Mail, Vor- und
  Nachname, Zeitpunkt. Wohin es geht, entscheidet der Aufrufer: Nachweis fürs Formular
  (§5.2) oder Konto-Sitzung (§6.2).
- Ohne E-Mail-Claim gibt es keinen Nachweis (Fehlercode, verständliche Meldung).
- Falls sich zeigt, dass das ohne Änderung an basicbar-auth nicht sauber geht: Änderung
  im basicbar-Repo vorschlagen, nicht lokal patchen.

### 5.2 Nachweis fürs Formular

- Das Formular erzeugt eine zufällige **Kopplungs-ID** und öffnet das Login-Fenster mit
  ihr. Nach dem Login speichert der Server den Nachweis unter dieser ID. Das Formular holt
  ihn per POST ab (Abfrage alle 2 s, höchstens 5 Minuten). Das funktioniert unabhängig
  davon, ob Browser Speicher im iframe trennen oder der IdP die Verbindung zum
  öffnenden Fenster kappt (COOP). Zusätzlich darf das Fenster per `postMessage` Bescheid
  geben, damit es schneller geht. Nötig ist das nicht.
  *(Entscheidung des Entwurfs)*
- **Der Nachweis ist ein undurchsichtiger Schlüssel** zu einer Zeile auf dem Server
  (`ParticipantProof`: Claims, E-Mail, Name, erstellt, läuft ab). Er ist **30 Minuten**
  gültig, mehrfach nutzbar innerhalb der Frist, wird von `tick` nach Ablauf gelöscht. Die
  Claims verlassen den Server nicht. Das Formular bekommt nur E-Mail, Name und die Liste
  der Uni-Kontingente dieser Veranstaltung, für die die Regel passt.
- Mitgeschickt als Header (z. B. `X-Ticketbar-Proof`) bei der Anmeldung, nicht als Cookie.
- **Eine Konto-Sitzung, die per Uni-Login entstand, zählt ebenfalls als Nachweis**, aber
  nur 12 Stunden nach diesem Login. Danach ist ein neuer Uni-Login nötig, damit Regeln mit
  aktuellen Merkmalen geprüft werden. Ein Konto, das per **Mail-Link** geöffnet wurde,
  ist **nie** ein Uni-Nachweis, auch nicht bei einer Uni-Adresse.
- Einen Uni-Platz zu buchen legt **kein Konto** an (siehe §6.3 für das Häkchen).
- **Gibt es zur Adresse aus dem Uni-Login schon ein Konto**, wird der Uni-Login im Formular
  zugleich eine Konto-Sitzung (Art `uni`, §6.1). Die Person hat ihre Adresse ja eben
  nachgewiesen, also darf das Formular Name und gemerkte Angaben vorausfüllen.
  *(Entscheidung des Entwurfs)*

### 5.3 Kontingent: zwei Schalter statt Zugangsart

`Quota.access` (`public`/`code`) wird ersetzt durch zwei unabhängige Schalter:

| Feld | Bedeutung |
|---|---|
| `requires_code` | Nur mit Einladungscode (heute `access = "code"`) |
| `uni_only` | Nur mit Uni-Login |
| `uni_rule_all` | Regel „Alle Uni-Konten“ (vorbelegt `true`) |
| `uni_rule_key`, `uni_rule_values` | sonst: Merkmal plus Werte, wie `LoginRule` |

- Migration: `code` → `requires_code = true`, alles andere bleibt öffentlich. Keine
  Verhaltensänderung für bestehende Kontingente.
- Die Regel wird mit der vorhandenen `organizers.rules.rule_matches` gegen die Claims
  des Nachweises geprüft. Gleiche Normalisierung, gleiche Formulareingabe wie bei den
  Login-Regeln, mit dem Gruppen-Merkmal vorbelegt. Eine Regel ohne Werte gibt es nicht
  (`required`).
- **Beide Schalter zusammen** sind erlaubt („VIP-Plätze nur für eingeladene
  Mitarbeitende“). Dann braucht es Code **und** passenden Nachweis.
- Ein persönlicher Code, der an eine Adresse gebunden ist, wird gegen die Adresse der
  Anmeldung geprüft, bei Uni-Login also gegen die E-Mail aus dem Login.
- Verwaltung: Im Kontingent-Editor stehen zwei Schalter. „Nur mit Uni-Login“ klappt die
  Regel auf. Die Kontingentliste zeigt ein Badge „Uni“ neben „Code“.

### 5.4 Platzvergabe

In `engine/allocation.choose_quota` bekommt die Auswahl die Menge der Uni-Kontingente,
für die der Nachweis passt (die Regelprüfung geschieht vorher in `services`, der Kern
bleibt Django-frei):

1. Mit Code: das Kontingent des Codes. Verlangt es zusätzlich Uni-Login, muss es in der
   Menge sein, sonst Fehler `uni_login_required`.
2. Ohne Code, mit Nachweis, in dieser Reihenfolge:
   1. ein passendes Uni-Kontingent mit genug freien Plätzen (zuerst auslaufend),
   2. ein öffentliches Kontingent mit genug freien Plätzen (zuerst auslaufend),
   3. die Warteliste eines passenden Uni-Kontingents,
   4. die Warteliste eines öffentlichen Kontingents.

   Ein freier Platz geht also immer vor der Warteliste, und Uni geht vor öffentlich. So
   bleiben öffentliche Plätze für Externe frei, ohne dass jemand unnötig wartet.
   *(Entscheidung des Entwurfs)*
3. Ohne Code und ohne Nachweis: wie heute nur öffentliche Kontingente.

Innerhalb jeder Stufe gilt die heutige Reihenfolge (zuerst auslaufend).

**Begleitpersonen** zählen auch in Uni-Kontingenten wie heute mit und belegen dort Plätze;
die Regel wird nur für die anmeldende Person geprüft. Wer das nicht will, setzt die
Begleitpersonen der Veranstaltung auf 0. *(Entscheidung des Menschen)*

**Kontingent nachträglich umstellen:** „Nur mit Uni-Login“ einschalten oder die Regel
ändern ist abgelehnt (`quota_has_waitlist`), solange das Kontingent Wartende hat, denn
deren Merkmale wurden nie geprüft. Bestätigte und vorläufige Anmeldungen behalten ihren
Platz. *(Entscheidung des Entwurfs)*

**Nachrücken:** Ein frei gewordener Platz eines Uni-Kontingents geht **nur an Wartende
desselben Kontingents**, nie an die öffentliche Warteliste, weil wir die Merkmale später
nicht mehr prüfen können. Öffentliche Plätze rücken wie heute nach, an Wartende
öffentlicher Kontingente. Wer auf der Warteliste eines Uni-Kontingents steht, wartet dort;
das passiert nach Schritt 2 oben nur, wenn auch öffentlich kein Platz frei war. Wird ein
Uni-Kontingent zum Stichtag in ein anderes freigegeben (`release_to`), gehen die Plätze
dorthin; in ein Uni-Kontingent hinein rücken nur dessen eigene Wartende nach.
*(Entscheidung des Entwurfs)*

### 5.5 Anmeldung mit Nachweis

- E-Mail kommt aus dem Login und ist im Formular nicht änderbar. Name ist vorausgefüllt
  und änderbar (Titel, Vor-, Nachname).
- `email_verified_at = now`, kein Double-Opt-in nötig.
- Der Verlaufseintrag `registered` vermerkt `{"uni_login": true}`. Claims werden an der
  Anmeldung **nicht** gespeichert.
- `already_registered` prüft wie heute nach Adresse.

### 5.6 Öffentliches Formular

- **Ohne Nachweis, wenn es offene Uni-Kontingente gibt:** Hinweis „Für Uni-Angehörige
  gibt es weitere Plätze“ mit Knopf „Mit Uni-Login anmelden“. Gibt es *nur*
  Uni-Kontingente, ersetzt der Knopf das Formular.
- Der öffentliche Zustand der Veranstaltung (`state`, „ausgebucht“ usw.) berücksichtigt
  Uni-Kontingente getrennt, damit Gäste nicht „frei“ sehen, wenn nur Uni-Plätze frei sind.
- **Mit Nachweis:** Kopfzeile im Formular „Angemeldet als … (Uni-Login)“ mit „Abmelden“
  (vergisst den Nachweis im Formular).
- Blockiert der Browser das Fenster: Link „Auf ticketBAR anmelden“ zur Veranstaltungsseite
  von ticketBAR in neuem Tab (Bauweise 1 C).
- Der Uni-Login funktioniert gleich im Embed und auf ticketBARs eigener Veranstaltungsseite.
- Neue Fehlercodes mit Texten in `lib/errors.ts` des öffentlichen Bundles:
  `uni_login_required`, `uni_rule_mismatch`, `proof_expired`, `proof_no_email`.

## 6. Stufe B – Konto für Teilnehmende

### 6.1 Datenmodell (eigene App, z. B. `participants`)

- `Account`: E-Mail (eindeutig, klein geschrieben), Titel, Vor- und Nachname, Sprache,
  erstellt, zuletzt benutzt, Ankündigung der Löschung verschickt am. Kein Bezug zu
  `accounts.User`.
- `AccountSession`: undurchsichtiger Schlüssel (gehasht gespeichert), Konto, Art
  (`uni` | `mail`), Zeitpunkt des Uni-Logins (für §5.2), Claims nur bei `uni` und nur für
  die 12 Stunden, läuft nach 30 Tagen ohne Nutzung ab.
- `LoginLink`: Konto-Adresse, gehashter Schlüssel, erstellt, läuft nach 15 Minuten ab,
  eingelöst am.
- `RememberedAnswer`: Konto, Fragenvorlage, Wert.

### 6.2 Anmelden

- **Seite „Mein Konto“** auf ticketBAR selbst (`/konto`), nicht im iframe. Zwei Wege:
  „Mit Uni-Login“ und „Link per E-Mail“.
- **Uni-Login:** wie §5.1. Das Konto wird über die E-Mail aus dem Login gefunden oder
  beim ersten Mal angelegt (hier will die Person ein Konto, anders als in §5.2).
- **Mail-Link:** Adresse eingeben → immer dieselbe Antwort („Wir haben dir einen Link
  geschickt, falls die Adresse stimmt“) → Mail mit Link, 15 Minuten gültig, einmal
  nutzbar. Der Link öffnet eine Seite mit Knopf „Anmelden“, eingelöst per POST. Beim
  ersten Einlösen entsteht das Konto. Drosselung je Adresse und je IP.
- **Sitzung:** Der Server gibt nach dem Login einen Einmal-Code im Fragment der Adresse
  (`/konto#login=…`). Die Seite tauscht ihn per POST gegen den Sitzungsschlüssel und
  speichert ihn im `localStorage` von ticketBAR. Mitgeschickt wird er als Header, nie als
  Cookie. So bleibt die Cookie-Regel des öffentlichen Bundles.
  *(Entscheidung des Entwurfs; das öffentliche Bundle lädt keine fremden Skripte.)*
- Im Embed ist der `localStorage` getrennt. Dort gibt es **nur den Uni-Login** (Fenster
  und Kopplung wie in §5.2). Das Formular erhält so eine Konto-Sitzung nur für diese Seite.
  Der Mail-Link öffnet sich aus dem Mailprogramm in einem neuen Tab und kann nicht ins
  iframe zurück. Darum steht im Embed stattdessen der Link „Konto auf ticketBAR öffnen“.
  *(Entscheidung des Entwurfs)*
- „Abmelden“ beendet die Sitzung auf dem Server.

### 6.3 Was das Konto tut

- **Meine Anmeldungen:** alle Anmeldungen mit der Adresse des Kontos (die Adresse ist
  durch den Login geprüft; der Abgleich hängt deshalb nicht an `email_verified_at` der
  Anmeldung). Kommende und vergangene, mit Status und Link auf „Meine Anmeldung“.
  Gelöschte Anmeldungen (Löschfrist) verschwinden.
- **Vorausfüllen:** Mit Konto-Sitzung füllt das Formular Titel, Vor- und Nachname,
  E-Mail (fest) und gemerkte Antworten (§6.4) vor. Alles ist vor dem Absenden sichtbar und
  änderbar, außer der E-Mail.
- **Häkchen „Diese Angaben in meinem Konto merken“**, vorbelegt Nein:
  - mit Konto-Sitzung: merkt Name und Antworten auf merkbare Vorlagen-Fragen;
  - mit Uni-Nachweis ohne Konto: heißt „Konto anlegen und Angaben merken“ und legt das
    Konto bei der Anmeldung an;
  - ohne beides: nicht sichtbar.
- **Gemerkte Angaben** im Konto ansehen, ändern, einzeln löschen.
- **Abos** (Stufe C) im Konto ansehen und beenden.
- **Konto löschen** (Rückfrage). Löscht Konto, Sitzungen und gemerkte Angaben. Die
  Rückfrage bietet „Abos ebenfalls beenden“ an (vorbelegt ja). Anmeldungen bleiben, sie
  gehören zur Veranstaltung.
- **Inaktivität:** 2 Jahre ohne Login → Ankündigungsmail 30 Tage vorher, dann Löschung
  durch `tick`.
- Platzhalter für Einwilligungen (später).

### 6.4 Gemerkte Antworten auf häufige Fragen

- **`Question` merkt sich ihre Herkunft:** neues Feld `template` (Fremdschlüssel auf
  `QuestionTemplate`, `SET_NULL`), gesetzt bei „Aus Vorlage“. Es dient **nur** dem
  Vorausfüllen. Änderungen an der Vorlage wirken weiter nicht auf übernommene Fragen.
  **Das lockert das Nicht-Ziel „keine Verknüpfung zwischen Frage und Vorlage“** der
  Fragenvorlagen-Spec in diesem einen Punkt. Bereits übernommene Fragen bekommen keine
  Verknüpfung nachträglich.
- **`QuestionTemplate.rememberable`** (neu, Standard aus): Systemadmins markieren, welche
  Vorlagen gemerkt werden dürfen. Nur diese bieten das Merken an.
- Vorausgefüllt wird nur, was zur Frage der Veranstaltung passt. Ist eine gemerkte Option
  gestrichen, bleibt das Feld leer, bei Mehrfachauswahl fallen nur die fehlenden weg.
  Freitext bei „Sonstiges“ wird übernommen, wenn die Frage „Sonstiges“ erlaubt.
- Eigene Fragen der Teams werden nie gemerkt oder vorausgefüllt.
- Beim Merken überschreibt die neue Antwort die alte. Eine leere Antwort löscht nichts.

## 7. Stufe C – Themenbereiche und Abos

### 7.1 Themen

- `Topic`: Name (de/en), Kurzbeschreibung (de/en), Kürzel, aktiv. **Hochschulweit**,
  gepflegt von Systemadmins auf einer neuen Seite der Systemverwaltung.
- **Betreuende Einrichtungen** je Thema (`Topic.stewards`, mehrere `Organizer`).
- **Zuordnung:** Im Veranstaltungs-Editor wählt das Team Themen aus der aktiven Liste,
  auch Themen, die es nicht betreut. Mitglieder einer betreuenden Einrichtung sehen auf
  der Themenseite der Verwaltung die zugeordneten Veranstaltungen und können eine
  Zuordnung lösen (mit Rückfrage).
- **Öffentliche Themenseite** `/themen/<kürzel>`: Beschreibung, kommende
  Veranstaltungen (nur gelistete, siehe Ordner-Spec), Abo-Formular. Die Veranstaltungsseite
  zeigt ihre Themen als Links.

### 7.2 Abo

- `Subscription`: E-Mail, Thema, Sprache, bestätigt am, Schlüssel (für Abbestellen),
  erstellt. Je Adresse und Thema höchstens ein Abo. Hängt an der Adresse, nicht am Konto.
  Das Konto zeigt die Abos seiner Adresse.
- **Ohne Konto:** Adresse eingeben → Double-Opt-in-Mail → Bestätigungsseite mit Knopf
  (POST). Unbestätigte Abos löscht `tick` nach 7 Tagen.
- **Mit Konto:** Ein Klick genügt, die Adresse ist geprüft.
- **Abbestellen:** Link in jeder Abo-Mail → Seite mit Knopf (POST). Zusätzlich
  `List-Unsubscribe` und `List-Unsubscribe-Post` (RFC 8058) für Ein-Klick in Mailprogrammen.
- Abos gelten bis zum Abbestellen oder Löschen. Sie sind von Anmeldungsfristen unberührt.

### 7.3 Wochen-Sammelmail

- `Event` bekommt `published_at` (erste Veröffentlichung; gesetzt beim Übergang nach
  „veröffentlicht“, bestehende Veranstaltungen per Migration mit dem Zeitpunkt der
  Migration, damit die erste Sammelmail nicht alles Alte schickt).
- Einmal pro Woche (Montag früh; Zeitpunkt in den Einstellungen) sammelt `tick` je
  Adresse alle Veranstaltungen ihrer Abos, die seit der letzten Sammelmail veröffentlicht
  wurden, gelistet sind und noch nicht begonnen haben. **Eine Mail je Adresse**, gegliedert
  nach Thema. Keine neuen Veranstaltungen → keine Mail.
- Verpasste Läufe holt `tick` nach. Die Woche steckt im Schlüssel, deshalb gibt es keine
  doppelte Mail.

### 7.4 Nachrichten der Betreuenden

- Mitglieder und Admins einer betreuenden Einrichtung schreiben auf der Themenseite der
  Verwaltung eine **Nachricht an die Abonnierenden** (Betreff, Text; Sprache wie bei
  Mitteilungen). Vor dem Senden zeigt eine Rückfrage die Zahl der Empfangenden.
- **Höchstens eine Nachricht je Thema und Kalenderwoche**, egal von welcher betreuenden
  Einrichtung. Ist sie verbraucht, zeigt die Seite „Diese Woche wurde schon geschrieben,
  wieder möglich ab …“, die API lehnt mit `topic_message_limit` ab. Die Prüfung läuft unter
  einer Sperre des Themas, damit zwei gleichzeitige Nachrichten nicht beide durchgehen.
  *(Entscheidung des Menschen)*
- Die Mail nennt den Absender, z. B. „House of Innovation schreibt im Thema Gründung“, und
  hat den Abbestell-Link.
- Betreuende sehen **nur die Zahl** der Abonnierenden, nie Adressen; kein Export.
- **Keine neue Rolle:** Die ausgeblendete Stufe „Redaktion“ bleibt ausgeblendet. Mitglieder
  der betreuenden Einrichtung dürfen schreiben. *(Entscheidung des Entwurfs; das ersetzt
  den Plan der Login-Regeln-Spec, `editor` dafür zu nutzen. Der Wert bleibt im Modell.)*
- Versand in Paketen über `tick`.

## 8. Mails und ihre Schlüssel

| Mail | Schlüssel |
|---|---|
| Login-Link | `login:<LoginLink-id>` |
| Ankündigung Kontolöschung | `acct-expire:<Account-id>:<Datum letzter Login>` |
| Abo bestätigen | `sub:<Subscription-id>` |
| Wochen-Sammelmail | `digest:<E-Mail-Hash>:<ISO-Jahr>-W<Woche>` |
| Nachricht an Abonnierende | `tmsg:<Nachricht-id>:<Subscription-id>` |

Alle Mails im Stil der bestehenden HTML-Mails, in der Sprache der Person.
`mail_samples` bekommt je ein Muster.

## 9. Was diese Spec ändert

- Ursprungs-Spec §5: Teilnehmende sind kein `User` (Bauweise 2 A).
- Ursprungs-Spec §5 und §6.9: Themenbereiche sind hochschulweit mit betreuenden
  Einrichtungen statt je Veranstalter (Bauweise 3 A). Schreibrechte je Themenbereich
  liegen bei den Betreuenden.
- Ursprungs-Spec §6.2: Zugang eines Kontingents sind zwei Schalter (§5.3).
- Ursprungs-Spec §6.4: Anmeldungen werden dem Konto über die geprüfte Adresse des Kontos
  zugeordnet, nicht über eine bestätigte Adresse der Anmeldung.
- Ursprungs-Spec §6.8: Die Einwilligung „Folgeformate“ je Veranstalter wird verschoben.
- Fragenvorlagen-Spec: `Question.template` als Herkunft fürs Vorausfüllen (§6.4).
- Login-Regeln-Spec: `editor` wird für Abos nicht gebraucht (§7.4).
- `CLAUDE.md`: Mail-Schlüssel außerhalb von `tl:` (§8); App `participants` und neue
  öffentliche Seiten in der Projektübersicht.

## 10. Stufen und Reihenfolge

Jede Stufe ist für sich einsetzbar. *(Entscheidung des Entwurfs: eine Spec, drei Stufen,
diese Reihenfolge.)*

- **A – Uni-Plätze:** §5. Baut den Teilnehmenden-Login und den Nachweis.
- **B – Konto:** §6. Baut auf A auf.
- **C – Themenbereiche und Abos:** §7. Abos ohne Konto gehen unabhängig von B. Die Anzeige
  im Konto kommt, sobald B steht.

Anleitung (`website/anleitung/`) und Datenschutzerklärung werden je Stufe ergänzt.

## 11. Beim Bauen zuerst prüfen / organisatorisch offen

- **IdP:** zweite Redirect-URI für den Teilnehmenden-Login eintragen. Liefert der
  Uni-Login zuverlässig `email` und die Merkmale für Regeln (z. B.
  `eduPersonAffiliation`)? Funktioniert `prompt=none`?
- **Fenster aus dem iframe:** Öffnen aus dem TYPO3-iframe testen (Popup-Blocker, Sandbox-
  Attribute des iframes in TYPO3).
- **Datenschutz (organisatorisch):** Gemerkte Antworten zu Barrierefreiheit (Gesundheit)
  oder Ernährung wie halal/koscher (Religion) sind besondere Kategorien nach Art. 9 DSGVO.
  Mit dem Datenschutz klären, ob und mit welchem Einwilligungstext sie gemerkt werden
  dürfen. Bis dahin bleiben solche Vorlagen nicht merkbar (`rememberable` aus).
- Datenschutzerklärung: Konto, gemerkte Angaben, Abos, Löschfristen.

## 12. Dem Entwickler überlassen

- App-Schnitt, Namen von Modellen, Feldern, Routen und Headern.
- Konkrete Drosselungswerte, Abfrage-Takt der Kopplung, Größe der Versandpakete.
- Aussehen der Konto- und Themenseiten im Stil des öffentlichen Bundles.
- Wie der Kontingent-Editor die Regel-Eingabe der Login-Regeln wiederverwendet.
- Tests: je App Basis-Tests; Kern-Tests für die neue Kontingent-Auswahl in `engine/`;
  Import-Grenze und Bundle-Budget bleiben grün.
