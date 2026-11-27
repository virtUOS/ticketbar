# ticketBAR Plan 2a – Nachlese

Stand nach Abschluss von Plan 2a (Branch `feature/stufe2-mitteilungen`):
567 Backend-Tests und 319 Frontend-Tests grün, ruff, `makemigrations --check`,
`tsc -b`, `check:dialogs`, `check:bundle` (≈ 90 KB gzip) sauber. Nicht im
Browser geprüft.

## Entscheidungen während der Umsetzung

- **Kein Importzyklus:** `registrations/messages.py` importiert
  `registrations.services` nicht auf Modulebene (`RegistrationError` erst in
  `send_message`), die Sperre läuft direkt über `select_for_update()`.
- **Detailseite** einer Mitteilung ist eine eigene Route
  `…/mitteilungen/<id>`. Der Verlaufseintrag im Teilnehmerdetail verlinkt
  dorthin, sofern die Mitteilung noch existiert.
- **Betreff ohne Zeilenumbruch:** Ein Zeilenumbruch in `subject_de`/`subject_en`
  wird mit `invalid` abgelehnt, sonst bräche der Mail-Header.
- **Betrefflänge:** „<Titel>: <Betreff>“ wird auf 300 Zeichen gekürzt (mit „…“),
  passend zu `SentMail.subject`.
- **„An bis zu n Personen“:** Bei „Mitteilung an Ausgewählte“ nennt die Rückfrage
  eine Obergrenze. Der Server überspringt Abgesagte, Abgelehnte und Unbestätigte
  und meldet ihre Zahl danach.
- **Versandstand:** Liste und Detail führen `open_count` (noch nicht verschickt,
  Anmeldung aktiv). „wird verschickt (x von y)“ erscheint nur, solange etwas offen
  ist. Im Detail steht je Empfänger „Verschickt“, „Ausstehend“ oder „Nicht
  verschickt (Anmeldung nicht mehr aktiv)“.
- **Kein Stau im Hintergrundlauf:** `send_messages` nimmt nur Einträge aktiver
  Anmeldungen. Viele Absagen nach dem Senden blockieren keine späteren
  Mitteilungen.
- `BULK_MAX` liegt jetzt in `manage/constants.py`.

## Offen

- Die Liste aktualisiert den Versandstand nicht von selbst, erst nach Neuladen.
- Keine Komponententests für Formular, Teilnehmerliste und Verlaufs-Link,
  nur Tests der Hilfsfunktionen (kein DOM-Testwerkzeug im Projekt).
- `REQUIRED_TRANSLATIONS` in `manage/serializers/events.py` gilt modulweit und
  enthält jetzt auch `subject_de`/`body_de`.
- Eine abgesagte Anmeldung sieht eine Mitteilung, deren Mail sie wegen der
  Absage nicht mehr bekam, weiterhin auf „Meine Anmeldung“.
- Kleinigkeiten: verschachtelter Ausdruck im Verlauf (`ParticipantDetail.tsx`),
  Import-Reihenfolge an zwei Stellen, allgemeine i18n-Schlüssel wie „Text“,
  „Subject“.
