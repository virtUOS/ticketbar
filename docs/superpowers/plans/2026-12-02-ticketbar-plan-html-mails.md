# ticketBAR – HTML-Mails – Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Alle 17 ticketBAR-Mails gehen als `multipart/alternative` mit gestaltetem HTML (Knöpfe, Eintrittskarte, eingebettetes Logo) und einer gleichlautenden Textfassung raus.

**Architecture:** Jede Mail wird als Liste von Bausteinen beschrieben (`mailing/blocks.py`, reines Python). `mailing/compose.py` baut diese Liste je Mailart aus dem heutigen Kontext; `mailing/render.py` erzeugt daraus Text (Python) und HTML (Django-Vorlage `mailing/layout.html`, Autoescape an). `SentMail` speichert zusätzlich `body_html`; `send.build_message` setzt die MIME-Struktur samt Logo zusammen. Die `.txt`-Vorlagen je Mail entfallen.

**Tech Stack:** Django 5.1 (`django.core.mail`, `email.mime`), PostgreSQL; Mailpit (nur Entwicklung).

**Spec:** `docs/superpowers/specs/2026-12-02-ticketbar-html-mails-design.md`, Gestaltung: `docs/superpowers/specs/2026-12-02-ticketbar-html-mails-entwurf.html`

## Global Constraints

- Branch `feature/html-mails`, nie auf `main`. Commits mit Trailer `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`, Dateien einzeln stagen.
- SPDX-Header (`Apache-2.0`, `Copyright 2026 Universität Osnabrück (virtUOS)`) in jeder neuen Quelldatei, auch in `layout.html` (als `{# … #}`).
- Auslöser, Betreffzeilen, Schlüssel (`tl:<id>`, `team-invite:…`, `org-invite:…`, `invite-code:…`), Empfänger, `reply_to` und ICS-Anhänge bleiben unverändert.
- Knöpfe sind Links (GET) auf dieselben URLs wie heute (`manage_url`, `verify_url`, `attend_url`, `answer_url`, `calendar_file_url`, `links_for`, `invitation_url`, `code_url`).
- Nichts wird von außen nachgeladen: keine `<img src="http…">`, keine Web-Fonts, kein Tracking-Pixel. Einziges Bild: Logo per `cid:ticketbar-logo`.
- Alles aus Daten (Name, Titel, Ort, Optionen, Fragen, Teamtexte, Code) wird im HTML maskiert. Nur `TeamText` und `Section(team_text=True)` wandeln Zeilenumbrüche in `<br>` und `http(s)://`-URLs in Links; andere Schemata (`javascript:` usw.) nie.
- Bestehende englische Sätze (msgids) bleiben wörtlich, wo der Inhalt gleich bleibt; neue Sätze Englisch als msgid, Deutsch Sie-Form in `backend/locale/de/LC_MESSAGES/django.po`, danach `compilemessages`.
- Farben: Uni-Rot `#ad1034`, Abriss-Punkt `#c99400`, Text `#1f2328`, Erklärtext `#5f6770`, Seitengrund `#f3f4f5`, Rahmen `#dfe2e5`, Nebenknopf-Rand `#d9a3ae`. Statusfarben: `ok` `#1e6b34` (mit „✓ “), `wait` `#8a5a00`, `info` `#2f5d8a`, `muted` `#5f6770`.
- Tabellen-Layout, Inline-Styles, max. 600 px, Systemschrift (`-apple-system,"Segoe UI",Helvetica,Arial,sans-serif`), `<meta name="color-scheme" content="light">`, versteckter Preheader.
- Fußzeile Teilnehmer-Mails: bestehender Satz „Questions? Contact us at %(contact_email)s or simply reply to this mail.“ plus Zeile `ticketBAR · Universität Osnabrück` (nicht übersetzt).
- Befehle: `docker compose exec backend python manage.py test`, `… ruff check .` (siehe CLAUDE.md).

## Review Focus

