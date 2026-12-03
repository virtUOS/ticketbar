---
title: Systemverwaltung
description: Veranstalter anlegen, ihre Admins benennen, Löschfristen festlegen und Fragenvorlagen für alle Teams pflegen.
---

# Systemverwaltung

Dieses Kapitel ist für Systemadmins: Mitglieder der Admin-Gruppe im Identity
Provider. Sie sehen im Menü zusätzlich **Admin** und **Fragenvorlagen** und
können überall eingreifen, wo Admins einer Einrichtung es können.

## Veranstalter

**Admin** öffnet die Liste der Veranstalter. Veranstalter sind Einrichtungen
wie ein Institut, ein Projekt oder eine Stabsstelle. Jede Veranstaltung und
jeder Ort gehört zu genau einem Veranstalter.

**Neuer Veranstalter** fragt nach:

Name
:   Wie er auf den Veranstaltungsseiten erscheint.

Kurzname
:   Kleinbuchstaben, Ziffern und Bindestriche, z. B. `hoi`. Teil der
    Webadressen der Einrichtungsseiten und des Einbettungscodes für die
    Veranstaltungsliste; lässt sich später nicht mehr ändern.

Kontaktadresse
:   Standard-Kontakt für Teilnehmende; jede Veranstaltung kann eine eigene
    angeben.

Name für Einwilligungen
:   Steht in Einwilligungstexten, z. B. „HOI darf mich zu Folgeformaten
    einladen“.

Löschfrist (Tage)
:   So viele Tage nach dem Ende einer Veranstaltung löscht ticketBAR ihre
    Personendaten (30 bis 3650, Voreinstellung 180). Es bleiben nur anonyme
    Zahlen.

Danach benennen Sie die Admins: im Menü der Zeile **Mitglieder verwalten**
wählen, die Person hinzufügen und ihre Stufe auf **Admin** setzen (siehe
[Einrichtung](einrichtung.md#mitglieder)). **Einrichtung öffnen** führt zu
Orten und Gruppen des Veranstalters.

Ein Veranstalter mit Veranstaltungen lässt sich nicht löschen. Beim Löschen
eines Veranstalters ohne Veranstaltungen verschwinden auch seine ungenutzten
Orte, Mitglieder und Gruppenfreigaben.

## Fragenvorlagen

Fragenvorlagen sind Standardfragen, die jedes Team mit einem Klick über **Aus
Vorlage** ins Anmeldeformular übernehmen kann ([Fragen](fragen.md)) — etwa
nach Ernährungswünschen oder dem Einverständnis mit Fotos.

- **Neue Vorlage** hat dieselben Felder wie eine Frage: Fragetext, Typ,
  Optionen, Pflicht, Hinweis.
- Die Spalte **Sprachen** zeigt, ob die Vorlage auf Deutsch und Englisch
  (**de/en**) oder **nur de** vorliegt.
- **Ausblenden** nimmt eine Vorlage aus der Auswahl, ohne sie zu löschen;
  **Einblenden** holt sie zurück.
- Änderungen und Löschen wirken nur auf **künftige** Übernahmen. Bereits
  übernommene Fragen bleiben unverändert.

## Veranstaltungen sperren und löschen

Wie die Admins einer Einrichtung können Systemadmins jede Veranstaltung
sperren, entsperren und löschen (siehe
[Anlegen und veröffentlichen](veranstaltung.md#sperren-und-löschen-admins)).
