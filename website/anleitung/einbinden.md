---
title: Einbinden in die eigene Website
description: Das Anmeldeformular einer Veranstaltung oder die Liste aller Veranstaltungen einer Einrichtung per iframe in die eigene Website einbinden, z. B. in TYPO3.
---

# Einbinden in die eigene Website

Das Anmeldeformular einer Veranstaltung — oder eine Liste aller kommenden
Veranstaltungen einer Einrichtung — lässt sich direkt in die Website Ihrer
Einrichtung einbinden. Teilnehmende melden sich dann dort an, ohne die Seite
zu verlassen.

## Den Code holen

Im Veranstaltungseditor, Reiter **Einrichten › Übersicht**, steht unten die Karte
**Einbinden**:

1. Wählen, was erscheinen soll: **Diese Veranstaltung** oder **Alle
   Veranstaltungen von …** (der Einrichtung).
2. Die **Sprache der eingebetteten Seite** wählen.
3. **Code kopieren**.
4. In der Website den Code als HTML-Element einfügen, in TYPO3 als
   „Reiner HTML-Code“.

Auch einzelne öffentliche [Hinweisseiten](seiten.md) lassen sich einbetten: Die
Karte bietet dafür je veröffentlichter Seite einen eigenen Code.

Ebenso bietet die Karte einen Code **Programm**. Er zeigt das Programm der
Veranstaltung mit Tagen und Trackfilter, sobald es veröffentlicht ist: auf
breiten Seiten als Raster, in schmalen Rahmen als Liste
([Programm planen](programm.md)). Vorher erscheint der Hinweis, dass das
Programm noch nicht veröffentlicht ist. Im Code steht `view=program`.

**Vorschau öffnen** zeigt die eingebettete Ansicht in einem neuen Tab. Sie ist
erst nach dem Veröffentlichen sichtbar. **Anmeldeformular ansehen** zeigt dagegen
das Formular in jedem Status, auch vor dem Veröffentlichen ([Fragen](fragen.md)).

Der Code besteht aus einem `iframe` und einem kleinen Skript, das die Höhe an
den Inhalt anpasst. Er sieht etwa so aus:

```html
<iframe src="https://anmeldung.example.org/embed?event=design-thinking&lang=de"
        title="Anmeldung: Design Thinking für den Einstieg"
        style="width:100%;border:0;min-height:640px" loading="lazy"></iframe>
<script src="https://anmeldung.example.org/embed-resizer.js" async></script>
```

## Gut zu wissen

- **Liste aller Veranstaltungen:** Ein Klick öffnet die Veranstaltung im
  selben Rahmen, mit **Zurück zu allen Veranstaltungen**. Die Liste zeigt je
  Veranstaltung „Anmeldung möglich“, „Warteliste“, „Ausgebucht“ oder
  „Anmeldung beendet“. Veranstaltungen, bei denen **In Listen zeigen** in den
  [Einstellungen](einstellungen.md#sichtbarkeit) ausgeschaltet ist, fehlen in
  dieser Liste; ihr eigener Einbettungscode funktioniert weiterhin.
- **Sprache:** `lang=de` oder `lang=en`. Ohne Angabe nimmt die Seite die
  Sprache des Browsers. Binden Sie auf der englischen Seite der Website den
  englischen Code ein und übersetzen Sie dort auch den `title`.
- **Barrierefreiheit:** Der `title` des `iframe` ist Pflicht; Screenreader
  lesen ihn als Namen des Bereichs vor.
- **Mehrere Rahmen auf einer Seite** brauchen das Skript nur einmal.
- **Design:** Die eingebettete Ansicht ist immer hell, unabhängig vom
  Farbschema des Geräts.
- Seiten, die aus Mails heraus geöffnet werden, etwa „Meine Anmeldung“, laufen
  nie im Rahmen, sondern direkt auf ticketBAR.

!!! warning "Der Betrieb muss die Website freigeben"
    Aus Sicherheitsgründen darf ticketBAR nur auf Websites erscheinen, die der
    Betrieb ausdrücklich freigegeben hat (Einstellung
    `TICKETBAR_FRAME_ANCESTORS`). Ohne Freigabe blockiert der Browser den
    Rahmen. Denken Sie auch an Test- und Vorschausysteme Ihrer Website.

Die ausführliche Anleitung für die Web-Redaktion und den Betrieb — mit
`sandbox`-Attribut, Content-Security-Policy und einer Checkliste — steht im
Repository: [docs/embedding.md](https://github.com/virtUOS/ticketbar/blob/main/docs/embedding.md).