1. **Teamtext mit HTML oder Skript** (`<script>`, `<b>`, `"><img src=x>`, `javascript:alert(1)` in Mitteilung, Frage, Hinweis, Titel, Name): erscheint im HTML maskiert als Text, nur `http(s)`-URLs werden Links. Test in Task 1 und Task 4.
2. **Mail aus der Zeit vor dem Umbau** (`SentMail` ohne `body_html`, z. B. beim Deploy wartend in `retry_pending`): geht als reiner Text, unverändert. Test in Task 2.
3. **Logo fehlt oder HTML-Erzeugung wirft**: Mail geht als reiner Text, genau einmal, Fehler geloggt. Test in Task 2 (Logo) und Task 3 (Rendern).
4. **Mehrtägige Veranstaltung**: Karte listet alle Tage; Kalender-Abschnitt nur Knopf „Kalenderdatei“ plus Hinweis auf „Meine Anmeldung“. Test in Task 3.
5. **Sprache**: eine englische Anmeldung bekommt keine deutschen Bausteintexte und umgekehrt; alle neuen Überschriften und Knöpfe sind übersetzt. Test in Task 3 und Task 4.

---

## Dateiübersicht

- Neu: `backend/mailing/blocks.py`, `backend/mailing/render.py`, `backend/mailing/compose.py`, `backend/mailing/templates/mailing/layout.html`, `backend/mailing/assets/logo.png`, `backend/mailing/management/commands/mail_samples.py`, Migration `backend/mailing/migrations/0003_sentmail_body_html.py`.
- Geändert: `backend/mailing/models.py`, `send.py`, `notify.py`, `invitations.py`, `invite_codes.py`, `locale/de/LC_MESSAGES/django.po`, `docker-compose.yml`, `README.md`, `CLAUDE.md` (Ports).
- Entfällt: alle `backend/mailing/templates/mailing/*.txt`.
- Tests: neu `backend/mailing/tests/test_render.py`, `test_compose.py`, `test_html_send.py`, `test_samples.py`; angepasst: bestehende Mail-Tests (nur wo sich Texte wirklich ändern).

---

### Task 1: Bausteine und Renderer

**Files:**
- Create: `backend/mailing/blocks.py`, `backend/mailing/render.py`, `backend/mailing/templates/mailing/layout.html`, `backend/mailing/assets/logo.png`
- Modify: `backend/locale/de/LC_MESSAGES/django.po` (neue msgid `When: %(when)s` → „Wann: %(when)s“)
- Test: `backend/mailing/tests/test_render.py`

**Interfaces:**
- Produces (`blocks.py`, ohne Django-Import, `@dataclass(frozen=True)`):
  - `Button(label: str, url: str, primary: bool = False, icon: str = "")`
  - `Greeting(text: str)`, `Paragraph(text: str)`, `TeamText(text: str)`
  - `Ticket(status: str, tone: str, title: str, dates: list[str], location: str = "", code: str = "")` – `tone` ∈ `"ok" | "wait" | "info" | "muted"`; `dates` sind fertig formatierte Zeitspannen, eine je Tag.
  - `Section(heading: str, text: str = "", buttons: list[Button] = (), icon: str = "", team_text: bool = False)`
  - `Footer(lines: list[str])`
  - `Mail(blocks: list, preheader: str = "")`
- Produces (`render.py`, darf Django importieren):
  - `render_text(mail: Mail) -> str`
  - `render_html(mail: Mail) -> str`
  - `render_both(mail: Mail) -> tuple[str, str]` – Text immer; HTML `""`, wenn `render_html` wirft (`logger.exception`).
  - `LOGO_CID = "ticketbar-logo"`, `LOGO_PATH` (Pfad zu `assets/logo.png`).

Logo: `frontend/public/apple-touch-icon.png` nach `backend/mailing/assets/logo.png` kopieren (180 px, im HTML mit `width="28" height="28"` angezeigt; Pillow ist nicht installiert, also kein Umrechnen).

**Textfassung** (Blöcke durch eine Leerzeile getrennt, Ergebnis wie heute `_tidy`: keine drei Zeilenumbrüche, endet mit genau einem `\n`):
- `Greeting`/`Paragraph`/`TeamText`: Text unverändert.
- `Ticket`: `gettext("Status: %(status_line)s")`, Titel, bei einem Tag `gettext("When: %(when)s")`, bei mehreren `gettext("Dates:")` und je Tag eine Zeile, dann ggf. `gettext("Where: %(location)s")` und ggf. `gettext("Your invitation code: %(code)s")` (bestehende msgid).
- `Section`: `icon + " " + heading` (ohne Icon nur heading), nächste Zeile `text`, dann je Knopf `"{icon} {label}: {url}"` (ohne Icon `"{label}: {url}"`).
- `Footer`: Zeilen untereinander.

