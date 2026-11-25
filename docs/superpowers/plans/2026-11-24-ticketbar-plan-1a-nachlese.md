# ticketBAR Plan 1a – Nachlese

Stand nach Abschluss von Plan 1a (Branch `feature/plan-1a-kern`): 191 Tests grün,
ruff sauber, keine fehlenden Migrationen. Hier steht, was die Reviews bewusst
offen gelassen haben, und welche Entscheidungen von Plan oder Spec abweichen.

## Entscheidungen während der Umsetzung

- **Kontingentwahl (weicht vom Plantext ab):** `choose_quota(..., size)` nimmt ohne
  Code das offene öffentliche Kontingent, das zuerst schließt **und Platz hat**; passt
  keines, das erste mit Nachrückerliste; sonst das erste (→ `full_closed`). Grund: Ein
  volles, geschlossenes Frühbucher-Kontingent darf Anmeldungen nicht abweisen,
  solange „Allgemein“ frei ist.
- **Nachrücken:** je Kontingent zuerst eigene Wartende, dann (nur bei öffentlichen
  Kontingenten) Wartende anderer öffentlicher Kontingente; keine Überholung;
  Anmeldezeitfenster blockieren das Nachrücken nicht.
- **Freigabe von Kontingenten** ist einmalig (`released_at` wird auch bei 0 freien
  Plätzen gesetzt).
- **Team sagt ab** → Teilnehmende bekommen die Absage-Mail (neutral formuliert).
- **Team nimmt an** geht nur bei bestätigter Mailadresse (`RegistrationError("unverified")`),
  sonst verfiele die Anmeldung später ohne Nachricht.
- **Nachholen von Mails:** `tick` hat den Schritt `catch_up` für Verlaufseinträge der
  letzten 3 Tage ohne versendete Mail.
- `SentMail` hängt an der Anmeldung (CASCADE) – Löschfristen (1c) löschen die Mails mit.

## Offen für Plan 1b (Organisatoren-Backend) – erledigt in Plan 1b

- [x] `GroupGrant.group` beim Speichern normalisieren (führende/abschließende `/`),
  [x] `Organizer` nach Namen sortieren, [x] Typprüfung in `groups_of`.
- [x] Editor-Validierung: `ends_at >= starts_at`; [x] DB-CheckConstraint `auto_limit <= seats`;
  [x] `ics_sequence` per `F()` erhöhen; [x] bei Zeit-/Ortsänderung aktualisierte ICS verschicken.
- [x] `events.codes`: begrenzte Wiederholung in `_create_one`, [x] Eingabeprüfung für `generate()`.
- [x] Einladungscodes werden bei Absage zurückgegeben (persönliche Codes, `code_returned` im Verlauf).
- [x] `cancel_event` mit Statusprüfung (nicht für beendete/abgesagte Veranstaltungen).
- [x] Fehlercode `unverified` hat eine Meldung in der Verwaltungs-API.
- [x] Manuelles Nachrücken nach `promote_until_hours_before` (`promote_manually`).

## Offen für Plan 1c (öffentliche Seiten, Embed, Löschfristen)

- [x] **Entscheidung nötig:** `409 already_registered` verrät, ob eine Adresse angemeldet
  ist. Alternative: immer 201 und der bestehenden Person eine Mail „Sie sind bereits
  angemeldet“ mit ihrem Link schicken.
- [x] Code-Prüfung: abgelaufene/verbrauchte Codes fremder oder nicht öffentlicher
  Veranstaltungen sollen `code_unknown` melden (Reihenfolge in `register` und `CodeView`).
- [x] Wartelistenplatz zählt nur Wartende desselben Kontingents (kann zu optimistisch sein).
- [x] Unbestätigte Anmeldungen: `waitlist_position` null und kein ICS.
- [x] Schreib-Drosselung 20/Stunde je IP vs. Campus-NAT (eduroam) – vor Go-live ~60/Stunde prüfen.
- [x] Fehlerform 429/ungültiges JSON (`{"detail"}`) vs. `{"code"}` im Frontend abfangen.
- [x] Honeypot-Scheinantwort meldet immer `confirmed`.
- [x] Später Bestätigungsklick vor dem Verfallslauf wird noch akzeptiert.
- `expire_unverified`: Vorauswahl sperrt auch Veranstaltungen ohne fällige Einträge.
- `catch_up` kann in seltenen Fällen eine überholte Statusmail nachsenden (verlorener
  Hook + späterer Statuswechsel); dauerhafte Renderfehler erzeugen Lograuschen.
- `ruff format` ist nicht durchgezogen (CI prüft nur `ruff check`).
