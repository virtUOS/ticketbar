---
title: Systemverwaltung
description: Einrichtungen anlegen, in Ordnern ordnen, ihre Admins benennen, Löschfristen festlegen und Fragenvorlagen für alle Teams pflegen.
---

# Systemverwaltung

Dieses Kapitel ist für Systemadmins: Mitglieder der Admin-Gruppe im Identity
Provider. Sie sehen im Menü zusätzlich **Admin**, **Ordner** und **Fragenvorlagen** und
können überall eingreifen, wo Admins einer Einrichtung es können.

## Einrichtungen

**Admin** öffnet die Liste der Einrichtungen, etwa Institute, Projekte oder
Stabsstellen. Jede Veranstaltung und jeder Ort gehört zu genau einer
Einrichtung.

**Neue Einrichtung** fragt nach:

Name
:   Wie sie auf den Veranstaltungsseiten erscheint.

Kurzname
:   Kleinbuchstaben, Ziffern und Bindestriche, z. B. `hoi`. Teil der
    Webadressen der Verwaltungsseiten und des Einbettungscodes für die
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
[Einrichtung verwalten](einrichtung.md#mitglieder)). **Verwaltung öffnen** führt zu
Orten und Gruppen der Einrichtung.

Eine Einrichtung mit Veranstaltungen lässt sich nicht löschen. Beim Löschen
einer Einrichtung ohne Veranstaltungen verschwinden auch ihre ungenutzten
Orte, Mitglieder und Gruppenfreigaben.

## Ordner

Ordner sortieren die Einrichtungen auf der öffentlichen Startseite, etwa
Universität › Fachbereich › Institut. Sie haben keine Rechte und keine
Einstellungen; sie dienen nur der Übersicht. **Ordner** im Menü öffnet die
Liste in der Reihenfolge des Baums.

**Neuer Ordner** fragt nach:

Name
:   Wie der Ordner auf der Startseite heißt.

Kurzname
:   Kleinbuchstaben, Ziffern und Bindestriche. Beim Anlegen folgt er dem
    Namen. Er bildet die Webadresse der Ordnerseite (`/f/<Kurzname>`). Sie
    können ihn später ändern; Links auf die alte Adresse funktionieren dann
    nicht mehr, und die Seite warnt davor.

Oberordner
:   Der Ordner, in dem dieser liegt, oder **Kein Oberordner** für die oberste
    Ebene.

- Es gibt höchstens **drei Ordnerebenen**. Die Einrichtung selbst zählt dabei
  nicht mit.
- Ein Ordner lässt sich nur **löschen, wenn er leer ist**: ohne Unterordner und
  ohne Einrichtungen. Sonst erscheint eine Fehlermeldung.
- Die Zuordnung geschieht im Dialog der Einrichtung (**Admin**, dann
  bearbeiten): Im Feld **Ordner** wählen Sie den Ordner oder **Kein Ordner
  (oberste Ebene)**. Nur die Systemverwaltung setzt diese Zuordnung.

## Die öffentliche Startseite

Gäste sehen auf der Startseite (`/`) unter der Anmeldekarte **Aktuelle
Veranstaltungen**: die oberste Ebene der Ordner und Einrichtungen, jeweils mit
der Zahl der aktuellen Veranstaltungen.

- `/f/<Kurzname>` zeigt einen Ordner mit Brotkrumenpfad und seinen Inhalten, je
  mit Zahl.
- `/o/<Kurzname>` zeigt eine Einrichtung mit der Liste ihrer Veranstaltungen.

Gezählt wird eine Veranstaltung, wenn sie veröffentlicht oder pausiert ist,
nicht von der Systemverwaltung gesperrt wurde, noch nicht vorbei ist und **In
Listen zeigen** eingeschaltet hat ([Einstellungen](einstellungen.md#sichtbarkeit)).
Ausgebuchte Veranstaltungen und solche mit beendeter Anmeldung zählen mit.

Angemeldete Personen sehen die Übersicht nicht; sie landen wie bisher bei
**Veranstaltungen**.

Ordner und Einrichtungen ohne aktuelle Veranstaltung erscheinen nicht in
der Übersicht (die Seite `/o/<Kurzname>` bleibt erreichbar und meldet, dass
es keine kommenden Veranstaltungen gibt). Eine Einrichtung ohne aktuelle Veranstaltung erscheint also erst, wenn
eine Veranstaltung die Bedingungen erfüllt.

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
