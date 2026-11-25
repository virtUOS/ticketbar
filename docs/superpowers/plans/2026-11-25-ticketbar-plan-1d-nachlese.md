# ticketBAR Plan 1d – Nachlese

Stand nach Abschluss von Plan 1d (Branch `feature/plan-1d-termine`):
464 Backend-Tests und 276 Frontend-Tests grün, ruff, `makemigrations --check`,
`tsc -b`, Build, `check:bundle` (≈ 90 KB gzip), `check:dialogs` sauber. Im
Browser geprüft: Termine im Editor, „Tag hinzufügen“ (Folgetag), Speichern,
öffentliche Seite mit drei Tageszeilen, Embed-Liste „16.–18.12.2026 (3 Tage)“.

## Entscheidungen während der Umsetzung

- **Kalender-UIDs:** Der erste Tag behält die bisherige UID (`<uuid>@host`),
  weitere Tage bekommen `<uuid>-n@host`. So entsteht beim Hinzufügen eines
  Tages kein doppelter Eintrag. Ein Höchststand (`Event.ics_day_count`) sorgt
  dafür, dass entfernte Tage in den Kalendern storniert werden – auch bei
  kopierten Veranstaltungen.
- **Bestand:** Unveränderte Tage werden beim Speichern nicht neu geprüft; eine
  Veranstaltung mit krummer Zeit (z. B. 14:07) bleibt speicherbar, bis jemand
  ihre Tage ändert. Für eintägige Veranstaltungen kommen die Kalenderzeiten
  weiter exakt aus Beginn/Ende.
- **Dauer** ist echte Zeitspanne (über Zeitumstellungen korrekt), im Backend und
  in der Anzeige „bis …“ im Editor.
- **Datum** nur zwischen 2000 und 2100 (`date_range`).
- **Ergänzende Ortsangabe** erscheint jetzt unter dem gewählten Ort (vorher
  wurde sie bei gewähltem Ort nicht angezeigt). Bestehende Mails/Kalender zeigen
  dadurch ggf. eine zweite Ortszeile, ohne neue Kalenderversion.
- **Demo-Daten:** zweitägige Veranstaltung „Design Sprint“.
- Admin-Texte durchgehend in der Sie-Form.

## Offen

- Überschneidung von Tagen derselben Veranstaltung wird nicht geprüft (z. B.
  22:00 + 12 h und Folgetag 06:00).
- Kopf und Liste in der Verwaltung zeigen bei mehreren Tagen nur Beginn–Ende.
- „(n Tage)“ steht in `src/public/lib/format.ts` statt in den Übersetzungen.
- Client-Prüfung der Tage meldet bei mehreren Tagen dieselben Codes wie das
  Backend, aber in anderer Reihenfolge; leere Daten erzeugen zusätzlich
  „doppeltes Datum“.
- Kleinkram: `create_event` erhöht und setzt `ics_sequence` zurück; Seed ruft
  `set_days` ohne Sperre; Sperr-Anforderung von `set_days` nur im Docstring;
  Aufrundungsregel doppelt (Fabrik/Migration); schwacher Anzeige-Test zur
  Zeitumstellung; Seed gibt denselben Pfad zweimal aus.