**HTML** nach dem Entwurf C2 (Kopf mit `<img src="cid:ticketbar-logo" alt="" width="28" height="28">` und „ticketBAR“; Karte mit roter Kante links, Status in Großbuchstaben in Statusfarbe, Titel fett, Tage untereinander, Ort; Abriss grau, gestrichelt, gelber Punkt, „TICKET“ senkrecht; Abschnitte mit Linie oben, Überschrift fett, Erklärtext grau, Knöpfe; Fußzeile). `primary`-Knopf: Grund `#ad1034`, weiße Schrift; sonst weiß mit Rand `#d9a3ae`, Schrift `#ad1034`. Preheader als versteckter `div` direkt nach `<body>`. `html lang` = aktive Sprache.

- [ ] **Step 1: Tests schreiben** in `test_render.py`:
  - `test_text_sections_and_buttons`: `Mail([Greeting("Hallo A,"), Section("Kommen Sie?", "Bitte bis X.", [Button("Ich komme", "https://x/a?attend=1", True, "✓")])])` → Text enthält `"Kommen Sie?\nBitte bis X.\n✓ Ich komme: https://x/a?attend=1"`.
  - `test_text_ticket_single_and_multi_day`: ein Tag → `"When: …"`-Zeile (unter `translation.override("en")`); zwei Tage → `"Dates:"` und beide Zeilen; `location=""` → keine `"Where:"`-Zeile.
  - `test_html_escapes_data`: Titel, Status, Heading, Button-Label und Paragraph mit `<script>alert(1)</script>` → im HTML nur `&lt;script&gt;`, nie `<script>`.
  - `test_team_text_linkifies_only_http`: `TeamText('Siehe https://a.de/x?y=1&z=2\n<b>x</b> javascript:alert(1)')` → `<a href="https://a.de/x?y=1&amp;z=2"`, `<br>`, `&lt;b&gt;`, kein `href="javascript:`.
  - `test_html_has_buttons_logo_preheader`: Haupt-Knopf-URL als `href`, `cid:ticketbar-logo`, Preheader-Text, `color-scheme`, kein `src="http`.
  - `test_render_both_falls_back_to_text_only`: `render_html` per `mock.patch` wirft → `render_both` liefert `(text, "")` und loggt (`assertLogs("mailing.render", "ERROR")`).
- [ ] **Step 2:** `docker compose exec backend python manage.py test mailing.tests.test_render` → FAIL (Modul fehlt).
- [ ] **Step 3:** `blocks.py`, `render.py`, `layout.html`, Logo anlegen. HTML über `render_to_string("mailing/layout.html", {"mail": mail, "lang": …})`; Linkify für `TeamText` in Python mit `django.utils.html.escape` + Regex `https?://[^\s<>"]+` (nach dem Maskieren), Ergebnis `mark_safe`.
- [ ] **Step 4:** Test erneut → PASS; `ruff check .` sauber.
- [ ] **Step 5: Commit** `feat: Mail-Bausteine und Renderer für Text und HTML`.

### Task 2: Speichern und Versand mit HTML

**Files:**
- Modify: `backend/mailing/models.py`, `backend/mailing/send.py`
- Create: `backend/mailing/migrations/0003_sentmail_body_html.py`
- Test: `backend/mailing/tests/test_html_send.py`

**Interfaces:**
- Consumes: `render.LOGO_CID`, `render.LOGO_PATH`.
- Produces:
  - `SentMail.body_html = models.TextField(blank=True, default="")`.
  - `send_once(key, *, to, subject, body, reply_to, attachments=(), registration=None, html="")` – speichert `html` in `body_html` (nur beim Anlegen, wie die übrigen Felder).
  - `build_message(*, to, subject, text, html, reply_to, attachments) -> EmailMessage` – wird von `_deliver` und Task 5 genutzt.

