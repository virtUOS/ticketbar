---
title: Einrichtung verwalten
description: Orte, Mitglieder und Login-Regeln einer Einrichtung pflegen.
---

# Einrichtung verwalten

Jede Veranstaltung gehört zu einer Einrichtung, etwa einem Institut oder einem
Projekt. Admins der Einrichtung finden im Menü **Verwaltung**, alle anderen
Mitglieder **Meine Einrichtungen**. Gehören Sie
zu mehreren Einrichtungen, wählen Sie zuerst eine aus; oben rechts wechseln Sie
jederzeit.

Die Seite hat zwei Reiter: **Orte** (nur für Admins) und **Mitglieder**.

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

## Mitglieder

Unter **Mitglieder** (im Menü **Verwaltung** bzw. **Meine Einrichtungen**) stehen drei Abschnitte: **Personen**,
**Offene Einladungen** und **Per Login-Regel**. Die Seite sehen alle
Mitglieder der Einrichtung.

### Personen

Die Liste zeigt alle Personen mit ihrer **Stufe**: **Mitglied** oder **Admin**
(siehe [Zugang und Rollen](zugang.md)). Wer kein Admin ist, sieht die Adressen
nur gekürzt.

**Person hinzufügen**
:   Für Personen, die sich schon einmal bei ticketBAR angemeldet haben:
    suchen, auswählen, hinzufügen.

**Per E-Mail einladen**
:   Für alle anderen. Die Einladung gilt 14 Tage; je Adresse gibt es nur eine
    offene. Sie steht bis zur Annahme unter **Offene Einladungen**.
    **Erneut senden** verschickt sie noch einmal und verlängert die Frist.

Admins wählen beim Hinzufügen die Stufe, auch Admin. Einladungen gehen immer
an **Mitglied**; eingeladene Personen werden Admin erst später über
**Stufe ändern**. Alle anderen fügen nur als **Mitglied** hinzu oder laden so
ein.

- **Stufe ändern** und **Entfernen** stehen nur Admins offen.
- **Austreten** verlässt die Einrichtung selbst. Offene Einladungen, die Sie
  verschickt haben, werden zurückgezogen; Ihre Veranstaltungsteams bleiben
  unverändert.
- Die **letzte Admin-Person** kann weder entfernt noch herabgestuft werden und
  nicht austreten. Machen Sie zuerst jemand anderen zum Admin.

### Per Login-Regel

Eine Login-Regel legt fest, wer mit dem Hochschul-Login Veranstaltungen für
die Einrichtung anlegen darf, ohne dass jede Person einzeln Mitglied werden
muss. Alle Mitglieder sehen die Regeln; nur Admins fügen sie hinzu oder
entfernen sie.

Admins legen eine Regel mit **Regel hinzufügen** an. Bei **Art der Regel**
wählen Sie zwischen **Login-Merkmal** und **Alle Uni-Konten**. Ein
Login-Merkmal hat einen oder mehrere Werte:

- **Merkmal** ist das Attribut, das der Identity Provider beim Login
  übermittelt. Das Feld ist mit dem Gruppen-Attribut vorbelegt; die genauen
  Namen und Werte kennt das Rechenzentrum.
- **Werte** sind die erlaubten Ausprägungen. Trifft einer davon zu, gilt die
  Regel. Mehrere Werte trennen Sie durch Komma oder Zeilenumbruch. Werte werden
  exakt verglichen, auch in Groß- und Kleinschreibung.

Die Liste zeigt die Regeln so an: „Gruppen: virtUOS“ oder
„eduPersonAffiliation: employee oder faculty“.

**Alle Uni-Konten** erlaubt es allen Konten der Hochschule. ticketBAR fragt
dabei ausdrücklich nach.

!!! note "Eine Regel erlaubt nur das Anlegen"
    Wer nur über eine Regel Veranstaltungen anlegen darf, wird dadurch kein
    Mitglied, sieht die Seite Mitglieder nicht und kann keine weiteren
    Personen hinzufügen.

Ohne Regel dürfen nur die Mitglieder der Einrichtung Veranstaltungen anlegen.
Wird eine Regel entfernt, kann, wer nur diese Regel erfüllt, keine neuen
Veranstaltungen für diese Einrichtung mehr anlegen; bestehende Veranstaltungen
und Teams bleiben unverändert.
