---
title: Einrichtung verwalten
description: Orte, Gruppenfreigaben und Mitglieder einer Einrichtung (eines Veranstalters) pflegen.
---

# Einrichtung verwalten

Jede Veranstaltung gehört zu einem Veranstalter, also einer Einrichtung wie
einem Institut oder einem Projekt. Admins der Einrichtung finden im Menü
**Einrichtung**, alle anderen Mitglieder **Meine Einrichtungen**. Gehören Sie
zu mehreren Einrichtungen, wählen Sie zuerst eine aus; oben rechts wechseln Sie
jederzeit.

Die Seite hat drei Reiter: **Orte** und **Gruppen** (nur für Admins) sowie
**Mitglieder**.

## Orte

Orte sind die Räume und Gebäude, in denen die Veranstaltungen stattfinden. Das
Team wählt sie beim Anlegen einer Veranstaltung aus, statt die Adresse jedes
Mal neu zu tippen. **Neuer Ort** fragt nach:

- **Name** (Deutsch ist Pflicht, Englisch optional) und optional **Raum**,
  z. B. „Raum 15/E04“.
- **Adresse:** Straße und Hausnummer, PLZ, Ort.
- **Link zur Karte**, z. B. zum Lageplan des Campus.
- **Anfahrt:** Anfahrt, Eingang, Parken.
- **Barrierefreiheit:** stufenloser Zugang, Aufzug, barrierefreies WC,
  Induktionsschleife.

Teilnehmende sehen all das auf der Veranstaltungsseite und auf „Meine
Anmeldung“; die Adresse steht auch im Kalendereintrag.

Ein Ort, den Veranstaltungen nutzen, lässt sich nicht löschen. ticketBAR
bietet dann **Stattdessen deaktivieren** an: Bestehende Veranstaltungen
behalten den Ort, für neue ist er nicht mehr wählbar.

## Gruppen

Hier legen Admins fest, welche Gruppen des Hochschul-Logins Veranstaltungen
für die Einrichtung anlegen dürfen — ohne dass jede Person einzeln Mitglied
werden muss.

- **Gruppe hinzufügen** und den Namen der Gruppe so eintragen, wie der
  Identity Provider sie übermittelt, z. B. `zfw-staff`. Die genauen Namen
  kennt das Rechenzentrum.
- `*` erlaubt es **allen Konten der Hochschule**. ticketBAR fragt dabei
  ausdrücklich nach.

Ohne Gruppe dürfen nur die Mitglieder der Einrichtung Veranstaltungen anlegen.
Wird eine Gruppe entfernt, können ihre Mitglieder keine neuen Veranstaltungen
mehr anlegen; bestehende Veranstaltungen und Teams bleiben unverändert.

## Mitglieder

Die Mitgliederliste zeigt alle Personen mit ihrer **Stufe** (Admin, Redaktion,
Mitglied; siehe [Zugang und Rollen](zugang.md)). Wer kein Admin ist, sieht die
Adressen nur gekürzt.

**Person hinzufügen**
:   Für Personen, die sich schon einmal bei ticketBAR angemeldet haben:
    suchen, auswählen, hinzufügen.

**Per E-Mail einladen**
:   Für alle anderen. Die Einladung gilt 14 Tage; je Adresse gibt es nur eine
    offene. **Erneut senden** verschickt sie noch einmal und verlängert die
    Frist.

Admins wählen beim Hinzufügen die Stufe, auch Admin; Einladungen gehen nur an
Mitglied oder Redaktion — eingeladene Personen werden Admin erst später über
**Stufe ändern**. Alle anderen fügen nur als **Mitglied** hinzu oder laden so
ein.

- **Stufe ändern** und **Entfernen** stehen nur Admins offen.
- **Austreten** verlässt die Einrichtung selbst. Offene Einladungen, die Sie
  verschickt haben, werden zurückgezogen; Ihre Veranstaltungsteams bleiben
  unverändert.
- Die **letzte Admin-Person** kann weder entfernt noch herabgestuft werden und
  nicht austreten. Machen Sie zuerst jemand anderen zum Admin.