MIME-Struktur bei `html`:
```
multipart/mixed                       (nur wenn Anhänge da sind, sonst entfällt diese Ebene)
├─ multipart/alternative
│  ├─ text/plain; charset=utf-8
│  └─ multipart/related
│     ├─ text/html; charset=utf-8
│     └─ image/png  Content-ID: <ticketbar-logo>, Content-Disposition: inline; filename="ticketbar.png"
└─ text/calendar …                    (über das bestehende _attach)
```
Ohne `html` (oder wenn `LOGO_PATH` nicht lesbar ist – dann `logger.warning`) entsteht dieselbe Nachricht wie heute (nur Text + Anhänge). Umsetzung mit `EmailMultiAlternatives` und einem selbst gebauten `MIMEMultipart("related")` als Alternative bzw. durch Überschreiben von `message()`; der Weg ist frei, die Struktur oben ist Pflicht.

- [ ] **Step 1: Tests schreiben:**
  - `test_html_mail_structure`: `send_once("k1", …, html="<p>x</p>", attachments=[ICS])` → `mail.outbox[0].message()` durchlaufen (`walk()`): Inhaltstypen in Reihenfolge enthalten `multipart/alternative`, `text/plain`, `multipart/related`, `text/html`, `image/png` (mit `Content-ID` `<ticketbar-logo>`), `text/calendar`; `SentMail.body_html == "<p>x</p>"`.
  - `test_text_only_without_html`: `send_once` ohne `html` → kein `text/html`-Teil, `body_html == ""`.
  - `test_legacy_row_without_html_is_retried_as_text`: `SentMail.objects.create(key="k2", …, body_text="b")` (kein HTML) mit `FailOnceBackend`-Muster aus `test_mailing.py` → `retry_pending()` verschickt reinen Text.
  - `test_missing_logo_sends_text_only`: `mock.patch("mailing.send.LOGO_PATH", "/nonexistent.png")` → Mail geht genau einmal, ohne `text/html`, Warnung geloggt.
  - `test_retry_keeps_html`: erster Versand scheitert (`FailOnceBackend`), `retry_pending()` → zweite Mail hat `text/html`.
- [ ] **Step 2:** Tests → FAIL.
- [ ] **Step 3:** Migration (`makemigrations mailing --name sentmail_body_html`), `send_once`, `build_message`, `_deliver` umsetzen.
- [ ] **Step 4:** Alle Mailing-Tests → PASS (`manage.py test mailing`).
- [ ] **Step 5: Commit** `feat: SentMail speichert HTML, Versand als multipart/alternative mit Logo`.

### Task 3: Teilnehmer-Mails zu Status, Termin und Erinnerung

**Files:**
- Create: `backend/mailing/compose.py`
- Modify: `backend/mailing/notify.py`, `backend/locale/de/LC_MESSAGES/django.po`
- Delete: `verify.txt`, `confirmed.txt`, `pending.txt`, `waitlisted.txt`, `rejected.txt`, `cancelled.txt`, `event_cancelled.txt`, `event_changed.txt`, `reminder.txt`
- Test: `backend/mailing/tests/test_compose.py`, bestehende Tests in `mailing/tests/`

**Interfaces:**
- Consumes: Task 1 (Bausteine, `render_both`), Task 2 (`send_once(..., html=)`).
- Produces (`compose.py`, aufzurufen innerhalb von `translation.override`):
  - `participant_mail(template: str, context: dict) -> Mail` – wirft `KeyError` für unbekannte Vorlagen (Task 4 ergänzt die übrigen).
  - Hilfen, die Task 4 und 5 nutzen: `ticket(context, *, status=None, tone=None) -> Ticket`, `calendar_section(context, *, attached: bool) -> Section`, `my_registration_section(context, *, short=False) -> Section`, `participant_footer(context) -> Footer`, `format_dates(days) -> list[str]` (gleiche Formate wie heute `_details.txt`: `DATETIME_FORMAT – TIME_FORMAT` am selben Tag, sonst `DATETIME_FORMAT – DATETIME_FORMAT`).
- `notify.on_timeline` ergänzt im Kontext `"status"` (`registration.status`) und `"unverified"` (`_needs_verification`) und `"with_ics"` (`_with_ics(...)`), ruft `participant_mail`, dann `render_both` und `send_once(..., body=text, html=html)`. Für Vorlagen, die `participant_mail` (noch) nicht kennt, bleibt bis Task 4 der alte `.txt`-Weg.

Tonzuordnung in `ticket()`: `unverified` oder `pending` → `wait`; `confirmed` → `ok`; `waitlisted` → `info`; sonst `muted`. Statustext = `context["status_line"]`.

