# ticketBAR Teilplan 1 Hinweisseiten – Nachlese

Stand: 2026-12-04. Branch `feature/programm`, nicht gemergt, nicht gepusht.

## Was gebaut wurde

- Neue App `program` mit dem Modell `Page`. Die Slugs `program`, `register` und
  `contributions` sind reserviert. Der Text wird beim Speichern bereinigt.
- Verwaltungs-API `/api/manage/events/<pk>/pages/` mit Anlegen, Ändern, Löschen und
  Sortieren. Beim Kopieren einer Veranstaltung werden die Seiten unveröffentlicht
  mitkopiert.
- Öffentliche API für Seiten, an zwei Stellen:
  - öffentliche Seiten an der Veranstaltung;
  - Seiten „nur für Angemeldete“ über den Token-Link.
  Unzulässige Anfragen ergeben immer 404.
- Die Bestätigungsmail nennt die Seiten für Angemeldete, sofern es welche gibt.
- Reiter „Seiten“ im Editor, mit Übersetzungsvorschlag und Sortieren per Knopf.
- Öffentlich: Reiterleiste auf der Veranstaltungsseite, Abschnitt unter „Meine
  Anmeldung“ und Einbettung mit `&page=` samt eigenem Einbettungscode.
- Anleitung: neues Kapitel `website/anleitung/seiten.md`.

## Entscheidungen während der Umsetzung

1. Der Kopiertest liegt in `manage/tests/test_pages.py`.
2. Seiten „nur für Angemeldete“ setzen eine bestätigte Anmeldung voraus. Verlangt
   die Veranstaltung eine Bestätigung der Mailadresse, muss auch diese vorliegen.
   Das ist strenger als „bestätigt“ allein.
3. Diese Seiten sind auch über den Token-Link nur zu sehen, wenn die Veranstaltung
   öffentlich und nicht vom Admin gesperrt ist. Gesperrte, zurückgezogene und
   beendete Veranstaltungen verbergen also auch die Hotellinks.
4. Der Hinweis steht nur in der Bestätigungsmail, nicht in der Erinnerung. Die
   Erinnerungsmail hat keinen Abschnitt „Meine Anmeldung“, an den er sich anhängen
   ließe. Ein Planfehler.
5. Nach dem Speichern schließt der Dialog und lädt die Liste neu, wie bei den
   Fragen.
6. Die Anleitung wird mit `mkdocs build --strict -f website/mkdocs.yml` aus dem
   Repo-Wurzelverzeichnis gebaut. Der Befehl im Plan war falsch.
7. Ein JSON-Body, der kein Objekt ist, ergibt bereits in der Basisklasse 400
   `invalid_json`. Ein Test hält das fest.
8. Ein Slug-Konflikt liefert jetzt `fields: {"slug": ["page_slug_taken"]}` wie alle
   anderen Fehler. Die Sonderbehandlung im Client ist entfernt.

## Offen / bewusst gelassen

- In der Einbettung führt der Link „Seite nicht gefunden“ zurück, verliert dabei aber
  `organizer`. Außerdem fehlt dort „Zurück zu allen Veranstaltungen“.
- Wer schon bestätigt war, bevor eine Seite für Angemeldete veröffentlicht wurde,
  erhält keine Mail. Die Seite steht dann nur unter „Meine Anmeldung“.
- Der Mailsatz nennt fest „zum Beispiel zu Hotels“, auch wenn es um etwas anderes
  geht.
- Kleinere Punkte ohne Auswirkung:
  - doppelte Abfrage in `RegistrationPageView`;
  - Labels von `Visibility` ohne `gettext_lazy`;
  - PATCH schickt die ganze Seite.

## Prüfungen

- Backend: 841 Tests, ruff, `makemigrations --check`.
- Frontend: vitest 417 Tests, `tsc -b`, `check:dialogs`.
- Bundle: 94078 B gzip bei 122880 B Budget.
- `check-caddy-headers.sh` und `mkdocs --strict`.
- Prüfablauf: Jede Aufgabe wurde einzeln geprüft. Drei Aufgaben brauchten eine
  Korrekturrunde: Slug-Format, Sichtbarkeit über den Token-Link und Hinweis in der
  Erinnerung. Die Gesamtprüfung fand die fehlende Sperre für `contributions`; sie
  ist behoben.
- Sichtprüfung: Der Umsetzer hat die öffentlichen Seiten im Browser angesehen. Der
  Verwaltungsreiter wurde nicht im Browser geprüft, weil dafür eine Anmeldung über
  Keycloak nötig ist. Auch die Bestätigungsmail wurde nicht in Mailpit angesehen.
