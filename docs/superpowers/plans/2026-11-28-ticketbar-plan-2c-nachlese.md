# ticketBAR Plan 2c – Nachlese

Stand: 2026-11-29. Branch `feature/erinnerungen-zusage`, nicht gemergt.

## Was gebaut wurde

- **Erinnerungen:** je Veranstaltung bis zu drei Tage vor Beginn (Vorgabe 7 und 1).
  - Erinnert werden nur Bestätigte mit bestätigter Mail.
  - Jede Erinnerung kommt höchstens einmal.
  - Wer erst nach dem Zeitpunkt bestätigt wurde, bekommt diese Erinnerung nicht.
  - Ist eine Zusage offen, entfällt die Erinnerung.
  - Die Mail nennt den tatsächlichen Abstand zum Beginn.
- **Teilnahme zusagen** (optional je Veranstaltung):
  - Anfrage n Tage vorher, Nachfass-Mail 24 h vor der Frist, danach Freigabe mit Nachrücken.
  - „Ich komme“ per POST auf „Meine Anmeldung“.
  - Das Team kann eine Zusage eintragen.
  - Liste, Filter und Export zeigen die Zusage.
- **Kalenderknöpfe:**
  - Google, Outlook und Kalenderdatei auf „Meine Anmeldung“, mehrtägige Veranstaltungen je Tag.
  - In Bestätigungs-, Erinnerungs- und Anfrage-Mail als Links.
  - Die Kalenderdatei hängt weiter nur an Bestätigung, Änderung und Absage.
- **Mails:** neue Vorlagen und Betreffzeilen.
  - Erinnerung: „Erinnerung: …“
  - Anfrage: „Kommen Sie noch? …“
  - Nachfassen: „Bitte Teilnahme zusagen: …“
  - Freigabe: „Platz freigegeben: …“
  - Fristen stehen mit Uhrzeit drin.

## Abweichungen vom Plan und Entscheidungen während der Umsetzung

- **Keine Freigabe ohne Nachfass-Mail.** Der Plan ließ Freigaben auch bei pausierten Veranstaltungen zu, die Nachfass-Mail aber nur bei veröffentlichten. Jetzt gilt:
  - Wer für eine Nachfass-Mail infrage kam und keine bekommen hat (Pause, Hintergrundlauf ausgefallen), verliert den Platz nicht. Die Frist rückt um 24 h.
  - Reicht das nicht mehr vor den Beginn, entfällt die Pflicht.
  - Ausnahme wie im Design: Wer kurz vor der Frist nachrückt und eine 24-h-Frist hat, wird ohne Nachfass-Mail freigegeben.
- **Ausschalten der Zusage und Verschieben des Beginns ohne neue Frist** löschen auch den Anfragezeitpunkt. Sonst würden die Erinnerungen verstummen.
- **Die Team-Zusage braucht keine laufende Frist.** Das Team kann früh eintragen, der Knopf erscheint bei jeder bestätigten Anmeldung mit bestätigter Mail vor Beginn.
- **Die Kalender-Links enthalten den Link zu „Meine Anmeldung“**, wie die Kalenderdatei schon heute. Der Online-Link erscheint nur bei Bestätigten mit bestätigter Mail.
- **„Zugesagt“** in Filter und Export gilt nur für bestätigte Anmeldungen.

## Offen / bewusst nicht gemacht

- Das Verschieben einer Frist schreibt keinen Verlaufseintrag. Die folgende Nachfass-Mail nennt die neue Frist.
- Wird die Mailbestätigung erst nachträglich eingeschaltet, kann eine unbestätigte Adresse keine Nachfass-Mail bekommen. Der Platz bleibt dann, die Pflicht entfällt vor Beginn.
- Leistung: Erinnerungen prüfen je Anmeldung einzeln. Für das HOI reicht das, für größere Veranstaltungen lohnt eine Sammelabfrage.
- `_set_status(event=…)` ist nicht erzwungen. Fehlt es, wird keine Frist gesetzt; niemand verliert dadurch einen Platz.
- Kein webcal-Abo (später mit Kundenkonto, Stufe 3).
- Nicht im Browser durchgeklickt: Einstellungen, Teilnehmerliste, „Meine Anmeldung“.

## Prüfungen

Backend 693 Tests, ruff, vitest 366 Tests, `tsc -b`, `check:dialogs` und `check:bundle` (88 KiB von 120 KiB gzip) sind grün. Jede Aufgabe wurde einzeln geprüft, dazu gab es eine Gesamtprüfung über den Branch.