Inhalt je Mail (bestehende Sätze = vorhandene msgids aus den `.txt`; **neu** = neue msgid, Deutsch in Klammern):
- Gemeinsam: `Greeting("Hello %(name)s,")`, dann Einleitung als `Paragraph`, dann `ticket(...)`, dann Abschnitte, dann `participant_footer`. Preheader = Einleitungssatz.
- `calendar_section`: Icon `📅`, Überschrift **neu** „Add to your calendar“ („In den Kalender eintragen“), Text **neu** „One click opens the event in your calendar. The calendar file (.ics) works with Apple Calendar, Thunderbird and other programs.“ („Ein Klick öffnet den Termin in Ihrem Kalender. Die Kalenderdatei (.ics) passt für Apple Kalender, Thunderbird und andere Programme.“), bei `attached` zusätzlich **neu** „It is also attached to this mail.“ („Sie hängt auch an dieser Mail.“). Ein Tag: Knöpfe **neu** „Google Calendar“ („Google Kalender“), „Outlook“, **neu** „Calendar file“ („Kalenderdatei“). Mehrere Tage: nur „Calendar file“ und Text-Zusatz **neu** „My registration offers each day individually.“ („Unter „Meine Anmeldung“ finden Sie jeden Tag einzeln.“).
- `my_registration_section`: Überschrift **neu** „My registration“ („Meine Anmeldung“), Text **neu** „There you can see your details and notes from the team, change answers or cancel your registration.“ („Dort sehen Sie Ihre Angaben und Mitteilungen des Teams, können Antworten ändern oder sich abmelden.“); `short=True`: **neu** „There you can see your details.“ („Dort sehen Sie Ihre Angaben.“). Bei `has_messages` steht der bestehende Satz aus `_messages_hint.txt` davor. Knopf **neu** „Open my registration“ („Meine Anmeldung öffnen“) → `manage_url`.
- Abschnitt „Kommen Sie?“ (confirmed mit `attend_open`, Task 4 nutzt ihn auch): Überschrift **neu** „Are you coming?“ („Kommen Sie?“), Text **neu** „Please confirm by %(due)s. Without confirmation, your place will be released so that someone else can take it.“ („Bitte sagen Sie bis %(due)s zu. Ohne Zusage geben wir Ihren Platz frei, damit jemand anderes nachrücken kann.“), Knöpfe **neu** „I'm coming“ („Ich komme“, Icon ✓, primary) → `attend_yes_url`, **neu** „I can't come“ („Ich kann nicht“, Icon ✕) → `attend_no_url`. `due` mit `DATETIME_FORMAT`.
- **verify:** Einleitung **neu** „thank you for registering. Please confirm your email address to complete your registration.“ („vielen Dank für Ihre Anmeldung. Bitte bestätigen Sie Ihre E-Mail-Adresse, um die Anmeldung abzuschließen.“); Karte; Abschnitt Überschrift **neu** „Confirm your email address“ („E-Mail-Adresse bestätigen“), Text bestehend „If you do not confirm in time, your registration will lapse.“, Knopf **neu** „Confirm email address“ („E-Mail-Adresse bestätigen“, primary) → `verify_url`. Kein „Meine Anmeldung“.
- **confirmed:** Einleitung bestehend; ggf. „Kommen Sie?“; `calendar_section(attached=with_ics)`; `my_registration_section`.
- **pending, waitlisted:** Einleitung bestehend; Karte; `my_registration_section`.
- **rejected, cancelled, event_cancelled:** Einleitung bestehend; Karte; `my_registration_section(short=True)`.
- **event_changed:** Einleitung bestehend (mit `changes`); Karte; `my_registration_section`.
- **reminder:** Einleitung bestehend (Plural/heute wie in `reminder.txt`); Karte; `calendar_section(attached=False)`; Abschnitt Überschrift **neu** „Can't make it?“ („Sie können nicht kommen?“), Text **neu** „Please cancel your registration so that someone else can take your place.“ („Bitte melden Sie sich ab, damit jemand anderes nachrücken kann.“), Knopf „Open my registration“ → `manage_url`. Kein weiterer „Meine Anmeldung“-Abschnitt.

