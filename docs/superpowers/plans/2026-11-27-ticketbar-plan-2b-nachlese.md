# ticketBAR Plan 2b – Nachlese

Stand nach Abschluss von Plan 2b (Branch `feature/fragenvorlagen`):
550 Backend-Tests und 318 Frontend-Tests grün, ruff, `makemigrations --check`,
`tsc -b`, `check:dialogs`, `check:bundle` (≈ 90 KB gzip) sauber. Nicht im
Browser geprüft.

## Entscheidungen während der Umsetzung

- **Gemeinsame Basis:** `Question` und `QuestionTemplate` erben von der
  abstrakten Basis `QuestionFields`, mit derselben Prüfung: mindestens zwei
  Optionen, keine doppelten Optionen (deutsch und englisch), englische Optionen
  leer oder vollständig. Die Serializer teilen sich ebenfalls eine Basis.
- **Hinweis:** max. 500 Zeichen, geprüft im Serializer.
- **Übernehmen:** `POST …/questions/` mit genau `{"template": id}`, nur aktive
  Vorlagen; die Frage ist danach eine reine Kopie ohne Rückbezug.
- **Englische Optionen:** Das Formular zeigt sie, gesendet und gespeichert wird
  der deutsche Wert; „Meine Anmeldung“ übersetzt nach Position und zeigt
  gestrichene Optionen als gespeicherten Text.
- **Editor:** Speichern ist gesperrt, solange englische Optionen nur teilweise
  gefüllt sind oder eine englische Option ohne deutsche dasteht.
- **„Zuletzt geändert von“** einer Vorlage sehen nur Systemadmins.
- **Admin-Seite:** eigener Navigationseintrag „Fragenvorlagen“ nach „Admin“;
  keine Sortierung per Hoch/Runter (wie bei Fragen), neue Vorlagen kommen ans
  Ende.
- **Demo-Daten:** vier Platzhaltervorlagen (Ernährung, Barrierefreiheit,
  Fachbereich, Berufsgruppe); die echten Inhalte liefern die Fachleute.

## Offen

- **Übersetzungsvorschlag fehlt in ticketBAR ganz:** Es gibt keinen
  `/api/translate/`-Endpunkt und keinen `TranslationFormProvider`. Damit fehlt
  auch der Knopf „Vorschlag übersetzen für alle Optionen“ aus dem Design.
  `CONTENT_TRANSLATION_PROVIDER` und `LIBRETRANSLATE_URL` sind konfiguriert,
  werden aber nicht genutzt.
- Bestehende Fragen mit doppelten Optionen lassen sich erst nach Bereinigung
  wieder speichern (vor dem Produktivbetrieb kein Thema).
- Keine Komponententests für Fragenreiter und Admin-Seite, nur Tests der
  Hilfsfunktionen.
- Zusammenführung mit `feature/stufe2-mitteilungen`: beide ändern
  `manage/serializers/events.py` (`REQUIRED_TRANSLATIONS`, Felder) – kleiner
  Konflikt beim zweiten Merge.
