# Editor-Navigation, schlanker Anlegen-Dialog, Dauer in Stunden und Minuten

Stand: 2026-12-07 · Anlass: erste Runde der manuellen Review (Usability)

## Warum

Der Editor hat zehn gleichrangige Reiter; man findet sich schwer zurecht. Der
Assistent zum Anlegen fragt vier Dinge ab und sagt bei zweien gleich, dass man
sie später ändern kann – das irritiert mehr, als es hilft. Die Dauer ist eine
Liste mit 48 Einträgen. Das Datum im Kopf des Editors geht unter.

## Ziele

1. **Zwei Menüebenen im Editor.** Oben drei Bereiche, darunter die Reiter des
   gewählten Bereichs:

   | Bereich | Reiter (in dieser Reihenfolge) |
   |---|---|
   | **Einrichten** | Übersicht, Kontingente & Codes, Fragen, Team, Einstellungen |
   | **Informieren** | Seiten, Mitteilungen |
   | **Durchführen** | Teilnehmende, Beiträge, Programm |

   - Die Adressen der Reiter bleiben unverändert; der aktive Bereich ergibt sich
     aus der Adresse (auch für Unterseiten wie `teilnehmende/:rid`,
     `mitteilungen/:mid`).
   - Ein Klick auf einen Bereich öffnet dessen ersten Reiter.
   - Barrierefreiheit: beide Ebenen sind `nav` mit eigenem Namen, der aktive
     Eintrag trägt `aria-current="page"`.
2. **Zuletzt geöffneten Reiter merken.** Pro Veranstaltung im Browser
   (`localStorage`, Schlüssel je Veranstaltungs-ID). Wer eine Veranstaltung aus der
   Liste (oder einem anderen Link der Verwaltung) öffnet, landet auf dem gemerkten
   Reiter, sonst in der Übersicht. Ein Klick auf „Übersicht“ im Editor bleibt die
   Übersicht (keine Umleitung).
   Fehlender oder gesperrter Speicher ändert nichts außer dem Merken.
   Gemerkt wird nur der Reiter, nicht Unterseiten.
3. **Schlanker Anlegen-Dialog.** **Neue Veranstaltung** in der Liste klappt
   direkt darunter ein kleines Feld auf: **Veranstalter** (nur bei mehr als
   einem), **Titel**, **Anlegen** und **Abbrechen**. Anlegen erzeugt den Entwurf
   und öffnet ihn unter Einrichten › Übersicht. Die Seite
   `/veranstaltungen/neu` entfällt; die Adresse leitet auf die Liste um.
   Keine Hinweise auf „später“.
4. **„Datum offen“.** Ein Entwurf darf ohne Tage existieren.
   - Server: `starts_at`/`ends_at` werden nullbar. Anlegen ohne `days` ist
     erlaubt. Hat eine Veranstaltung einmal Tage, bleibt es bei mindestens einem
     Tag (wie heute).
   - Veröffentlichen ohne Termin scheitert mit `not_publishable`,
     `fields: {"days": ["required"]}`; die Oberfläche nennt „Datum und Uhrzeit“
     in der Liste des Fehlenden.
   - Überall, wo ein Entwurf ohne Termin erscheinen kann (Verwaltungsliste,
     Kopf des Editors, Übersicht, Kopieren, Programm, Einladungen ans Team),
     darf nichts abstürzen. Die Liste zeigt „Datum offen“; Entwürfe ohne Termin
     stehen am Ende der Liste.
   - Die Übersicht zeigt bei fehlendem Termin ein leeres Tage-Feld mit
     **Tag hinzufügen**.
5. **Dauer als Stunden und Minuten.** Im Tage-Feld (Anlegen gibt es dort nicht
   mehr, also in der Übersicht) zwei Auswahlfelder: **Stunden** 0–12,
   **Minuten** in Schritten von `step_minutes` (heute 15). Zulässig bleibt
   `step_minutes` bis `max_duration_minutes`; unzulässige Kombinationen
   (0:00, mehr als 12:00) sind nicht wählbar. Ein Altwert außerhalb des Rasters
   bleibt wie heute als „(bisher)“ sichtbar. „bis 14:30“ bleibt.
6. **Datum im Kopf auffälliger.** Direkt unter dem Titel, größer und in
   dunkler Schrift; Status und Veranstalter kleiner daneben. Ohne Termin steht
   dort „Datum offen“.

## Nicht-Ziele

- Keine Änderung der Rechte, keine neuen Reiter, keine Umbenennung der Reiter.
- Reiter ein- oder ausblenden (etwa Beiträge ohne Einreichungen) bleibt, wie es ist.
- Keine Speicherung des gemerkten Reiters auf dem Server.

## Ansätze

- Menü: zwei Zeilen Reiter (gewählt) gegenüber einer Seitenleiste mit
  Überschriften (zu viel Platz auf breiten, zu lang auf schmalen Schirmen) oder
  einem Aufklappmenü pro Bereich (versteckt die Reiter).
- Datum: „Datum offen“ (gewählt) gegenüber einem automatisch gesetzten
  Platzhalter-Termin (schnell, aber ein Termin, den niemand gewählt hat).
- Anlegen: aufklappendes Feld unter dem Knopf (gewählt) gegenüber Dialog;
  der Nutzer wollte es „unter dem Button“.

## Dem Bauenden überlassen

Genaue Tailwind-Gestaltung im Rahmen des Presets; Schlüsselname im Speicher;
ob „Datum offen“-Prüfungen im Server zentral (Hilfsfunktion) oder je Stelle
erfolgen. Die Anleitung (`website/anleitung/`) wird an die neue Navigation,
den Anlegen-Dialog, „Datum offen“ und die Dauer angepasst.
