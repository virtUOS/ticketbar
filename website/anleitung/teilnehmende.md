---
title: Teilnehmende verwalten
description: Die Liste der Teilnehmenden mit Filtern und Sammelaktionen, die Details einer Anmeldung mit Verlauf und Notizen, Entscheidungen und der Export als CSV oder Excel.
---

# Teilnehmende verwalten

Der Reiter **Teilnehmende** (**Durchführen › Teilnehmende**) zeigt alle Anmeldungen der Veranstaltung mit
**Name**, **E-Mail**, **Status**, **Kontingent**, **Begleitpersonen**, Platz
auf der **Nachrückerliste** und dem Datum der Anmeldung. Alle im Team sehen
dieselbe Liste.

## Suchen und filtern

- **Suche:** nach Name oder E-Mail.
- **Status:** z. B. nur **Vorläufig**, um offene Prüfungen abzuarbeiten,
  oder nur **Nachrückerliste**.
- **Zusage:** **Zusage offen** oder **Zugesagt**, wenn die Veranstaltung um
  Zusage bittet.
- **Kontingent:** nur ein Kontingent.

Die Filter stehen in der Adresse der Seite; ein Lesezeichen oder ein geteilter
Link zeigt dieselbe Auswahl.

## Entscheidungen

Jede Entscheidung bekommt die Person per Mail.

| Aktion | Für | Wirkung |
|---|---|---|
| **Annehmen** | Vorläufig | Der Platz ist bestätigt. |
| **Ablehnen** | Vorläufig | Die Anmeldung ist abgelehnt, der Platz wird frei. |
| **Absagen** | aktive Anmeldungen | Die Anmeldung ist abgesagt, der Platz wird frei und jemand kann nachrücken. |
| **Platz anbieten** | Nachrückerliste | Die Person rückt außer der Reihe nach, wenn ihr Kontingent einen freien Platz hat. Die Annahmeregel des Kontingents entscheidet, ob der Platz bestätigt oder vorläufig ist. |
| **Zusage eintragen** | Zusage offen | Für Zusagen auf anderem Weg, etwa telefonisch. Der Platz bleibt erhalten. |

**Platz anbieten** funktioniert auch nach der Grenze fürs automatische
Nachrücken (siehe [Einstellungen](einstellungen.md)).

### Sammelaktionen

Wählen Sie Personen über die Kästchen links aus (oder alle auf der Seite).
Über der Liste erscheinen dann die Sammelaktionen: **Annehmen**,
**Ablehnen**, **Absagen**, **Mitteilung an Ausgewählte** und **Nachfrage
senden**. Nach jeder Aktion zeigt ticketBAR, bei wem es geklappt hat und bei
wem nicht, etwa weil eine Anmeldung nicht mehr vorläufig war.

## Details einer Anmeldung

Ein Klick auf eine Person öffnet ihre Details:

- **Angaben:** E-Mail, Kontingent, Begleitpersonen (mit Namen), Sprache,
  Anmeldedatum, letzte Statusänderung, Zusage und wann die Mailadresse
  bestätigt wurde.
- **Antworten** auf die Fragen.
- **Verlauf:** jede Statusänderung mit Zeitpunkt und Grund, dazu
  Erinnerungen, Zusagen, Mitteilungen, Nachfragen und Antworten — wer, wann,
  warum.
- **Notiz hinzufügen:** Notizen sieht nur das Team; die Person wird nicht
  benachrichtigt. Sie ersetzen private Listen und Notizzettel.

Die Knöpfe für Entscheidungen stehen ebenfalls hier. **Zurück zur Liste**
behält Ihre Filter.

## Export

**CSV** und **Excel** über der Liste laden alle Anmeldungen der Veranstaltung
herunter, samt Antworten auf die Fragen. Bedenken Sie: Die Datei
enthält Personendaten. Speichern Sie sie nur, wo es nötig ist, und löschen Sie
sie, wenn Sie sie nicht mehr brauchen.

## Löschfrist

Eine bestimmte Zeit nach dem Ende der Veranstaltung löscht ticketBAR alle
Personendaten: Anmeldungen samt Verlauf und Mails, Team-Einladungen und
Adressen an Einladungscodes. Die Frist ist an der Einrichtung hinterlegt
(Voreinstellung 180 Tage, siehe [Systemverwaltung](systemverwaltung.md)). Danach zeigt die Liste „Personendaten wurden am …
gelöscht. Es bleiben nur anonyme Zahlen.“
