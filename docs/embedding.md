# ticketBAR auf einer TYPO3-Seite einbinden

Diese Anleitung richtet sich an die TYPO3-Redaktion. Das Anmeldeformular (oder eine
Liste kommender Veranstaltungen) wird als `iframe` eingebunden; ein kleines Skript
passt dessen Höhe an den Inhalt an. `<host>` steht für die Adresse der
ticketBAR-Installation.

## Der Einbettungscode

Den fertigen Code für Ihre Veranstaltung finden Sie im Veranstaltungseditor,
Reiter „Übersicht“, Karte „Einbinden“ (mit Kopieren-Knopf und Sprachwahl). Fügen Sie ihn
in TYPO3 als HTML-Element („Reiner HTML-Code“) ein.

Eine Veranstaltung:

```html
<iframe src="https://<host>/embed?event=<kennung>&lang=de" title="Anmeldung: <Titel>"
        style="width:100%;border:0;min-height:640px" loading="lazy"></iframe>
<script src="https://<host>/embed-resizer.js" async></script>
```

Alle kommenden Veranstaltungen eines Veranstalters (ein Klick öffnet die Veranstaltung
im selben `iframe`, mit Link zurück zur Liste):

```html
<iframe src="https://<host>/embed?organizer=<kennung>&lang=de" title="Veranstaltungen: <Name>"
        style="width:100%;border:0;min-height:640px" loading="lazy"></iframe>
<script src="https://<host>/embed-resizer.js" async></script>
```

- **`lang=de` bzw. `lang=en`** legt die Sprache fest. Ohne Angabe nimmt die Seite die
  Browsersprache (Deutsch, wenn keine passt).
- **`title`** ist für die Barrierefreiheit Pflicht: Screenreader lesen ihn als Name des
  eingebetteten Bereichs vor. Übersetzen Sie ihn auf der englischen Seite.
- **Das Skript** `embed-resizer.js` passt die Höhe des `iframe` an den Inhalt an und
  scrollt nach dem Absenden zum Ergebnis. Es reagiert nur auf Nachrichten von `<host>` und
  nur vom eigenen `iframe`. Pro Seite genügt ein Skript-Tag, auch bei mehreren `iframe`s.
- **Ohne das Skript** bleibt es bei der festen Höhe aus `min-height:640px`; der Inhalt
  scrollt dann im `iframe`.
- Das Embed ist immer hell gestaltet, unabhängig vom Farbschema des Geräts.
- `/embed` ohne Parameter zeigt nur einen Hinweis auf den Einbettungscode.
- **Vorschau:** `https://<host>/e/<kennung>` zeigt dieselbe Veranstaltung als eigene Seite.

## Was der Betrieb freigeben muss

Der Server erlaubt das Einbetten nur für Websites, die in `.env` unter
`TICKETBAR_FRAME_ANCESTORS` stehen (leerzeichengetrennt, mit Schema, ohne Pfad):

```
TICKETBAR_FRAME_ANCESTORS=https://www.uni-osnabrueck.de
```

Tragen Sie jede Origin ein, auf der das `iframe` erscheinen soll, auch Test- und
Staging-Systeme von TYPO3. Für nicht eingetragene Seiten blockiert der Browser das
`iframe` (Content-Security-Policy `frame-ancestors`). Nach einer Änderung muss der
Caddy-Container neu erstellt werden (siehe `docs/deployment.md`). Nur `/embed` ist
einbettbar, alle anderen Seiten nicht.

Hat die TYPO3-Seite selbst eine Content-Security-Policy, muss sie `frame-src https://<host>`
und `script-src https://<host>` erlauben, sonst blockiert der Browser `iframe` und Skript.

## `sandbox`

Gibt die TYPO3-Seite dem `iframe` ein `sandbox`-Attribut, braucht das Embed:

```
sandbox="allow-scripts allow-same-origin allow-forms allow-popups allow-popups-to-escape-sandbox"
```

`allow-forms` für das Anmeldeformular, `allow-popups` (und `allow-popups-to-escape-sandbox`),
damit Datenschutz, Barrierefreiheit und Karte in einem neuen Tab ohne Sandbox öffnen.
Ohne `sandbox`-Attribut ist nichts zu tun.

## Vor dem Einbinden prüfen

1. `https://<host>/embed?event=<kennung>&lang=de` öffnet sich direkt im Browser.
2. `https://<host>/embed-resizer.js` liefert das Skript.
3. Die TYPO3-Origin steht in `TICKETBAR_FRAME_ANCESTORS`.
4. Die Veranstaltung ist veröffentlicht (sonst zeigt das Embed „nicht gefunden“).