- [ ] **Step 1: Tests schreiben** in `test_compose.py` (über echte Anmeldungen wie in `test_mailing.py`, Mail aus `mail.outbox`, HTML über `alternatives[0][0]`):
  - `test_confirmed_mail_has_buttons_in_both_versions`: Text und HTML enthalten `manage_url`, `calendar.google.com`, `calendar.ics`; HTML hat `Meine Anmeldung öffnen` und `In den Kalender eintragen`; Text hat `Sie hängt auch an dieser Mail.` (ICS hängt an).
  - `test_confirmed_with_attendance_shows_coming_section`: mit Frist → Text enthält `"Kommen Sie?"`, `"✓ Ich komme: "` + `?attend=1`, `f"bis {due} "`.
  - `test_multi_day_calendar_section_only_file`: zweitägige Veranstaltung → kein `calendar.google.com`, aber `calendar.ics` und „jeden Tag einzeln“; Karte nennt beide Tage.
  - `test_verify_mail_has_primary_confirm_button_and_no_my_registration`: `?verify=1` als Haupt-Knopf (`background:#ad1034` im selben `<a>`), kein `Meine Anmeldung öffnen`.
  - `test_reminder_has_cant_make_it_section`.
  - `test_english_registration_gets_english_blocks`: Sprache `en` → `Add to your calendar`, `Open my registration`; kein `Kalender`, kein `Meine Anmeldung`.
  - `test_name_and_title_escaped_in_html`: Titel `"<b>Kurs</b>"`, Name `"<script>"` → HTML enthält `&lt;b&gt;Kurs&lt;/b&gt;`, kein `<script>`; Text enthält beides roh (wie `test_special_characters_are_not_html_escaped`).
  - `test_render_error_still_sends_text`: `mock.patch("mailing.render.render_html", side_effect=RuntimeError)` → genau eine Mail, ohne Alternative.
- [ ] **Step 2:** Tests → FAIL.
- [ ] **Step 3:** `compose.py` und Umstellung in `notify.py`; neun `.txt` löschen; `.po` ergänzen, `docker compose exec backend python manage.py compilemessages -l de`.
- [ ] **Step 4:** `manage.py test` (alles) → PASS. Bestehende Tests nur anpassen, wo ein Satz bewusst neu ist (z. B. verify-Einleitung ohne Doppelpunkt); URL- und Status-Prüfungen bleiben streng.
- [ ] **Step 5: Commit** `feat: Teilnehmer-Mails zu Status und Erinnerung als HTML`.

### Task 4: Zusage-, Mitteilungs- und Nachfrage-Mails

**Files:**
- Modify: `backend/mailing/compose.py`, `backend/mailing/notify.py`, `django.po`
- Delete: `attendance_request.txt`, `attendance_nudge.txt`, `attendance_released.txt`, `message.txt`, `inquiry.txt`, `_details.txt`, `_calendar.txt`, `_footer.txt`, `_messages_hint.txt`
- Test: `backend/mailing/tests/test_compose.py`, bestehende `test_attendance_mails.py`, `test_messages.py`, `test_inquiry_mails.py`

**Interfaces:**
- Consumes: Task 3 (`participant_mail`, Hilfen, Abschnitt „Kommen Sie?“).
- Produces: `participant_mail` kennt alle 14 Teilnehmer-Vorlagen; der `.txt`-Weg in `notify.on_timeline` und `_tidy` entfallen (Task 5 entfernt die letzten Nutzer in `invitations.py`/`invite_codes.py`; bis dahin `_tidy` dorthin verschieben oder dort lokal behalten – keine toten Importe).

Inhalt:
- **attendance_request:** Einleitung bestehend; Karte; Abschnitt „Kommen Sie?“ nur mit Knöpfen (ohne Text, die Einleitung nennt die Frist); `calendar_section(attached=False)`; `my_registration_section`.
- **attendance_nudge:** Einleitung bestehend; Karte; Abschnitt „Kommen Sie?“ nur mit Knöpfen; `my_registration_section`.
- **attendance_released:** Einleitung bestehend; Karte; `my_registration_section(short=True)`.
- **message:** Karte; Abschnitt Überschrift **neu** „Message from the team“ („Mitteilung des Teams“), Text = `message_body` mit `team_text=True`; danach bestehender Satz „This message comes from the team of the event …“ als `Paragraph`; `my_registration_section`. Preheader = erste Zeile der Mitteilung (gekürzt auf 120 Zeichen).
- **inquiry:** Einleitung bestehend „The team of "%(title)s" has a question for you:“; Abschnitt Überschrift = `question_label`, Text = `question_hint` (`team_text=True`), Knöpfe = `answer_links` (alle Nebenknöpfe); danach `Paragraph` **neu** „One click opens your registration with this answer selected. It is only saved when you press "Submit".“ („Ein Klick öffnet Ihre Anmeldung mit dieser Antwort. Gespeichert wird erst mit „Absenden“.“); `my_registration_section`. Keine Karte.

