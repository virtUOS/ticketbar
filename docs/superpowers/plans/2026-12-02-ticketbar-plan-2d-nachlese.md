# ticketBAR Plan 2d – Nachlese

Stand: 2026-12-02. Branch `feature/nachfragen`, nicht gemergt.

## Was gebaut wurde

- **Fragen:**
  - Neuer Schalter „Im Anmeldeformular zeigen“. Ist er aus, ist die Frage nur als Nachfrage nutzbar.
  - „Sonstiges“ mit Freitext bei Einfach- und Mehrfachauswahl, auch in Fragenvorlagen. Eine Anmeldung darf höchstens einen eigenen Text haben, 1–200 Zeichen.
- **Nachfragen senden:**
  - Auf der Fragenseite: Stand „34 von 50 haben geantwortet“ und Knopf „Als Nachfrage senden“ mit Statusauswahl (Vorgabe: bestätigt und Nachrückerliste) und Rückfrage.
  - Der Verlauf bisheriger Nachfragen bleibt auch nach Beginn sichtbar.
  - Sammelaktion „Nachfrage senden“ in der Teilnehmerliste.
  - Wer schon geantwortet hat, wird übersprungen.
- **Mail:** „Eine Frage zu …“ mit einem Link je Antwort (Ja/Nein bzw. je Option, bei „Sonstiges“ und Mehrfachauswahl ein Link „Antworten“).
  - Die Mail entfällt, wenn die Person inzwischen geantwortet hat, abgesagt ist oder die Veranstaltung begonnen hat.
- **Meine Anmeldung:**
  - Block „Bitte beantworten“ mit Vorauswahl aus dem Link, nur für die verlinkte Frage. Gespeichert wird erst mit „Absenden“.
  - Beantwortete Fragen lassen sich ändern, bis die Veranstaltung beginnt.
- **Antworten** landen in derselben Spalte wie Antworten aus dem Formular, also in Liste und Export. Der Verlauf zeigt „Nachfrage gesendet“ und „Antwort gegeben“.

## Abweichungen vom Plan und Entscheidungen während der Umsetzung

- **Leere Antworten werden nie gespeichert.**
  - Bei der Anmeldung entfällt ein leerer Freitext oder eine leere Mehrfachauswahl einfach.
  - Beim Beantworten wird leer mit einem Fehler abgelehnt.
  - Freitext wird ohne Leerzeichen am Rand gespeichert.
- **Einen Wert löschen geht nur über die Schnittstelle.** Auf der Seite gibt es dafür keinen Knopf; ein leeres Absenden zeigt „Bitte beantworten Sie diese Frage.“
- **Veranstaltung löschen** entfernt ihre Nachfragen mit. Eine einzelne Frage mit Nachfrage bleibt gesperrt (409).
- **Der Sende-Dialog zeigt keine Vorschau der Empfängerzahl**, anders als im Design vorgesehen. Die Schnittstelle bietet keine Zählung je Status; der Stand „x von y“ zeigt die Lage. Die Zahl steht nach dem Senden da.
- Eigene Texte für Nachfragen:
  - „Niemand mehr zu fragen“ statt des Mitteilungstexts.
  - Übersprungene werden mit „schon geantwortet“ erklärt.

## Offen / bewusst nicht gemacht

- Öffnet jemand einen Mail-Link zu einer schon beantworteten Frage, zeigt die Seite die gespeicherte Antwort. Die Wahl aus dem Link wird nicht vorgeschlagen.
- Jede Antwort schreibt einen Verlaufseintrag, auch wenn sie sich nicht geändert hat. Das ist begrenzt durch die Drosselung und still.
- Leistung:
  - Die Fragenliste zählt die Antworten je Frage einzeln. Für das HOI reicht das.
  - Die Teilnehmer-Detailansicht lädt die Fragenliste nur für die Verlaufstexte.
  - Nicht mehr versendbare Nachfrage-Einträge werden im Hintergrundlauf 30 Tage lang erneut geprüft.
- Optionen nach dem Senden zu ändern, kann alte Links verschieben; das ist im Design als Risiko akzeptiert.
- Nicht im Browser durchgeklickt: Fragen-Editor, Sende-Dialog, Sammelaktion, „Bitte beantworten“.

## Prüfungen

Diese Prüfungen sind grün:
- Backend: 752 Tests und ruff.
- Frontend: vitest mit 402 Tests, `tsc -b`, `check:dialogs` und `check:bundle` (90 KiB von 120 KiB gzip).

Jede Aufgabe wurde einzeln geprüft. Bei Aufgabe 4 und 5 brauchte es dafür je eine Korrekturrunde. Die Gesamtprüfung fand zwei Fehler, beide sind behoben und nachgeprüft:
- Das Löschen einer Veranstaltung mit Nachfrage scheiterte.
- Die Vorauswahl aus dem Link galt für alle Fragen statt nur für die verlinkte.
