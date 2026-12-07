---
title: Beiträge einreichen und auswählen
description: Angemeldete Personen reichen Beiträge ein, das Team wählt aus und teilt die Entscheidungen gesammelt mit — mit Sessions des Teams, Tracks, CSV-Export und Datenlöschung.
---

# Beiträge einreichen und auswählen

Für Tagungen und Konferenzen können angemeldete Personen Beiträge einreichen,
zum Beispiel Vorträge oder Workshops. Das Team sammelt sie im Reiter
**Beiträge** (**Durchführen › Beiträge**) des Veranstaltungseditors, entscheidet und teilt die
Entscheidungen gesammelt mit. Öffentlich erscheint dabei zunächst nichts.
Angenommene Beiträge legen Sie anschließend im Reiter **Durchführen › Programm** auf Tage,
Räume und Uhrzeiten, siehe [Programm planen](programm.md).

## Einstellungen

Die Karte **Beiträge einreichen** im Reiter **Einrichten › Einstellungen** des Veranstaltungseditors enthält:

Angemeldete Personen dürfen Beiträge einreichen
:   Der Schalter für die ganze Funktion. Ohne ihn gibt es auf „Meine
    Anmeldung“ keinen Bereich für Beiträge.

Einreichung ab / Einreichung bis
:   Das Zeitfenster. Beide Angaben sind optional: ohne Beginn sofort, ohne Ende
    ohne Frist.

Erlaubte Dauern (Minuten)
:   Durch Kommas getrennt, z. B. `20, 45, 90`, höchstens 10 verschiedene Werte
    zwischen 5 und 480. Einreichende wählen eine davon.

Höchstzahl der Beiträge
:   Je Person. Leer heißt unbegrenzt; zurückgezogene Beiträge zählen nicht mit.

Hinweis für Einreichende
:   Optionaler Text über dem Einreichungsformular, auf Deutsch und Englisch.

Kopieren Sie eine Veranstaltung, werden diese Einstellungen und die Tracks
mitkopiert, die Beiträge nicht.

## Einreichen

Eingereicht wird auf der Seite [Meine Anmeldung](meine-anmeldung.md). Der
Bereich **Beiträge einreichen** erscheint, wenn

- die Anmeldung bestätigt ist oder auf der Warteliste steht, und bei
  Veranstaltungen mit Mailbestätigung die Mailadresse bestätigt ist,
- die Veranstaltung veröffentlicht und nicht gesperrt ist,
- die Einreichung eingeschaltet ist und das Zeitfenster läuft,
- die Höchstzahl noch nicht erreicht ist.

Das Formular verlangt:

- **Titel** (bis 200 Zeichen) und **Kurzfassung** (bis 3000 Zeichen, nur Text),
- **Dauer** aus den erlaubten Werten und, falls es Tracks gibt, einen **Track**
  (optional),
- die eigene **Einrichtung** und bis zu 10 **weitere Beitragende** mit Namen und
  **Zugehörigkeit**,
- das Häkchen zur **Einwilligung**: Name und Einrichtung aller Beitragenden
  dürfen im öffentlichen Programm erscheinen. Bei jedem Bearbeiten muss es
  erneut gesetzt werden.

Bearbeiten geht nur, solange der Beitrag den Status **Eingereicht** hat und das
Einreichungsfenster offen ist. **Zurückziehen** geht auch nach Ende des Fensters,
solange der Beitrag **Eingereicht** und die Anmeldung aktiv ist. Wer einreicht, bekommt sofort die Mail
„Beitrag eingegangen“.

## Entscheiden und mitteilen

Die Liste im Reiter **Beiträge** lässt sich nach Status und Track filtern. Ein
Klick öffnet den Beitrag mit allen Angaben, der Einwilligung und einer
**internen Notiz**, die nur das Team sieht. Dort wählen Sie **Annehmen**,
**Ablehnen** oder **Zurücksetzen** (zurück auf Eingereicht). Das Team darf
Titel, Kurzfassung, Dauer, Track und Beitragende korrigieren, die Art eines
Eintrags jedoch nicht ändern. Eingereichte Beiträge lassen sich nicht löschen;
lehnen Sie sie stattdessen ab.

Eine Entscheidung geht nicht sofort hinaus. Erst **Entscheidungen mitteilen
(n)** teilt alle offenen Entscheidungen auf einmal per Mail mit. Die Zahl nennt,
wie viele Entscheidungen es sind. Bis dahin sehen die Einreichenden weiter
**Eingereicht**, können den Beitrag aber nicht mehr bearbeiten oder
zurückziehen. Ein Begleittext auf Deutsch und Englisch ist optional und wird
jeder Mail in der Sprache der empfangenden Person beigefügt; fehlt
diese Sprache, steht dort der Text in der anderen. Die Mails heißen „Beitrag
angenommen“ und „Beitrag nicht angenommen“ und gehen an die Person, die
eingereicht hat. Abgesagte oder abgelehnte Anmeldungen bekommen keine Mails zu
Beiträgen; ihre Entscheidung gilt trotzdem als mitgeteilt.

!!! warning "Mitgeteilt ist endgültig"
    Nach dem Mitteilen lässt sich die Entscheidung nicht mehr ändern. Vorher
    fragt ticketBAR zur Sicherheit nach.

## Sessions des Teams

**Session anlegen** erzeugt Einträge des Teams, etwa Eröffnung, Keynote oder
Kaffeepause; im Feld **Typ** wählen Sie **Session** oder **Pause**. Sie sind
sofort angenommen, haben keine einreichende Person und lösen keine Mail aus.
Auch sie lassen sich bearbeiten und löschen.

## Tracks

Über **Tracks** gliedern Sie das Programm thematisch. Jeder Track hat einen Namen
(Deutsch, Englisch), eine Farbe aus einer festen Auswahl und seine Stelle in der
Reihenfolge, die Sie mit den Pfeilen ändern. Löschen fragt nach. Beiträge des
Tracks bleiben bestehen, verlieren aber ihren Track.

## Export

**Export (CSV)** lädt alle Beiträge samt Beitragenden als Tabelle herunter. Die
Spaltenüberschriften folgen der Sprache der Oberfläche.

## Datenlöschung

Wenn die Daten der Teilnehmenden einer Veranstaltung gelöscht werden
([Einstellungen](einstellungen.md)), gilt für Beiträge:

- Nicht angenommene Beiträge werden samt Beitragenden gelöscht.
- Interne Notizen werden geleert, die Verknüpfungen zu Anmeldungen entfernt.
- Angenommene Beiträge bleiben mit Namen und Einrichtungen erhalten, denn dafür
  gaben die Beitragenden ihre Einwilligung zur Veröffentlichung.

Die Datenschutzerklärung enthält einen Absatz dazu.
