# Plätze insgesamt ohne Kontingent-Wissen

Stand: 2026-12-07 · Anlass: manuelle Review

## Warum

Wer eine kleine Veranstaltung anlegt, will nur sagen „30 Plätze“. Heute hat eine neue
Veranstaltung kein Kontingent, Veröffentlichen verlangt mindestens eines, und dafür muss
man den Reiter „Kontingente & Codes“ finden und ein Kontingent benennen. Für viele ist
die Idee der Kontingente zu komplex und bei kleinen Veranstaltungen unnötig.

## Ziele

1. **Karte „Teilnahme“ in der Übersicht** (nach „Zeit und Ort“, vor dem Speichern-Knopf):
   - **Plätze insgesamt** (Zahl, Pflicht zum Veröffentlichen),
   - **Anmeldungen bestätigen**: „Automatisch“ / „Nach Prüfung durch das Team“,
   - **Wenn alle Plätze vergeben sind**: „Warteliste“ / „Keine weiteren Anmeldungen“,
   - darunter ein Hinweis mit Link „In Kontingente aufteilen“ zum Reiter, z. B. für
     Frühbuchung oder Reserve mit Code.
2. **Ein stilles Standard-Kontingent.** Ohne Kontingent legt das erste Speichern mit einer
   Platzzahl ein Kontingent an: Name „Allgemein“ (in der Sprache der Oberfläche,
   i18n-Key „General“), öffentlich, ohne Zeitfenster, ohne Weitergabe. Danach ändern die
   drei Felder genau dieses Kontingent.
3. **Einfach oder aufgeteilt.** Die Karte ist bearbeitbar, solange es kein oder genau ein
   Kontingent gibt und dieses „einfach“ ist: öffentlich, ohne Offen ab/bis, Annahme
   „Automatisch“ oder „Nach Prüfung“, ohne Weitergabe. Sonst zeigt sie nur eine
   Zusammenfassung („30 Plätze in 3 Kontingenten“ bzw. „30 Plätze in 1 Kontingent mit
   eigenen Regeln“) und einen Link zum Reiter. Die Karte überschreibt nie feinere
   Einstellungen.
4. **Ein Speichern-Knopf.** Die Karte gehört zum Formular der Übersicht; „Speichern“ wird
   aktiv, wenn sich dort etwas geändert hat, und speichert Veranstaltung und Kontingent.
   Fehler des Kontingents (z. B. weniger Plätze als vergeben) erscheinen am Feld
   „Plätze insgesamt“.
5. **Veröffentlichen ohne Plätze**: in der Liste des Fehlenden steht „Geben Sie in der
   Übersicht die Plätze insgesamt an.“ statt „Mindestens ein Kontingent anlegen“.
6. **Reiter „Kontingente & Codes“** bleibt; sein Einleitungstext sagt, dass Kontingente
   optional sind und die Plätze insgesamt aufteilen.
7. **Anleitung** (`website/anleitung/`): Übersicht und Kontingente angepasst.

## Nicht-Ziele

- Keine eigene Obergrenze über den Kontingenten (die Gesamtzahl ist immer die Summe).
- Keine Änderung an Server, Modell, Platzvergabe oder Rechten; die Karte nutzt die
  vorhandene Kontingent-API.
- Kein Kontingent schon beim Anlegen der Veranstaltung (es hätte 0 Plätze).

## Ansätze

- **A (gewählt):** Gesamtzahl = Summe; einfache Karte über einem stillen Kontingent.
  Platzvergabe unverändert, kleines Risiko.
- B: eigene Obergrenze über den Kontingenten. Flexibler, greift aber in Platzvergabe und
  Nachrücken ein, wo Überbuchung ausgeschlossen bleiben muss.
- Kontingent schon beim Anlegen erzeugen: verworfen, 0 Plätze verwirren.

## Dem Bauenden überlassen

- Ob die Karte die Auslastung (z. B. `QuotaUsageBar`) zeigt.
- Reihenfolge der Anfragen beim Speichern; wenn die Veranstaltung gespeichert wurde, das
  Kontingent aber scheitert, bleibt der Veranstaltungsteil gespeichert und der Fehler steht
  am Feld.
- Nur-Lese-Ansicht (`readOnly`) wie die übrigen Felder der Übersicht.