- [ ] **Step 1: Tests schreiben:**
  - `test_attendance_request_buttons_and_calendar`: HTML-Knöpfe `?attend=1` (primary) und `?attend=0`; Text `"✕ Ich kann nicht: "`.
  - `test_message_team_text_escaped_and_linked`: Mitteilung `"Bitte <b>pünktlich</b>\nInfos: https://uni.de/a"` → HTML `&lt;b&gt;`, `<br>`, `<a href="https://uni.de/a"`; Text unverändert mit `<b>`.
  - `test_inquiry_buttons_per_option`: Auswahlfrage mit 2 Optionen + Sonstiges → drei Knöpfe mit `?q=<id>&a=0`, `&a=1`, `?q=<id>` (ohne `&a`); Hinweis `"<script>"` maskiert.
  - `test_all_participant_templates_compose`: Schleife über alle 14 Vorlagen mit Minimal-Kontext → `participant_mail` wirft nicht, `render_html` liefert nicht-leeres HTML.
- [ ] **Step 2:** Tests → FAIL.
- [ ] **Step 3:** umsetzen, `.txt` löschen, `.po` + `compilemessages`.
- [ ] **Step 4:** `manage.py test` → PASS; `ruff check .`.
- [ ] **Step 5: Commit** `feat: Zusage-, Mitteilungs- und Nachfrage-Mails als HTML`.

### Task 5: Einladungen und Einladungscode

**Files:**
- Modify: `backend/mailing/compose.py`, `invitations.py`, `invite_codes.py`, `notify.py` (`_tidy` entfernen, falls noch da), `django.po`
- Delete: `team_invitation.txt`, `organizer_invitation.txt`, `invite_code.txt`
- Test: `backend/mailing/tests/test_compose.py`, bestehende `manage/tests/test_team.py`, `test_members.py`, `test_codes.py`, `organizers/tests.py`

**Interfaces:**
- Produces: `team_invitation_mail(context) -> Mail`, `organizer_invitation_mail(context) -> Mail`, `invite_code_mail(context) -> Mail` (Kontexte wie heute in den Modulen gebaut; `invite_codes` ergänzt `"ends_at"`/`"same_day"` falls nötig, damit `format_dates` dieselben Spannen wie Teilnehmer-Mails liefert).

Inhalt:
- **team_invitation / organizer_invitation:** `Greeting("Hello,")`; Einleitung bestehend; keine Karte; Abschnitt Überschrift **neu** „Accept invitation“ („Einladung annehmen“), Text **neu** „Open the link and log in to accept the invitation.“ („Öffnen Sie den Link und melden Sie sich an, um die Einladung anzunehmen.“) + Leerzeichen + bestehender Satz „The invitation is valid until %(expires)s.“, Knopf **neu** „Accept invitation“ („Einladung annehmen“, primary) → `url`; `Footer` mit bestehendem „Questions? Simply reply to this mail to reach %(inviter)s.“ und Markenzeile.
- **invite_code:** `Greeting("Hello,")`; Einleitung bestehend „you are invited to the event "%(title)s".“; `Ticket(status=` **neu** „Invitation“ („Einladung“)`, tone="info", title, dates, location, code)`; Abschnitt Überschrift **neu** „Register now“ („Jetzt anmelden“), Text = bestehender Satz „The code is valid until %(expires)s.“ (nur wenn `expires`), Knopf **neu** „Register“ („Zur Anmeldung“, primary) → `url`; `Footer` mit bestehendem „Questions? Simply reply to this mail.“ und Markenzeile.

