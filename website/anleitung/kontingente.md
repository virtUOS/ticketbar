---
title: Kontingente und Codes
description: Plätze auf Kontingente aufteilen, Annahmeregeln und Warteliste festlegen, freie Plätze weitergeben und Einladungscodes erzeugen und verschicken.
---

# Kontingente und Codes

Kontingente sind optional: Für eine einfache Veranstaltung genügen die
**Plätze insgesamt** auf der Karte Teilnahme in der Übersicht, siehe
[Veranstaltungen](veranstaltung.md). Kontingente brauchen Sie erst, wenn Sie
die Plätze aufteilen wollen, z. B. in Frühbuchung, allgemein und eine Reserve
für eingeladene Gäste. Die Plätze insgesamt sind die Summe aller Kontingente.

Sie finden die Kontingente im Reiter **Einrichten › Kontingente & Codes**. Die Tabelle
zeigt je Kontingent die Auslastung („18 von 20 Plätzen belegt“, bestätigt,
vorläufig, auf der Warteliste) und die Regeln.

## Kontingent anlegen

**Neues Kontingent** öffnet das Formular:

Name
:   Z. B. „Frühbuchung“, „Allgemein“, „Gäste“. Wer mit Einladungscode kommt,
    sieht den Namen über dem Formular („Einladung für …“).

Plätze
:   Anzahl der Plätze. Es kann nicht weniger Plätze geben, als bereits
    vergeben sind.

Zugang
:   **Öffentlich** — jede Person kann sich anmelden.
    **Nur mit Einladungscode** — nur wer einen Code hat (siehe unten).

Offen ab / Offen bis
:   Optional ein Zeitfenster, z. B. das Ende der Frühbuchungsphase. Sie wählen
    ein Datum und eine volle Stunde. Leer bleibt das Kontingent so lange offen
    wie die Anmeldung insgesamt (siehe **Einstellungen**).

Annahme
:   **Automatisch** — angenommen, solange Plätze frei sind.
    **Nach Prüfung durch das Team** — jede Anmeldung ist zunächst
    **vorläufig**, bis das Team sie annimmt oder ablehnt.
    **Automatisch bis N, danach Prüfung** — die ersten N Anmeldungen dieses
    Kontingents werden automatisch angenommen, alle weiteren geprüft. N tragen
    Sie unter **Automatisch bis (N)** ein.

Wenn voll
:   **Warteliste** — weitere Anmeldungen kommen auf die
    Warteliste. **Geschlossen** — keine weiteren Anmeldungen.

Freie Plätze weitergeben
:   Optional: Unter **Freie Plätze übergeben an …** ein anderes Kontingent
    wählen und unter **… am** den Zeitpunkt (Datum und volle Stunde). Dann gehen die freien Plätze
    dieses Kontingents zu diesem Zeitpunkt in das andere über, z. B. nicht
    genutzte Gast-Plätze in das allgemeine Kontingent. Danach trägt das
    Kontingent die Marke **Übergeben**.

Kontingente mit Anmeldungen lassen sich nicht löschen.

## Wie Plätze vergeben werden

- Eine öffentliche Anmeldung landet im offenen öffentlichen Kontingent, das
  **zuerst ausläuft** und noch genug Plätze hat — Frühbuchung also vor
  allgemein. Wer einen Code einlöst, landet im Kontingent des Codes.
- Begleitpersonen belegen Plätze im selben Kontingent. Reichen die freien
  Plätze nicht für die ganze Anmeldung, kommt sie auf die Warteliste.
- Es gibt **eine Warteliste je Veranstaltung**; jeder Eintrag merkt sich
  sein Kontingent.
- Wird ein Platz frei (Absage, Ablehnung, verfallene Mailbestätigung,
  fehlende Zusage), rücken zuerst Wartende aus **demselben Kontingent** nach;
  in einem öffentlichen Kontingent danach Wartende der anderen öffentlichen
  Kontingente, jeweils in Anmeldereihenfolge. Die Person bekommt eine Mail.
  Bei Kontingenten mit Prüfung wird sie **vorläufig** statt bestätigt.
- Niemand überholt: Passt die nächste Anmeldung samt Begleitpersonen nicht in
  die freien Plätze, wartet sie — und alle hinter ihr auch.
- Wie lange vor Beginn automatisch nachgerückt wird, stellen Sie unter
  [Einstellungen](einstellungen.md) ein. Danach kann nur das Team Plätze
  anbieten ([Teilnehmende](teilnehmende.md)).

!!! info "Keine Überbuchung"
    ticketBAR entscheidet über jeden Platz einzeln und nacheinander. Auch wenn
    sich viele Personen gleichzeitig anmelden, werden nie mehr Plätze vergeben,
    als ein Kontingent hat.

## Einladungscodes

Für Kontingente mit dem Zugang **Nur mit Einladungscode** erzeugen Sie im
selben Reiter unter **Einladungscodes** die Codes. Jeder Code steckt in einem
Link, der direkt zum Anmeldeformular führt.

**Codes erzeugen** fragt nach der **Art des Codes**:

Sammelcode
:   Lässt sich weitergeben, z. B. an eine Gruppe, und bis zur angegebenen
    Anzahl einlösen. Sie legen **Anzahl Codes** und **Einlösungen je Code**
    fest.

Persönliche Codes
:   Jeder Code lässt sich einmal einlösen. Erzeugen Sie sie aus
    **E-Mail-Adressen** (eine pro Zeile; Kommas und Semikolons gehen auch) —
    dann gilt jeder Code nur für diese Adresse und lässt sich aus ticketBAR
    verschicken. Oder als **Anzahl ohne Adresse**, um sie selbst zu verteilen.

Optional begrenzt **Gültig bis** (Datum und volle Stunde) die Laufzeit; ohne
Datum bleibt der Code gültig.

### Codes weitergeben

- **Link kopieren** an einem Code kopiert den Einladungslink, z. B. für einen
  Messenger oder eine eigene Mail.
- **Per Mail senden:** Persönliche Codes mit Adresse auswählen und **Per Mail
  senden** wählen. Die Mail enthält den Knopf **Zur Anmeldung**. Wer seinen
  Code schon bekommen hat, wird übersprungen, außer Sie wählen „Erneut senden
  an Personen, die ihren Code schon erhalten haben“.

Die Tabelle zeigt je Code Art, Adresse, **Eingelöst**, **Gültig bis** und ob
er gesendet wurde.

### Code zurückziehen

**Zurückziehen** löscht einen noch nicht eingelösten Code. Ein schon
eingelöster Code wird gestoppt; bestehende Anmeldungen bleiben.
