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
   für mindestens einen Veranstalter Veranstaltungen anlegen darf (siehe
   [Zugang und Rollen](zugang.md)).
2. **Veranstalter** wählen, falls Sie für mehrere anlegen dürfen.
3. **Titel (deutsch)** eintragen.
4. Unter **Datum und Uhrzeit** den ersten Tag festlegen: Datum, Startzeit und
   Dauer.
5. **Entwurf anlegen** wählen.

Die Veranstaltung entsteht als **Entwurf** und ist noch nicht öffentlich. Der
Editor öffnet sich; dort ergänzen Sie alles Weitere.

## Der Veranstaltungseditor

Oben stehen Titel, Status, Termin und Veranstalter, rechts die Aktionen für
den Status. Darunter die Reiter:

| Reiter | Inhalt |
|---|---|
| **Übersicht** | Titel, Kurztext, Beschreibung, Zeit und Ort, Einbettungscode |
| **Teilnehmende** | alle Anmeldungen ([Teilnehmende](teilnehmende.md)) |
| **Mitteilungen** | Hinweise an die Angemeldeten ([Mitteilungen und Nachfragen](mitteilungen.md)) |
| **Kontingente & Codes** | Plätze und Einladungscodes ([Kontingente und Codes](kontingente.md)) |
| **Fragen** | zusätzliche Fragen im Formular ([Fragen](fragen.md)) |
| **Team** | wer die Veranstaltung mitverwaltet ([Team](team.md)) |
| **Einstellungen** | Anmeldezeitraum, Bestätigung, Erinnerungen, Zusage, Kontakt ([Einstellungen](einstellungen.md)) |

Änderungen gelten, sobald Sie **Speichern** wählen.

### Inhalte

**Titel**, **Kurztext** und **Beschreibung** gibt es auf Deutsch und Englisch;
umschalten können Sie direkt am Feld. Deutsch ist Pflicht, Englisch optional —
fehlt es, sehen englischsprachige Teilnehmende den deutschen Text. Ist ein
Übersetzungsdienst angebunden, schlägt ticketBAR die englische Fassung vor;
übernommen wird sie erst beim Speichern.

- **Kurztext:** ein bis zwei Sätze für die Veranstaltungsliste.
- **Beschreibung:** formatierter Text mit Überschriften, Listen und Links.

### Tage

Eine Veranstaltung hat **1 bis 14 Tage**. Die Anmeldung gilt für alle Tage
gemeinsam; es gibt also nur eine Anmeldung je Person.

- **Datum:** jedes Datum nur einmal.
- **Startzeit:** im 15-Minuten-Raster, standardmäßig zwischen 06:00 und
  22:00 Uhr.
- **Dauer:** 15 Minuten bis 12 Stunden, in 15-Minuten-Schritten. Das Ende
  ergibt sich daraus.

**Tag hinzufügen** ergänzt einen weiteren Tag. Jeder Tag erscheint als eigener
Kalendereintrag.

### Ort

- **Ort:** einer der Orte des Veranstalters (gepflegt unter
  [Einrichtung → Orte](einrichtung.md)). Teilnehmende sehen dann Adresse,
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

## Veröffentlichen

**Veröffentlichen** macht die Veranstaltung sichtbar; die Anmeldung öffnet
gemäß den Kontingenten und dem Anmeldezeitraum. Ein veröffentlichter Termin
wird nicht wieder zum Entwurf.

Zum Veröffentlichen braucht die Veranstaltung **mindestens ein Kontingent**,
und der Beginn muss in der Zukunft liegen. Fehlt etwas, nennt ticketBAR es
unter „Die Veranstaltung kann noch nicht veröffentlicht werden. Es fehlt:“.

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

Admins des Veranstalters finden im Menü **Weitere Aktionen** (⋮) zwei
zusätzliche Punkte:

- **Sperren:** Die Anmeldung stoppt, und das Team kann die Veranstaltung nicht
  mehr ändern, bis ein Admin **Entsperren** wählt. Gesperrte Veranstaltungen
  tragen den Hinweis **Gesperrt**.
- **Löschen:** entfernt die Veranstaltung mit allen Kontingenten, Fragen,
  Codes und Anmeldungen. Zur Sicherheit tippen Sie den Titel ein und wählen
  **Endgültig löschen**. Angemeldete werden dabei **nicht** benachrichtigt —
  wer Teilnehmende informieren will, sagt die Veranstaltung vorher ab.