- [ ] **Step 1: Tests schreiben:**
  - `test_team_invitation_html_button`: HTML hat `href` = Einladungs-URL mit Haupt-Knopf-Stil; Text enthält URL.
  - `test_invite_code_card_shows_code`: Code erscheint im HTML der Karte und im Text als „Ihr Einladungscode: …“; mehrtägig → alle Tage.
  - `test_no_txt_templates_left`: `Path(mailing.__file__).parent.glob("templates/mailing/*.txt")` ist leer.
- [ ] **Step 2:** Tests → FAIL.
- [ ] **Step 3:** umsetzen, `.txt` löschen, `.po` + `compilemessages`.
- [ ] **Step 4:** `manage.py test` → PASS; `ruff check .`.
- [ ] **Step 5: Commit** `feat: Einladungs-Mails als HTML`.

### Task 6: Mails ansehen – Mailpit und Musterversand

**Files:**
- Create: `backend/mailing/management/commands/mail_samples.py` (+ `management/__init__.py`, `commands/__init__.py`, falls fehlend)
- Modify: `docker-compose.yml`, `README.md`, `CLAUDE.md`
- Test: `backend/mailing/tests/test_samples.py`

**Interfaces:**
- Consumes: `compose.*_mail`, `render_both`, `send.build_message`.
- Produces: `python manage.py mail_samples [--to ADDRESS] [--lang de|en]` – nur mit `DEBUG=True` (sonst `CommandError`), verschickt je Mailart eine Mustermail (17 Stück) mit festen Beispieldaten (Titel „Workshop: Prototyping mit KI“, Name „Alex Muster“, eintägig; zusätzlich eine mehrtägige Bestätigung = 18 Mails) über `build_message` direkt, **ohne** `SentMail` und ohne Datenbankobjekte. Vorgabe `--to sample@example.org`, `--lang de`. Betreff mit Präfix `[Muster] `.

Mailpit: Dienst `mailpit` (`axllent/mailpit:v1.21`), Ports `8025:8025` (Weboberfläche) und intern 1025 (SMTP). Backend in `docker-compose.yml`: `EMAIL_BACKEND` Vorgabe `django.core.mail.backends.smtp.EmailBackend`, `EMAIL_HOST: mailpit`, `EMAIL_PORT: 1025`; Kommentar anpassen. Nur Entwicklung, `docker-compose.prod.yml` bleibt unverändert. README (Ports-Zeile, Abschnitt „Mails ansehen“: Mailpit unter http://localhost:8025, `mail_samples`, `.eml` herunterladen und in Outlook/Apple Mail/Thunderbird öffnen) und CLAUDE.md (Ports, Befehl `mail_samples`) ergänzen.

- [ ] **Step 1: Tests schreiben:**
  - `test_mail_samples_sends_all_kinds` (`@override_settings(DEBUG=True)`, locmem): `call_command("mail_samples")` → 18 Mails, alle mit `text/html`-Alternative, alle Betreffe beginnen mit `[Muster] `, `SentMail.objects.count() == 0`.
  - `test_mail_samples_refuses_without_debug` → `CommandError`.
- [ ] **Step 2:** Tests → FAIL.
- [ ] **Step 3:** Befehl, Compose-Dienst, Doku umsetzen.
- [ ] **Step 4:** `manage.py test` → PASS; `docker compose up -d mailpit backend`, dann `docker compose exec backend python manage.py mail_samples` und `curl -s localhost:8025/api/v1/messages | python3 -c "import sys,json;print(json.load(sys.stdin)['total'])"` → `18`.
- [ ] **Step 5: Commit** `feat: Mailpit und Mustermails zum Ansehen der HTML-Mails`.

### Task 7: Nachlese

- [ ] **Step 1:** `docs/superpowers/plans/2026-12-02-ticketbar-plan-html-mails-nachlese.md` im Stil der Nachlese 2d (Was gebaut wurde / Abweichungen / Offen / Prüfungen) schreiben; offen ausdrücklich: Sichtprüfung in Outlook, Apple Mail, Thunderbird, Gmail hell/dunkel durch den Menschen.
- [ ] **Step 2:** Alle Prüfungen: Backend-Tests, ruff, Frontend `npm test`, `tsc -b` (unverändert, aber grün bestätigen).
- [ ] **Step 3: Commit** `docs: Nachlese HTML-Mails`.
