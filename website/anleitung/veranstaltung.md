---
title: Veranstaltungen anlegen und veröffentlichen
description: Eine Veranstaltung als Entwurf anlegen, Inhalte, Tage und Ort pflegen, veröffentlichen — und Not-Aus, Beenden, Absagen, Kopieren, Sperren und Löschen.
---

# Veranstaltungen anlegen und veröffentlichen

## Meine Veranstaltungen

**Veranstaltungen** zeigt alle Veranstaltungen, die Sie organisieren oder im
Team betreuen, mit Termin, Status und der Auslastung jedes Kontingents. Über
das Auswahlfeld filtern Sie nach Status. Ein Klick auf eine Zeile öffnet die
Veranstaltung.

## Neue Veranstaltung

1. **Veranstaltungen → Neue Veranstaltung** wählen. Den Knopf sieht nur, wer
   für mindestens eine Einrichtung Veranstaltungen anlegen darf (siehe
   [Zugang und Rollen](zugang.md)). Direkt darunter klappt ein kleines Feld
   auf; eine eigene Seite gibt es nicht.
2. **Einrichtung** wählen, falls Sie für mehrere anlegen dürfen.
3. **Titel (deutsch)** eintragen.
4. **Anlegen** wählen. Mit **Abbrechen** schließen Sie das Feld wieder.

Die Veranstaltung entsteht als **Entwurf** und ist noch nicht öffentlich. Der
Editor öffnet sich unter **Einrichten › Übersicht**; dort ergänzen Sie alles
Weitere, auch Datum und Uhrzeit. Ein Entwurf darf zunächst ohne Termin
bleiben: Die Liste und der Kopf des Editors zeigen dann **Datum offen**.

## Der Veranstaltungseditor

Oben stehen Titel, darunter gut sichtbar das Datum (oder **Datum offen**),
Status und Einrichtung, rechts die Aktionen für den Status. Darunter folgen
drei Bereiche und, darunter, die Reiter des gewählten Bereichs. Ein Klick auf
einen Bereich öffnet dessen ersten Reiter.

| Bereich | Reiter | Inhalt |
|---|---|---|
| **Einrichten** | **Übersicht** | Titel, Kurztext, Beschreibung, Zeit und Ort, Einbettungscode |
| | **Kontingente & Codes** | Plätze und Einladungscodes ([Kontingente und Codes](kontingente.md)) |
| | **Fragen** | zusätzliche Fragen im Formular ([Fragen](fragen.md)) |
| | **Team** | wer die Veranstaltung mitverwaltet ([Team](team.md)) |
| | **Einstellungen** | Anmeldezeitraum, Bestätigung, Erinnerungen, Zusage, Kontakt ([Einstellungen](einstellungen.md)) |
| **Informieren** | **Seiten** | Hinweisseiten ([Hinweisseiten](seiten.md)) |
| | **Mitteilungen** | Hinweise an die Angemeldeten ([Mitteilungen und Nachfragen](mitteilungen.md)) |
| **Durchführen** | **Teilnehmende** | alle Anmeldungen ([Teilnehmende](teilnehmende.md)) |
| | **Beiträge** | eingereichte Beiträge ([Beiträge](beitraege.md)) |
| | **Programm** | Sessions auf Tage und Räume legen ([Programm](programm.md)) |

Öffnen Sie eine Veranstaltung aus der Liste, landen Sie auf dem Reiter, den
Sie in diesem Browser zuletzt für diese Veranstaltung benutzt haben, sonst auf
**Übersicht**. Das Merken geschieht nur im Browser; ist der Speicher gesperrt,
beginnt der Editor einfach immer bei **Übersicht**.

Änderungen gelten, sobald Sie **Speichern** wählen. **Abbrechen** verwirft
alle Änderungen seit dem letzten Speichern. **Anmeldeformular ansehen** daneben
öffnet das Formular in einem neuen Tab, auch bei Entwürfen ([Fragen](fragen.md)).

### Inhalte

**Titel**, **Kurztext** und **Beschreibung** gibt es auf Deutsch und Englisch;
umschalten können Sie direkt am Feld. Deutsch ist Pflicht, Englisch optional —
fehlt es, sehen englischsprachige Teilnehmende den deutschen Text. Ist ein
Übersetzungsdienst angebunden, schlägt ticketBAR die englische Fassung vor;
übernommen wird sie erst beim Speichern.

- **Kurztext:** ein bis zwei Sätze für die Veranstaltungsliste.
- **Beschreibung:** formatierter Text mit Überschriften, Listen und Links.

### Tage

Eine Veranstaltung hat **bis zu 14 Tage**. Die Anmeldung gilt für alle Tage
gemeinsam; es gibt also nur eine Anmeldung je Person. Ein Entwurf darf noch
keinen Tag haben: Dann ist das Feld leer, und **Tag hinzufügen** legt den
ersten an. Sobald Tage gespeichert sind, muss mindestens einer bleiben.

- **Datum:** jedes Datum nur einmal.
- **Startzeit:** im 15-Minuten-Raster, standardmäßig zwischen 06:00 und
  22:00 Uhr.
- **Dauer:** zwei Auswahlfelder, **Stunden** (0 bis 12) und **Minuten**
  (00, 15, 30, 45). Mindestens 15 Minuten, höchstens 12 Stunden. Das Ende
  ergibt sich daraus. Stammt eine ältere Dauer nicht aus dem Raster, steht
  sie als „(bisher)“ zur Auswahl.

**Tag hinzufügen** ergänzt einen weiteren Tag. Jeder Tag erscheint als eigener
Kalendereintrag.

