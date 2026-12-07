---
title: Zugang und Rollen
description: Wer sich bei ticketBAR anmeldet, welche Rollen es gibt und wie Einladungen funktionieren.
---

# Zugang und Rollen

**Teilnehmende brauchen kein Konto.** Sie melden sich über das öffentliche
Formular an; alles Weitere läuft über ihren persönlichen Link „Meine
Anmeldung“ (siehe [Anmelden](anmelden.md)).

Die Verwaltungsoberfläche ist nur für Veranstaltungsteams. Sie melden sich dort mit
Ihrem Hochschulkonto an (Single Sign-on über den Identity Provider Ihrer
Einrichtung): auf der Startseite von ticketBAR **Anmelden** wählen. Danach
landen Sie unter **Veranstaltungen**.

## Die Rollen

Systemadmin
:   Mitglied der Admin-Gruppe im Identity Provider. Legt Einrichtungen an,
    benennt deren Admins und pflegt die Fragenvorlagen. Sieht im Menü
    zusätzlich **Admin** und **Fragenvorlagen**
    ([Systemverwaltung](systemverwaltung.md)).

Mitglied einer Einrichtung
:   Eine Einrichtung ist z. B. ein Institut, ein Projekt oder eine
    Stabsstelle. Die Mitglieder haben eine von zwei Stufen:

    - **Admin:** pflegt Orte, Mitglieder und Login-Regeln, ändert Stufen
      und sieht alle Veranstaltungen der Einrichtung. Admins können
      Veranstaltungen sperren, entsperren und löschen.
    - **Mitglied:** legt Veranstaltungen an und sieht die Veranstaltungen, in
      deren Team es ist. Darf weitere Personen hinzufügen oder einladen, aber
      nur als Mitglied.

    Admins sehen im Menü **Verwaltung**, alle anderen Mitglieder **Meine
    Einrichtungen** ([Einrichtung](einrichtung.md)).

Login-Regel
:   Ein Admin kann Regeln festlegen, die auf Merkmalen des Hochschul-Logins
    beruhen, z. B. „Gruppen: virtUOS“ oder „eduPersonAffiliation: employee
    oder faculty“, oder **Alle Uni-Konten**. Wer eine Regel erfüllt, darf für
    die Einrichtung Veranstaltungen anlegen, auch ohne Mitglied zu sein. Mehr
    gibt eine Regel nicht: Die Person wird kein Mitglied, sieht die Seite
    Mitglieder nicht und kann niemanden hinzufügen
    ([Einrichtung](einrichtung.md#per-login-regel)).

Team einer Veranstaltung
:   Wer eine Veranstaltung anlegt, ist in ihrem Team. Weitere Personen kommen
    über den Reiter **Team** (**Einrichten › Team**) dazu ([Team](team.md)). Alle im Team haben
    dieselben Rechte an der Veranstaltung: Inhalte, Kontingente, Fragen,
    Teilnehmende, Mitteilungen. Die Admins der Einrichtung können jede
    ihrer Veranstaltungen verwalten, auch ohne im Team zu sein.

!!! note "Teilnehmen gibt keine Rechte"
    Wer sich zu einer Veranstaltung anmeldet, bekommt dadurch keinerlei Rechte
    in der Verwaltung. Rechte entstehen nur über Mitgliedschaft,
    Login-Regel oder Team.

## Einladung annehmen

Einladungen in ein Team oder in eine Einrichtung kommen per Mail mit dem Knopf
**Einladung annehmen**. Der Link ist 14 Tage gültig.

1. Den Link aus der Mail öffnen.
2. Falls nötig **Mit Uni-Konto anmelden**.
3. Auf der Seite **Einladung** noch einmal **Einladung annehmen** wählen.
   Erst dieser Klick nimmt die Einladung an.
4. Danach führt **Zur Veranstaltung** bzw. **Zur Einrichtung** direkt dorthin.

Ist der Link abgelaufen oder schon benutzt, sagt die Seite das. Bitten Sie dann
die einladende Person um eine neue Einladung.

## Keine Berechtigung?

Öffnen Sie eine Seite, für die Ihnen die Rolle fehlt, zeigt ticketBAR **Keine
Berechtigung**. Wenden Sie sich dann an die Admins der Einrichtung.
