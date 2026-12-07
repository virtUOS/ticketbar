# Vorschau des Anmeldeformulars

Stand: 2026-12-07 · Anlass: manuelle Review

## Warum

Wer Fragen für die Anmeldung anlegt, sieht nicht, wie das Formular für Teilnehmende
aussieht. Das öffentliche Formular gibt es nur bei veröffentlichten Veranstaltungen; für
Entwürfe antwortet die öffentliche API mit 404.

## Ziele

1. **Knopf „Anmeldeformular ansehen“** im Reiter „Fragen“ (neben „Neue Frage“) und in der
   Übersicht (Karte „Einbinden“, für alle Status). Er öffnet die Vorschau in einem neuen Tab
   (Hinweis „öffnet in einem neuen Tab“ für Screenreader wie beim vorhandenen
   „Vorschau öffnen“).
2. **Vorschau-Schlüssel.** `GET /api/manage/events/<id>/preview-token/` liefert
   `{"token": "..."}`: mit `django.core.signing` signiert (Salt
   `ticketbar.form-preview`), enthält die Veranstaltungs-ID, gültig **1 Stunde**. Recht:
   wer die Veranstaltung in der Verwaltung sehen darf (gleiche Prüfung wie das Lesen der
   Veranstaltung). Ein GET ändert nichts.
3. **Öffentliche Vorschau-Daten.** `GET /api/public/preview/<token>/` liefert dasselbe wie
   `GET /api/public/events/<slug>/` (`public_event`), auch für Entwürfe, pausierte und
   beendete Veranstaltungen, plus `"preview": true`. Abgelaufener oder falscher Schlüssel
   → 404 mit Code `preview_expired` bzw. dem üblichen `not_found`. Gleiche Drosselung wie
   die übrigen öffentlichen Lesezugriffe.
4. **Öffentliche Seite `/vorschau/:token`** im öffentlichen Bundle:
   - zeigt die Veranstaltungsseite wie `/e/:slug` (Titel, Termin, Ort, Beschreibung),
     und das Anmeldeformular **immer**, auch wenn die Anmeldung noch nicht offen, voll
     oder geschlossen wäre;
   - oben ein deutliches Band „Vorschau – so sieht das Anmeldeformular aus. Anmelden ist
     hier nicht möglich.“;
   - Absenden schickt nichts: der Knopf ist gesperrt, mit Hinweis
     „In der Vorschau nicht möglich“; die Prüfung der Pflichtfelder darf laufen;
   - keine Reiter zu Programm und Hinweisseiten (die gäbe es für Entwürfe nicht);
     Sprachwechsel funktioniert;
   - abgelaufener Schlüssel: „Die Vorschau ist abgelaufen. Öffnen Sie sie in der
     Verwaltung neu.“;
   - `noindex` für Suchmaschinen.
5. **Anleitung** (`website/anleitung/fragen.md`): ein Absatz zur Vorschau.

## Nicht-Ziele

- Keine Live-Vorschau ungespeicherter Änderungen (Fragen werden einzeln gespeichert).
- Keine Vorschau im Embed, keine Vorschau von „Meine Anmeldung“ oder Mails.
- Keine dauerhaften Vorschau-Links zum Weitergeben.

## Ansätze

- **A (gewählt): Vorschau-Link** auf die echte öffentliche Seite mit kurzlebigem,
  signiertem Schlüssel: zeigt genau, was Teilnehmende sehen.
- B: öffentliches Formular im Reiter „Fragen“ einbetten: live, aber die Verwaltung müsste
  die öffentlichen Daten nachbauen; Stil und Sprache passen nicht.
- C: Nur-Lese-Liste der Fragen: zeigt das Formular nicht wirklich.

## Randbedingungen

- Öffentliches Bundle: Import-Grenze, Budget 120 KiB gzip, `credentials: "omit"`.
- Ein GET ändert nie Zustand.
- Teilnehmerdaten fließen nicht in die Vorschau (sie zeigt nur Veranstaltungsdaten).

## Dem Bauenden überlassen

Wie `EventPage` den Vorschau-Modus bekommt (Prop oder eigener Wrapper), solange die
echte Seite unverändert bleibt; genaue Gestaltung des Bands.
