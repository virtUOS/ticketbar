# ticketBAR – Übersetzungsvorschläge (kurzes Design)

Stand: 2026-11-27, freigegeben.

**Warum:** Die zweisprachigen Formulare (`TranslatableField`) bieten einen
maschinellen Übersetzungsvorschlag an, ticketBAR hat ihn aber nie angeschlossen.
Für Fragenvorlagen fehlt zudem der Vorschlag für Antwortoptionen.

**Ansatz (einziger sinnvoller):** wie orientierBAR mit den vorhandenen Paketen
(`basicbar-integrations` 0.2.2 `TranslateView`, `@basicbar/ui` 0.7.0
`TranslationFormProvider`), ohne Versions-Bump. Verworfen: eigener
Übersetzungsdienst (doppelt) oder Aufruf des Anbieters aus dem Browser
(Schlüssel und Datenabfluss).

**Entwurf**
- `POST /api/translate/` (`manage/views/translate.py`): Unterklasse der
  `TranslateView`; nur Konten mit Verwaltungsrolle (`has_any_management_role`);
  Text max. 5000 Zeichen (`MAX_TRANSLATE_LENGTH` des UI-Pakets), sonst 400;
  Drosselung je Konto `TICKETBAR_THROTTLE_TRANSLATE` (Vorgabe „300/hour“);
  ohne Anbieter 503 (vom Paket).
- Frontend (nur Verwaltung, nicht `src/public/`): `translate`-Funktion in
  `api/manage.ts`, `TranslationFormProvider` um die App; Einschalten weiter über
  `content_translation_enabled` aus `whoami`.
- Optionseditor (`components/QuestionFields.tsx`): Knopf „Vorschlag
  übersetzen“ füllt nur leere englische Optionen; nur sichtbar, wenn
  Übersetzung eingeschaltet ist.

**Nicht-Ziele:** kein Anbieterwechsel, keine Übersetzung im öffentlichen Bereich,
kein automatisches Übernehmen ohne Speichern durch die Person.
