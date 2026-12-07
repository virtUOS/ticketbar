---
title: Hinweisseiten
description: Eigene Informationsseiten zu einer Veranstaltung anlegen, öffentlich oder nur für Angemeldete, z. B. für Anreise, Hotels und Programm — und in die eigene Website einbetten.
---

# Hinweisseiten

Neben der Anmeldung brauchen Veranstaltungen oft weitere Informationen:
Anreise, Hinweise zum Ablauf, Hotels. Dafür legen Sie im Reiter **Seiten** (**Informieren › Seiten**) des
Veranstaltungseditors eigene Hinweisseiten an. Jede Seite hat einen Titel und
einen formatierten Text.

## Neue Seite

**Neue Seite** öffnet das Formular:

Titel
:   Auf Deutsch (Pflicht) und Englisch. Ist ein Übersetzungsdienst angebunden,
    füllt der Vorschlagsknopf das englische Feld.

Text
:   Der Inhalt der Seite, mit Überschriften, Listen und Links.

Web-Adresse
:   Der Teil der Adresse nach dem Veranstaltungsnamen, z. B. `anreise`. Erlaubt
    sind Kleinbuchstaben, Ziffern und Bindestriche, höchstens 60 Zeichen,
    einmalig je Veranstaltung. `program`, `register` und `contributions` sind reserviert. Bei
    neuen Seiten schlägt ticketBAR die Web-Adresse aus dem deutschen Titel vor.

Sichtbarkeit
:   **Öffentlich** oder **Nur für Angemeldete** (siehe unten).

Veröffentlicht
:   Erst mit gesetztem Häkchen ist die Seite für andere sichtbar. Bis dahin
    können Sie in Ruhe schreiben.

Die Reihenfolge ändern Sie mit den Pfeilen nach oben und unten. Löschen fragt
vorher nach. Kopieren Sie eine Veranstaltung, werden die Seiten mitkopiert,
jedoch unveröffentlicht.

## Öffentliche Seiten

Veröffentlichte öffentliche Seiten erscheinen auf der Veranstaltungsseite als
Reiter nach **Übersicht**, unter `/e/<Veranstaltung>/<Seite>`. Besucherinnen und
Besucher mit englischer Oberfläche sehen den deutschen Text, wenn es keinen
englischen gibt.

## Nur für Angemeldete

Diese Seiten sehen nur Personen mit **bestätigter** Anmeldung, bei Veranstaltungen
mit Mailbestätigung erst nach bestätigter Mailadresse. Die Veranstaltung muss
veröffentlicht und nicht gesperrt sein. Die Seiten stehen in
[Meine Anmeldung](meine-anmeldung.md) im Abschnitt **Informationen für
Teilnehmende**. Alle anderen erhalten „Seite nicht gefunden“, auch wer die
Adresse kennt.

Typischer Einsatz: Buchungslinks für Hotelkontingente, die nicht öffentlich
werden sollen.

!!! info "Hinweis in der Bestätigungsmail"
    Gibt es solche Seiten, enthält die Mail „Anmeldung bestätigt“ — nur diese —
    den Satz „Weitere Informationen für Teilnehmende (zum Beispiel zu Hotels)
    finden Sie unter „Meine Anmeldung“.“

## Einbetten

Jede veröffentlichte öffentliche Seite lässt sich einzeln in die eigene Website
einbinden. Die Karte **Einbinden** im Reiter **Übersicht** bietet je Seite einen
Code ([Einbinden](einbinden.md)); die Adresse lautet
`/embed?event=<Veranstaltung>&page=<Seite>&lang=de` (oder `en`). Die Reiter im
Rahmen halten Besucher im eingebetteten Bereich.
