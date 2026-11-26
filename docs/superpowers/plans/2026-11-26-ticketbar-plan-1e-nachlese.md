# ticketBAR Plan 1e – Nachlese

Stand nach Abschluss von Plan 1e (Branch `feature/plan-1e-mitglieder`):
525 Backend-Tests und 308 Frontend-Tests grün, ruff, `makemigrations --check`,
`tsc -b`, Build, `check:bundle` (≈ 90 KB gzip), `check:dialogs` sauber. Im
Browser geprüft: Admin entfernt ein Mitglied und lädt es per Mail als Redaktion
ein (Mailtext, Link), Gastansicht des Links, Annahme als `demo` → Redaktion,
eingeschränkte Ansicht für Nicht-Admins („Meine Einrichtungen“, nur Reiter
„Mitglieder“, maskierte Adressen, keine Stufen-Auswahl).

## Entscheidungen während der Umsetzung

- **Redaktions-Einladungen erneuern nur Admins.** Wer keine Admin-Stufe (mehr)
  hat, darf nur Einladungen der Stufe „Mitglied“ erneut senden oder über eine
  neue Einladung derselben Adresse verlängern; sonst 403. Zurückziehen geht
  weiter. (Sonst hätte eine herabgestufte Admin-Person Redaktions-Einladungen
  beliebig verlängern können.)
- **Fremde offene Einladung:** Lädt ein Mitglied eine Adresse ein, die jemand
  anderes offen eingeladen hat → 409 `already_invited`, die Einladung bleibt
  unverändert.
- **Mails von Einladungen** werden bei jedem Löschweg mit gelöscht
  (Zurückziehen, Entfernen der einladenden Person, Löschen der Einrichtung,
  Aufräumen nach 30 Tagen); der `tick`-Lauf entfernt zusätzlich verwaiste
  Einladungsmails.
- **Systemadmins** gelten auf der Mitgliederseite immer als Admin, auch mit
  eigener niedrigerer Mitgliedschaft.
- **Letzte Admin-Person:** gezählt werden nur aktive Konten.
- **Einstieg:** Admins von genau einer Einrichtung, die zusätzlich Mitglied
  einer anderen sind, landen auf der Auswahl `/einrichtung` statt direkt bei
  den Orten. `/einrichtung/<slug>/admins` leitet auf `…/mitglieder` um.
- **Annahme:** Verschwindet eine Einladung zwischen Aufruf und Annahme, gibt es
  404 statt Serverfehler.
- Gemeinsamer Helfer `mailing.send.delete_mails` für Löschfristen und
  Einladungen.

## Offen

- **Deaktivierte Co-Admins:** Ist A die einzige aktive Admin-Person und B eine
  deaktivierte, lässt sich B nicht entfernen oder herabstufen (409
  `last_admin`), weil die Zählung die geänderte Mitgliedschaft nicht
  ausnimmt. Umgehung: Systemadmin oder vorher weitere Admin-Person. Ein-Zeilen-Fix.
- **Anmeldung in der Entwicklung:** Nach dem Login kehrt man nicht zur
  Einladungsseite zurück (SPA 5181 und Backend 8009 sind verschiedene Hosts,
  `OIDC_REDIRECT_ALLOWED_HOSTS` nicht gesetzt). Bestand vor Plan 1e, nur Entwicklung.
- Erneutes Einladen mit anderer Stufe behält still die alte Stufe.
- `already_member` verrät Mitgliedern, ob eine Adresse zu einem Mitglied gehört
  (sie sehen die Liste ohnehin).
- Fehlercode bei fehlendem `user_id`/`email` ist `invalid` mit
  `non_field_errors` (wie beim Team), nicht `user_id_or_email`.
- Keine Komponententests für Mitglieder- und Einladungsseite; Rechte sind im
  Backend getestet.
- Fehleransicht der Einladungsseite nutzt den Team-Einleitungssatz.
- Deutsche Texte außerhalb dieses Plans sagen teils noch „Veranstalter“ statt
  „Einrichtung“.
- Ungenutzte Übersetzungen „Admins“, „Person“.
