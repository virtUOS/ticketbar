# ticketBAR Teilplan 2 Einreichung und Auswahl – Nachlese

Stand: 2026-12-04. Branch `feature/einreichungen`, nicht gemergt, nicht gepusht.

## Was gebaut wurde

- **Modelle** in `program`: `Track` und `Item` (Session oder Pause) mit `Contributor`.
  Die Veranstaltung bekommt Einstellungen zum Einreichen: Schalter, Fenster, Dauern,
  Limit und Hinweistext.
- **Einreichen unter „Meine Anmeldung“** mit Titel, Kurzfassung, Dauer, Track, eigener
  Einrichtung und bis zu zehn weiteren Beitragenden. Dazu gehört ein
  Einwilligungshäkchen. Teilnehmende können Beiträge bearbeiten und zurückziehen.
  Einreichen dürfen bestätigte Anmeldungen und Anmeldungen auf der Warteliste.
- **Mails:** „Beitrag eingegangen“ sowie „angenommen“ und „nicht angenommen“, jeweils
  mit optionaler Notiz des Teams. Abgesagte und abgelehnte Anmeldungen bekommen
  keine Mail.
- **Verwaltung:**
  - Reiter „Beiträge“ mit Filter, Detaildialog, Annehmen, Ablehnen und Zurücksetzen.
  - „Entscheidungen mitteilen (n)“ verschickt die Mails, mit zweisprachiger Notiz
    und Rückfall auf die andere Sprache.
  - Sessions des Teams, Tracks mit Farben und CSV-Export.
- **Einstellungskarte „Beiträge einreichen“.** Beim Kopieren einer Veranstaltung
  werden Einstellungen und Tracks mitkopiert, Beiträge nicht.
- **Datenlöschung:**
  - Nicht angenommene Beiträge werden gelöscht.
  - Notizen und Verknüpfungen zu Anmeldungen werden geleert.
  - Angenommene Beiträge bleiben mit Namen und Einrichtungen erhalten.
- **Doku:** Kapitel `website/anleitung/beitraege.md`, Abschnitt in
  `meine-anmeldung.md` und ein Absatz in der Datenschutzerklärung (de/en).

## Entscheidungen während der Umsetzung

1. **`can_withdraw`:** Beiträge tragen neben `can_edit` auch `can_withdraw`.
2. **Sprache:** Titel und Kurzfassung stehen in der Spalte der Anmeldesprache.
   Teilnehmende sehen beim Bearbeiten genau diese Spalte.
3. **Zurückziehen bei gesperrten Veranstaltungen:** Das geht auch bei gesperrten
   Veranstaltungen und Entwürfen, solange die Anmeldung aktiv ist.
4. **Fehler zu Beitragenden:** Der Server meldet sie gesammelt unter `contributors`.
   Die Vorprüfung im Browser markiert die einzelnen Zeilen.
5. **Prüfung beim Ändern einer Veranstaltung:** Der PATCH prüft gegen die
   gespeicherten Werte. Das behebt nebenbei einen alten Fehler bei der Frist zur
   Anwesenheitsbestätigung.
6. **Art eines Beitrags:** Das Team kann sie nicht ändern. Ein PATCH auf `kind` ergibt
   400.
7. **Einwilligung:** Sie muss bei jedem Bearbeiten neu gegeben werden.
8. **Unbekanntgegebene Entscheidungen:** Bis „Entscheidungen mitteilen“ sehen
   Teilnehmende ihren Beitrag als „Eingereicht“, aber ohne Bearbeiten und
   Zurückziehen.
9. **Sperrreihenfolge:** Überall gilt Veranstaltung, dann Anmeldung, dann Beitrag.
   Ein PATCH des Teams speichert nur die geänderten Felder, damit er keine Entscheidung
   überschreibt.
10. **Einreichende Person:** Sie wird über die Verknüpfung zur Anmeldung erkannt
    (`own`), nicht über die Position in der Liste.
11. **Datenschutzabsatz:** Die Spezifikation verlangt ihn, im Plan fehlte er. Er kam
    mit Aufgabe 10.

## Offen / bewusst gelassen

- **Wartezeit zwischen Entscheiden und Mitteilen:** In dieser Zeit können Teilnehmende
  nicht zurückziehen. Ein Versuch von einer veralteten Seite ergibt `not_editable`.
- **Begrenzungen auf Teamseite:** höchstens 50 Beitragende, Dauer 1–600 Minuten. Beides
  ist nicht dokumentiert.
- **`update_submission`:** Es speichert noch das ganze Objekt. Das ist sicher, weil es
  unter Sperre läuft.
- **Kleinere Punkte ohne Auswirkung:**
  - Labels ohne `gettext_lazy`;
  - fehlende HTTP-Tests für `not_eligible`;
  - Schlüssel neuer Zeilen über `Date.now`.
- **Die Bundle-Prüfung baut nicht selbst.** Vor `npm run check:bundle` muss
  `npm run build` laufen. Die Größenangabe im Commit von Aufgabe 9 (94078 B) ist
  deshalb veraltet. Richtig sind etwa 98 KB.

## Prüfungen

- **Backend:** 926 Tests, ruff, `makemigrations --check`.
- **Frontend:** vitest 442 Tests, `tsc -b`, `check:dialogs`.
- **Bundle:** 98161 B gzip bei 122880 B Budget.
- **Website:** `mkdocs --strict`.
- **Prüfablauf:**
  - Jede Aufgabe wurde einzeln geprüft. Korrekturrunden brauchten:
    - Aufgabe 6: 500 bei unhashbarer Eingabe, Export nicht übersetzt;
    - Aufgabe 8: Verknüpfung der Beitragenden ging verloren;
    - Aufgabe 10: Datenschutztext versprach ein Programm, das es noch nicht gibt.
  - Die Gesamtprüfung fand drei wichtige Punkte:
    - sichtbare stille Entscheidungen;
    - verlorene Aktualisierung beim PATCH;
    - rohe Codes im Verlauf.
  - Dazu kamen acht kleinere. Alle sind behoben und nachgeprüft.
- **Sichtprüfung:**
  - Die öffentliche Seite wurde im Browser durchgespielt: Einreichen, Bearbeiten,
    Zurückziehen, Limit und die Mails in Mailpit.
  - Die Verwaltung wurde nicht im Browser geprüft, weil dafür eine Anmeldung über
    Keycloak nötig ist.
