# ticketBAR Plan 1b – Nachlese

Stand nach Abschluss von Plan 1b (Branch `feature/plan-1b-organisatoren`):
392 Backend-Tests und 145 Frontend-Tests grün, ruff, `tsc -b`, Dialog-Check
und Build sauber; Oberfläche im Browser durchgeklickt (Anmelden, Liste,
Editor, Teilnehmende, Annehmen, Kontingente, Fragen, Team, Einstellungen,
Einrichtung).

## Entscheidungen während der Umsetzung

- **Veranstalter-Admins dürfen weitere Admins ernennen** (Spec §5 sah das nur für
  Systemadmins vor) – praktischer für HOI.
- **Gesperrte Veranstaltungen** sind für Nicht-Admins schreibgeschützt (403
  `event_locked`), **abgesagte** für alle außer Löschen, Kopieren und Notizen;
  beendete bleiben bearbeitbar.
- **Kopieren** verlangt Anlegerecht beim Veranstalter.
- **Fragetyp** ist nach den ersten Antworten nicht mehr änderbar (409 `question_in_use`).
- **Persönliche Einladungscodes** werden bei Absage und Verfall zurückgegeben,
  Sammelcodes nicht.
- **Datenschutz der Personensuche:** Nicht-Systemadmins sehen Mailadressen nur
  maskiert (`a***@uni.de`), außer bei exakter Eingabe der Adresse; Teammitglieder
  sehen die Adressen anderer Mitglieder maskiert. Veranstalter- und Systemadmins
  sehen volle Adressen.
- **Entfernte Teammitglieder** verlieren ihre offenen Einladungen.
- **Löschen** einer Veranstaltung mit Anmeldungen verlangt den Titel (de, sonst en,
  sonst Slug).
- **Export:** CSV mit BOM und `;`; Zellen mit `= + - @ \t \r |` am Anfang werden neutralisiert.
- **Rich-Text-Editor** wird statisch geladen (Lazy-Loading führte zum Absturz);
  das Haupt-Bundle ist dadurch ~895 kB.

## Offen

- `@basicbar/ui` 0.7.0: Der Rich-Text-Editor nutzt für Link/Alt-Text noch
  `window.prompt/alert`; In-App-Dialoge gibt es ab ui 0.11 (Bump mit API-Änderungen).
- Bundle aufteilen (Routen-`lazy` von react-router, nicht `React.lazy` um den Editor).
- Kein Hinweis auf ungespeicherte Änderungen beim Reiterwechsel im Editor.
- Kontingent-PATCH schickt das ganze Formular; Löschdialog spricht von
  „Personen (inkl. Begleitungen)“, zählt aber Plätze.
- Angebotene Aktionen für unbestätigte Wartende und nach Beginn werden vom Backend
  mit 409 abgelehnt statt im UI ausgeblendet.
- E-Mail-Parser für persönliche Codes strenger machen (`<…>`, `..`, TLD ≥ 2).
- `pgettext`-Kontext für die Wörter „time“/„place“ in der Änderungsmail.
- Kleinkram: CSRF-Test für PATCH/DELETE, `CONFLICT_CODES` nach `services`
  verschieben, `actor` in Lebenszyklus-Services protokollieren, `release_to`
  wird beim Löschen des Zielkontingents still geleert, Sammelcode ignoriert `emails`
  still, Team-Seite lädt nach Entfernen doppelt, `ResultList` mit `aria-live`-Zusammenfassung.
- [x] Aus 1a weiterhin offen für 1c: Meldung `already_registered` (Datenschutz-Entscheidung:
  bleibt 409), Code-Prüfung `code_unknown` für fremde Veranstaltungen, Wartelistenplatz über
  Kontingente, Drosselung vs. Campus-NAT (Standard 60/Stunde).