### Ort

- **Ort:** einer der Orte der Einrichtung (gepflegt unter
  [Verwaltung → Orte](einrichtung.md)). Teilnehmende sehen dann Adresse,
  Anfahrt, Hinweise zur Barrierefreiheit und den Kartenlink.
- **Ergänzende Ortsangabe:** optional, z. B. „Foyer“; mehrzeilig, erscheint
  unter dem Ort.
- **Kein Ort (Freitext):** Ohne Ortsvorlage beschreiben Sie den Ort im Feld
  **Ort (Freitext)**, z. B. Adresse und Raum.
- **Online-Link:** optional, z. B. ein Link zur Videokonferenz. Teilnehmende
  sehen ihn als **Online teilnehmen**.

!!! note "Änderungen nach dem Veröffentlichen"
    Ändern Sie bei einer veröffentlichten Veranstaltung Zeit oder Ort,
    bekommen alle bestätigten und vorläufig angemeldeten Personen eine Mail
    mit aktualisiertem Kalendereintrag.

### Teilnahme

Die Karte **Teilnahme** legt fest, wie viele Personen kommen können:

- **Plätze insgesamt:** die Zahl der Plätze. Leer lassen, solange sie noch
  nicht feststeht; ohne Plätze lässt sich die Veranstaltung nicht
  veröffentlichen. Beim ersten Speichern legt ticketBAR dafür still ein
  Kontingent „Allgemein“ an.
- **Anmeldungen bestätigen:** **Automatisch** oder **Nach Prüfung durch das
  Team**.
- **Wenn alle Plätze vergeben sind:** **Warteliste** oder **Keine weiteren
  Anmeldungen**.

Wie bei den übrigen Feldern speichert **Speichern** die ganze Seite. Können
die Plätze nicht gespeichert werden, etwa weil schon mehr Personen angemeldet
sind, steht der Hinweis am Feld **Plätze insgesamt**; die übrigen Änderungen
sind trotzdem gespeichert.

Brauchen Sie Frühbuchung oder eine Reserve mit Einladungscodes, teilen Sie die
Plätze unter **In Kontingente aufteilen** auf; mehr dazu bei
[Kontingente und Codes](kontingente.md). Gibt es mehrere Kontingente, zeigt
die Karte nur eine Zusammenfassung und verweist auf den Reiter
**Kontingente & Codes**.

## Veröffentlichen

**Veröffentlichen** macht die Veranstaltung sichtbar; die Anmeldung öffnet
gemäß den Kontingenten und dem Anmeldezeitraum. Ein veröffentlichter Termin
wird nicht wieder zum Entwurf.

Zum Veröffentlichen braucht die Veranstaltung **Plätze** (auf der Karte Teilnahme oder als Kontingent)
und einen Termin, und der Beginn muss in der Zukunft liegen. Fehlt etwas,
nennt ticketBAR es unter „Die Veranstaltung kann noch nicht veröffentlicht
werden. Es fehlt:“. Fehlt das Datum, steht dort „Legen Sie Datum und Uhrzeit
fest.“

## Status und Aktionen

| Status | Bedeutung | Mögliche Aktionen |
|---|---|---|
| **Entwurf** | nicht öffentlich | Veröffentlichen |
| **Veröffentlicht** | Anmeldung nach den Regeln der Kontingente | Anmeldung stoppen (Not-Aus), Beenden, Veranstaltung absagen |
| **Pausiert** | sichtbar, aber keine neuen Anmeldungen | Anmeldung fortsetzen, Beenden, Veranstaltung absagen |
| **Beendet** | Anmeldung endgültig geschlossen | — |
| **Abgesagt** | Veranstaltung fällt aus | — |

**Anmeldung stoppen (Not-Aus)**
:   Ein Klick, ohne Rückfrage: Die Anmeldung pausiert sofort, etwa bei
    unerwartetem Andrang. **Anmeldung fortsetzen** öffnet sie wieder.

**Beenden**
:   Schließt die Anmeldung endgültig. Die Anmeldungen bleiben bestehen.

**Veranstaltung absagen**
:   Alle Angemeldeten werden abgemeldet und per Mail benachrichtigt; der
    Kalenderanhang entfernt den Termin aus ihrem Kalender. Danach lässt sich
    die Veranstaltung nicht mehr ändern.

**Kopieren**
:   Legt eine neue Veranstaltung als Entwurf an, mit Inhalten, Tagen,
    Kontingenten, Fragen, Einstellungen und Team als Vorlage — praktisch für
    die nächste Ausgabe eines Workshops. Anmeldungen und Einladungscodes
    werden nicht kopiert; passen Sie in der Kopie die Termine an. Auch
    abgesagte Veranstaltungen lassen sich kopieren.

Beenden und Absagen fragen vorher nach und lassen sich nicht rückgängig
machen.

## Sperren und Löschen (Admins)

Admins der Einrichtung finden im Menü **Weitere Aktionen** (⋮) zwei
zusätzliche Punkte:

- **Sperren:** Die Anmeldung stoppt, und das Team kann die Veranstaltung nicht
  mehr ändern, bis ein Admin **Entsperren** wählt. Gesperrte Veranstaltungen
  tragen den Hinweis **Gesperrt**.
- **Löschen:** entfernt die Veranstaltung mit allen Kontingenten, Fragen,
  Codes und Anmeldungen. Zur Sicherheit tippen Sie den Titel ein und wählen
  **Endgültig löschen**. Angemeldete werden dabei **nicht** benachrichtigt —
  wer Teilnehmende informieren will, sagt die Veranstaltung vorher ab.
