# Mitglieder und Login-Regeln auf einer Seite

Stand: 2026-12-07 · Anlass: zweite Runde der manuellen Review (Usability)

## Warum

Unter Verwaltung stehen „Gruppen“ und „Mitglieder“ getrennt nebeneinander. „Gruppen“
erklärt sich nicht. Fachlich heißen beide Seiten „wer darf hier Veranstaltungen anlegen“:
Mitglieder sind einzelne Personen, die Gruppen eine Regel für viele. Die Ausleihbar löst
das mit Personen plus einer Regel auf ein Login-Merkmal. ticketBAR soll sich genauso
anfühlen. Die Redaktion darf heute nichts, was ein Mitglied nicht darf, und muss trotzdem
erklärt werden.

## Ziele

1. **Eine Seite „Mitglieder“** mit zwei Abschnitten:
   - **Personen**: wie heute (hinzufügen, per E-Mail einladen, Stufe ändern, entfernen,
     offene Einladungen).
   - **Per Login-Regel**: eine Liste der Regeln, die das Anlegen von Veranstaltungen
     erlauben. Alle Mitglieder sehen die Liste. Nur Admins legen Regeln an und
     entfernen sie.

   Der Reiter „Gruppen“ und die Seite `einrichtung/:org/gruppen` entfallen; die Adresse
   leitet auf `…/mitglieder` um. Der Link auf der Startseite der Verwaltung entfällt.
2. **Eine Regel ist entweder „Alle Uni-Konten“ oder Merkmal plus Werte**, wie in der
   Ausleihbar. Ein Beispiel: „`eduPersonAffiliation` ist `employee` oder `faculty`“.
   - Das Merkmal ist frei wählbar und mit dem Gruppen-Merkmal des Logins vorbelegt
     (`OIDC_GROUPS_CLAIM`, heute `groups`).
   - Eine Regel trifft zu, wenn das Merkmal in den gespeicherten Login-Angaben
     (`user.claims`) einen der Werte enthält. Das Merkmal darf dort als Text oder als
     Liste stehen. Werte werden exakt verglichen.
   - Beim Gruppen-Merkmal gilt weiter die heutige Normalisierung (Leerzeichen und
     führende oder schließende `/` entfernt), auf beiden Seiten.
   - „Alle Uni-Konten“ ist eine eigene Wahl, nicht `*`. Vor dem Speichern kommt eine
     Rückfrage, wie heute bei `*`.
   - Doppelte Regeln (gleiches Merkmal, gleiche Wertemenge, oder zweimal „Alle
     Uni-Konten“) werden mit `duplicate` abgelehnt. Eine Regel ohne Werte gibt es nicht
     (`required`).
   - Die Liste zeigt eine Regel lesbar, etwa „Gruppen ist virtUOS“, „eduPersonAffiliation
     ist employee oder faculty“, „Alle Uni-Konten“ (mit Warn-Badge).
3. **Eine Regel gibt nur das Recht, Veranstaltungen anzulegen**, wie die heutige
   Gruppenfreigabe. Sie macht niemanden zum Mitglied, Admin oder zur Redaktion. Wer nur
   über eine Regel Zugang hat, sieht die Seite Mitglieder nicht und nimmt niemanden auf.
   Grund: bei „Alle Uni-Konten“ könnte sonst jedes Uni-Konto Externe einladen.
   Weiterhin nur für Uni-Konten (`subject` gesetzt). Systemadmins dürfen ohnehin alles.
4. **Übernahme**: Eine Migration macht aus jeder Gruppenfreigabe eine Regel. `*` wird zu
   „Alle Uni-Konten“, jede andere Gruppe zu „Gruppen-Merkmal ist `<gruppe>`“. Das
   Gruppen-Merkmal ist der Wert von `OIDC_GROUPS_CLAIM` zur Zeit der Migration. Wer heute
   anlegen darf, darf es danach auch.
5. **Redaktion ausblenden**: Bestehende Mitgliedschaften und offene Einladungen mit
   `editor` werden per Migration zu `member`. Oberfläche und API bieten nur noch
   Mitglied und Admin an; `editor` wird beim Anlegen, Einladen und Ändern abgelehnt.
   Der Wert bleibt im Modell für die spätere Funktion für Abonnierende. Alle Texte, die
   die Redaktion nennen, werden angepasst (Seite Mitglieder, Einladungsmail,
   Anleitung).
6. **Anleitung**: `website/anleitung/` (einrichtung.md, zugang.md, index.md) beschreibt Personen
   und Login-Regeln statt Gruppenfreigaben und Redaktion. `website/installation.md`
   nennt die Claims, die für Regeln gebraucht werden.

## Nicht-Ziele

- Keine benannten Gruppen mit eigener Mitgliederliste (wie die Zugangsgruppen der
  Ausleihbar).
- Keine Regel, die Admin oder Redaktion vergibt.
- Kein Bearbeiten einer Regel: Entfernen und neu anlegen reicht.
- Keine Vorschau „wer trifft diese Regel“.

## Ansätze

- **Merkmal plus Werte (gewählt)**: so gebaut wie in der Ausleihbar, deckt auch
  „alle Beschäftigten“ ab.
- Nur Gruppen: einfacher, aber nur das Gruppen-Merkmal.
- Benannte Gruppen mit Personen und Regel, Einrichtungen zugeordnet: bei ein oder zwei
  Einrichtungen ein Umweg.

## Dem Bauenden überlassen

- Ob das Modell `GroupGrant` umgebaut oder durch ein neues Modell (`LoginRule`) ersetzt
  wird, und wie „Alle Uni-Konten“ gespeichert wird.
- Ob die Regelprüfung in `creatable_organizers` in der Datenbank (jsonb) oder in Python
  erfolgt. Sie muss aber für Text und Liste gleich entscheiden und ohne N+1-Abfragen
  auskommen.
- Die genaue Form der API unter `/api/manage/organizers/<slug>/rules/` (oder Umbau von
  `…/grants/`), solange Fehler die Codes aus `manage/errors.py` nutzen.
- Die genaue Gestaltung des Abschnitts im Rahmen der vorhandenen Bausteine.
