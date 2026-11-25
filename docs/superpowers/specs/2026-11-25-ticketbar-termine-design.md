# ticketBAR – Termine: Raster, Dauer, mehrere Tage, Ort als Textfeld

Stand: 2026-11-25, Entwurf zur Freigabe.

## Warum

Das Anlegen von Veranstaltungen soll schneller und weniger fehleranfällig werden.
Krumme Minuten, Startzeiten mitten in der Nacht und Endzeiten, die man aus einer
Dauer selbst ausrechnen muss, sind heute möglich. Außerdem gibt es Veranstaltungen
über mehrere Tage (z. B. zweitägige Workshops), die heute nicht abbildbar sind. Der
Ort braucht oft mehr als eine Zeile (Gebäude, Raum, Hinweise).

## Ziele

- Startzeiten nur im **15-Minuten-Raster** und nur zwischen **06:00 und 22:00 Uhr**
  (beide Grenzen einschließlich; für die Installation einstellbar).
- **Dauer statt Ende**, ebenfalls in 15-Minuten-Schritten.
- **Mehrere Tage** je Veranstaltung, jeder Tag mit eigener Startzeit und Dauer.
  **Eine Anmeldung gilt für alle Tage** (ein Platz für die ganze Reihe).
- „Tag hinzufügen“ ist auf den **Folgetag** des letzten Tages voreingestellt, mit
  dessen Startzeit und Dauer.
- **Ort als mehrzeiliges Textfeld**.

## Nicht-Ziele

- Keine Anmeldung oder Kapazität je Tag, keine Anwesenheit je Tag.
- Keine Wiederholungsregeln („jeden Dienstag“).
- Anmeldezeitraum, Kontingent-Öffnung und Codes behalten ihre Datum-Uhrzeit-Felder
  (kein Raster dort).

## Anti-Ziele

- Bestehende eintägige Veranstaltungen dürfen sich durch die Umstellung nicht
  verändern (Zeiten, Kalender, Mails).

## Ansatz (gewählt: A)

- **A – eigene Tabelle „Tage“ (gewählt).** `EventDay` je Veranstaltung; Beginn und
  Ende der Veranstaltung werden daraus abgeleitet und gespeichert. Alles, was heute
  an Beginn/Ende hängt, funktioniert unverändert.
- B – Tage als JSON-Feld der Veranstaltung: weniger Umbau, aber keine
  Datenbankprüfung, umständliche Abfragen.
- C – Wiederholungsregel: passt nicht, weil jeder Tag eine eigene Startzeit hat.

## Entwurf

**Daten**
- `EventDay(event FK CASCADE, date, start_time, duration_minutes)`, sortiert nach
  Datum, eindeutig je `(event, date)`.
- `Event.starts_at` = Beginn des ersten Tages, `Event.ends_at` = Ende des letzten
  Tages (Zeitzone Europe/Berlin). Beides wird nur über einen Service
  `set_days(event, days)` geschrieben (in einer Transaktion), nicht mehr direkt.
- `Event.location_text` wird `TextField` (max. 2000 Zeichen), Zeilenumbrüche erlaubt.

**Regeln (Backend prüft, Frontend bietet nur Gültiges an)**
- Startzeit: Minuten ∈ {00, 15, 30, 45}; Stunde zwischen `TICKETBAR_START_HOUR_MIN`
  (Standard 6) und `TICKETBAR_START_HOUR_MAX` (Standard 22), 22:00 erlaubt, 22:15 nicht.
- Dauer: 15 Minuten bis 12 Stunden, Vielfaches von 15.
- 1 bis 14 Tage, verschiedene Daten.
- Die Grenzen gelten beim Speichern; bestehende Daten außerhalb des Rasters bleiben
  lesbar und werden erst beim nächsten Bearbeiten angepasst.

**Umstellung bestehender Veranstaltungen (Migration)**
- Jede Veranstaltung bekommt genau einen Tag: Datum und Uhrzeit aus `starts_at`,
  Dauer = exakte Minuten bis `ends_at`. So bleiben Beginn und Ende auf die Minute
  gleich (Anti-Ziel). Veranstaltungen, die über Mitternacht hinaus oder länger als
  12 Stunden laufen, behalten ihre Dauer.

**Verwaltung**
- „Neue Veranstaltung“: Datum, Startzeit (Auswahl 06:00, 06:15 … 22:00), Dauer
  (Auswahl 0:15 … 12:00). Kein „Tag hinzufügen“ in diesem Schritt.
- Editor, Reiter Übersicht, Abschnitt „Termine“:
  ```
  Termine
   Di 02.12.2026   Start [09:00 ▾]   Dauer [3:30 ▾]   (bis 12:30)   ✕
   Mi 03.12.2026   Start [09:00 ▾]   Dauer [3:30 ▾]   (bis 12:30)   ✕
   [+ Tag hinzufügen]
  ```
  Der letzte verbleibende Tag lässt sich nicht entfernen.
- Die Grenzen der Startzeit kommen vom Backend (bestehender Konfigurations-/whoami-
  Endpunkt), damit Frontend und Backend nicht auseinanderlaufen.
- Ort: mehrzeiliges Textfeld.

**Öffentliche Seiten, Mails, Kalender**
- Öffentliche API (Detail, Liste, „Meine Anmeldung“) liefert zusätzlich
  `days: [{starts_at, ends_at}]`.
- Anzeige über die eine Hilfsfunktion in `src/public/lib/format.ts`: ein Tag wie
  heute, mehrere Tage als Liste („Di 02.12.2026, 09:00–12:30“ je Zeile); in Listen
  kurz „02.–03.12.2026“.
- Ort mit erhaltenen Zeilenumbrüchen (öffentliche Seiten, Mails).
- Kalenderdatei: ein Termin je Tag (UID `<event-uid>-<n>`), gemeinsame SEQUENCE;
  eine Änderung der Tage gilt als Zeit-/Ortsänderung (Änderungsmail mit neuer
  Kalenderdatei, wie heute). Absage storniert alle Tage.
- Nachrücken „bis X Stunden vor Beginn“ und Löschfrist „ab Ende“ beziehen sich
  weiter auf `starts_at`/`ends_at` der ganzen Veranstaltung.

## Dem Umsetzenden überlassen

- Genaue Komponentenaufteilung im Editor, Formatierung der Dauer-Auswahl.
- Wie die Konfiguration ans Frontend kommt (vorhandener Endpunkt bevorzugt).
- Ob `ICS_FIELDS` um die Tage erweitert oder die Änderungserkennung im Service
  gemacht wird.

## Zeitpunkt

Als eigener Plan direkt nach Plan 1c (Plan 1c ändert in Aufgabe 8 ebenfalls den
Editor).
