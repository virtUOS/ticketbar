# Name in Titel, Vorname, Nachname; geschlechtsneutrale Texte

Stand: 2026-12-07 · Anlass: manuelle Review

## Warum

Das Anmeldeformular hat ein einziges Feld „Name“. An einer Universität gehört der
akademische Titel dazu, und Listen und Exporte brauchen Vor- und Nachnamen getrennt.
Eine Anrede wird nicht erfragt; stattdessen sollen die Texte möglichst überall
geschlechtsneutral sein. Das häufigste nicht neutrale Wort ist „Veranstalter“.

## Ziele

1. **Anmeldeformular**: drei Felder statt „Name“:
   **Titel** (freiwillig, frei, höchstens 50 Zeichen, Vorschläge „Dr.“, „Prof.“,
   „Prof. Dr.“ per `datalist`), **Vorname** (Pflicht, ≤ 100), **Nachname** (Pflicht,
   ≤ 100). Keine Anrede.
2. **Datenmodell**: `Registration` bekommt `title`, `first_name`, `last_name`. Das
   bestehende Feld `name` bleibt und enthält immer den zusammengesetzten Namen
   „Titel Vorname Nachname“ (Leerzeichen, Leeres ausgelassen). Alles, was heute `name`
   liest (Mails, Listen, Programm, Suche), zeigt damit ohne Änderung „Dr. Kim Muster“.
3. **Bestehende Anmeldungen**: Migration teilt `name` am letzten Leerzeichen; das letzte
   Wort wird `last_name`, der Rest `first_name`, `title` bleibt leer, `name` bleibt
   unverändert. Ein Name aus einem Wort wird `last_name`.
4. **Öffentliche API**: `POST` der Anmeldung nimmt `title`, `first_name`, `last_name`;
   Fehler je Feld (`required`, `max_length`). Für noch geöffnete alte Seiten wird ein
   alleiniges `name` wie in 3. geteilt angenommen.
5. **Export**: statt der Spalte „Name“ drei Spalten „Titel“, „Vorname“, „Nachname“;
   Reihenfolge der Zeilen bleibt.
6. **Verwaltung**: Detail einer Anmeldung zeigt den zusammengesetzten Namen wie bisher;
   die Suche findet weiter über `name`. Mustermails (`mail_samples`) zeigen einen Titel.
7. **Geschlechtsneutrale Texte** (Deutsch in Verwaltung, öffentlichen Seiten, Mails,
   Anleitung):
   - „Veranstalter“ → **„Einrichtung“** (alle Formen: „des Veranstalters“ → „der
     Einrichtung“ usw.).
   - Weil der Bereich `/einrichtung` heute „Einrichtung“ heißt, heißt er künftig
     **„Verwaltung“** (Navigation, Überschriften, Hinweise wie „Einrichtung → Orte“ →
     „Verwaltung → Orte“). Adressen bleiben.
   - „Benutzername“ → „Kennung“, „Benutzermenü“ → „Kontomenü“.
   - Weitere Fundstellen generischer Maskulina (Teilnehmer, Nutzer, Ansprechpartner,
     Mitarbeiter, Admin bleibt) neutral fassen.
   - Englische Keys bleiben, nur die deutschen Texte ändern sich.

## Nicht-Ziele

- Keine Anrede, kein Geschlechtsfeld.
- Begleitpersonen behalten ihr freies Feld (eine Zeile pro Person).
- Mitwirkende im Programm behalten ein Namensfeld (auch Gruppen, Einrichtungen).
- Kein Bearbeiten des Namens in der Verwaltung.
- Keine Umbenennung von Code, Adressen oder API-Feldern (`organizer` bleibt).

## Ansätze

- `name` bleibt als zusammengesetztes Feld (gewählt): wenig Umbau, alle Leser bleiben.
- `name` ersetzen durch eine Eigenschaft: sauberer, aber jede Abfrage und Suche auf
  `name` müsste umgebaut werden.

## Dem Bauenden überlassen

Wo der zusammengesetzte Name gebildet wird (Modell-`save` oder Dienst), solange jede
Anlage ihn setzt; Gestaltung der drei Felder (Titel schmal, Vor- und Nachname
nebeneinander ab `sm`).
