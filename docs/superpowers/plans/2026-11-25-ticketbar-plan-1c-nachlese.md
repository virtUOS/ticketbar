# ticketBAR Plan 1c – Nachlese

Stand nach Abschluss von Plan 1c (Branch `feature/plan-1c-oeffentlich`):
420 Backend-Tests und 240 Frontend-Tests grün, ruff, `tsc -b`, Build,
`check:bundle` (≈ 90 KB gzip von 120 KiB), `check:dialogs` und
`scripts/check-caddy-headers.sh` sauber. Öffentliche Seiten im Browser
durchgeklickt: Anmelden, Fehlermeldungen, Mail-Link mit `?verify=1` (nur GET,
erst der Klick bestätigt), doppelte Anmeldung, Embed-Liste, Datenschutz,
Einbettungscode im Editor.

## Entscheidungen während der Umsetzung

- **`not_yet` statt `closed`**, wenn das Anmeldefenster der Veranstaltung erst
  später öffnet; dazu `opens_at` in Liste und Detail.
- **Einladungscodes öffnen das Formular** unabhängig vom öffentlichen Status,
  solange die Veranstaltung selbst Anmeldungen annimmt (`registration_open` in
  der Code-Prüfung) – für Veranstaltungen nur mit Code-Kontingenten.
- **„Meine Anmeldung“** bekommt die Antworten mit Fragetext vom Backend (auch
  nach Ende/Absage der Veranstaltung); der Online-Link wird nur bei bestätigter
  Teilnahme mit bestätigter Mail ausgeliefert.
- **Löschfristen** löschen auch Mails zu persönlichen Codes und
  Team-Einladungen; ein Fehler bei einer Veranstaltung hält die anderen nicht auf.
- **Öffentliches Bundle** nutzt ein eigenes kleines `t()` statt i18next
  (Budget) und einen eigenen Bestätigungsdialog (Import-Grenze).
- **Logs:** uvicorn läuft in Produktion ohne Access-Log (IP und Token-Pfade);
  `/r/*` hat `X-Robots-Tag: noindex` und `Cache-Control: no-store`.
- **`ACME_EMAIL`** ist in `docker-compose.prod.yml` Pflicht – bestehende
  Installationen müssen die Variable beim Update setzen.

## Offen

- `event_state` wiederholt die Regeln von `Event.is_open_for_registration`;
  Veranstalterliste macht ~2 Abfragen je Veranstaltung (max. 50).
- Formular: Links der Fehlerübersicht fokussieren das Feld nicht (im Embed kein
  Scrollen der Elternseite); nicht zuordenbare Serverfehler nur als allgemeine
  Meldung; Fehler zu Begleitungsnamen landen am Zahlenfeld.
- Keine Komponententests (vitest läuft ohne DOM) für Formular, Veranstaltungs-,
  Embed- und Anmeldeseite; Anmeldung mit Code bei öffentlich geschlossener
  Veranstaltung nur logisch, nicht durchgeklickt geprüft.
- Einleitungssatz erscheint auch, wenn kein Formular angeboten wird.
- Embed: kein Zurück-Link in der Fehleransicht, Hinweisseite ohne Titel.
- `/media` und `/static` ohne Framing-Header von Caddy; IPv6-Maske im
  Fehlerlog maskiert auch Uhrzeiten; Tracebacks im Löschlauf könnten Werte enthalten.
- Tests: keine pk-Kollision bei `_delete_mails`, kein Test für vorhandene
  Statistik ohne Löschdatum, deutsche Seitentitel der Rechtsseiten nicht im
  Übersetzungstest, kein Render-Test für Platzhalter.
- Wird eine bereits bereinigte Veranstaltung später erneut geöffnet, werden neue
  Anmeldungen nicht mehr automatisch gelöscht (Löschlauf nur einmal je
  Veranstaltung).
- Rechtsseiten sind Entwürfe mit Platzhaltern – vor Go-live durch Datenschutz
  und Barrierefreiheit prüfen lassen.
- Aus 1a weiterhin offen: `catch_up`-Randfall, Vorab-Sperre in
  `expire_unverified`, `ruff format`.
