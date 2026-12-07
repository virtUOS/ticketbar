---
title: Einstellungen einer Veranstaltung
description: Anmeldezeitraum, Begleitpersonen, Bestätigung der Mailadresse, Nachrücken, Erinnerungen, Zusage der Teilnahme und Kontaktadresse.
---

# Einstellungen einer Veranstaltung

Der Reiter **Einstellungen** (**Einrichten › Einstellungen**) regelt, wie die Anmeldung abläuft. Alle Felder
haben sinnvolle Voreinstellungen; ändern Sie nur, was Sie brauchen, und wählen
Sie dann **Speichern**. Zeitpunkte wählen Sie als Datum und volle Stunde.

## Anmeldung

Anmeldung ab
:   Optional. Leer: sobald die Veranstaltung veröffentlicht ist.

Anmeldung bis
:   Optional. Leer: bis zum Beginn der Veranstaltung.

Begleitpersonen je Anmeldung (max.)
:   0 = keine Begleitpersonen. Begleitpersonen belegen Plätze im selben
    Kontingent, haben aber keinen eigenen Status und keine eigene Mail.

Zusätzlich gelten die Zeitfenster der einzelnen Kontingente
([Kontingente und Codes](kontingente.md)).

## Mailbestätigung

Mit **Teilnehmende müssen ihre E-Mail-Adresse bestätigen (Double-Opt-in)**
gilt eine Anmeldung erst, wenn die Person den Link in der Mail geöffnet und
auf „Meine Anmeldung“ bestätigt hat.

Frist zur Bestätigung (Stunden)
:   1 bis 168 Stunden. Unbestätigte Anmeldungen belegen bis dahin einen Platz
    und verfallen danach; der Platz geht an die Warteliste.

In der Liste der Teilnehmenden tragen solche Anmeldungen den Status **Mail
unbestätigt**.

## Warteliste

Automatisch nachrücken bis … Stunden vor Beginn
:   Bis zu diesem Zeitpunkt rückt bei einem freien Platz automatisch die
    nächste Person nach. Leer: bis zum Beginn. Danach kann nur noch das Team
    Plätze anbieten.

## Erinnerungen

Tage vor Beginn
:   Bis zu drei Zahlen zwischen 1 und 60, durch Komma getrennt, z. B.
    `7, 1` (die Voreinstellung). An diesen Tagen bekommen alle Bestätigten
    eine Erinnerung mit Kalenderlinks und dem Weg zur Absage. Leer: keine
    Erinnerungen.

## Teilnahme zusagen

Mit **Bestätigte Teilnehmende um eine Zusage der Teilnahme bitten** fragt
ticketBAR vor der Veranstaltung „Kommen Sie noch?“ — damit Plätze von
Personen, die nicht kommen, rechtzeitig an andere gehen.

Anfrage … Tage vor Beginn
:   1 bis 60 Tage. Dann geht die Anfrage per Mail hinaus.

Frist … Tage vor Beginn
:   1 bis 59 Tage, kleiner als die Anfrage. Ohne Zusage bis dahin wird der
    Platz freigegeben und die nächste Person rückt nach. Wer noch nicht
    geantwortet hat, bekommt 24 Stunden vor der Frist eine Erinnerung.

Liegt die Frist näher am Beginn als die Grenze fürs automatische Nachrücken,
weist die Seite darauf hin: Plätze, die nach der Grenze frei werden, besetzt
ticketBAR nicht mehr automatisch.

In der Liste der Teilnehmenden filtern Sie unter **Zusage** nach **Zusage offen** und
**Zugesagt**. Hat jemand auf anderem Weg zugesagt, etwa telefonisch, tragen
Sie das in den Details mit **Zusage eintragen** ein.

## Sichtbarkeit

Mit **In Listen zeigen** (voreingestellt an) erscheint die Veranstaltung auf der
öffentlichen Startseite, auf der Seite ihrer Einrichtung und in der
eingebetteten Liste aller Veranstaltungen. Schalten Sie es aus, wenn die
Veranstaltung nur Eingeladene erreichen soll.

Die Veranstaltung bleibt über ihren Link erreichbar. Auch das Einbetten der
einzelnen Veranstaltung, die Infoseiten und das Programm funktionieren
weiter.

## Kontakt

Kontaktadresse für Rückfragen
:   Optional. Leer: die Kontaktadresse der Einrichtung. Sie steht auf der
    Veranstaltungsseite und in jeder Mail; Antworten auf Mails gehen an diese
    Adresse.
