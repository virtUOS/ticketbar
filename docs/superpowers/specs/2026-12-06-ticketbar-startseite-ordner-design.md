# Öffentliche Startseite mit Einrichtungen in Ordnern — Design

Stand: 2026-12-06 · Status: Entwurf zur Freigabe

## Absicht

Gäste sollen ohne Login auf der Startseite sehen, welche Einrichtungen gerade
Veranstaltungen anbieten. Die erste Ansicht nennt nur Einrichtungen und die Zahl
ihrer Veranstaltungen. Erst ein Klick zeigt die Veranstaltungen selbst. Damit das
auch für eine ganze Universität übersichtlich bleibt, lassen sich Einrichtungen in
bis zu drei Ebenen von **Ordnern** einsortieren, zum Beispiel:

- Universität Osnabrück (Ordner, Ebene 1)
- → Fachbereich Wirtschaftswissenschaften (Ordner, Ebene 2, optional)
- → → Institut für Wirtschaftsinformatik (Ordner, Ebene 3, optional)
- → → → Projekt Startups und Gründung (Einrichtung, wie heute)

Ordner sind reine Sortierhilfen. Sie haben keine Rechte, keine Mitglieder und
keine Einstellungen außer Name, Kürzel und Oberordner.

Außerdem wird im Logo „ticketBAR“ das „BAR“ in der Akzentfarbe eingefärbt.

## Ziele

- Startseite für Gäste: Anmeldekarte wie bisher, darunter die oberste Ebene
  (Ordner und Einrichtungen ohne Ordner) mit der Zahl der Veranstaltungen.
- Eigene, verlinkbare öffentliche Seite je Ordner und je Einrichtung, mit
  Brotkrumen zurück bis zur Startseite.
- Veranstaltende können eine einzelne Veranstaltung aus allen Listen
  heraushalten (Schalter „In Listen zeigen“, vorab eingeschaltet).
- Die Systemverwaltung pflegt Ordner und ordnet Einrichtungen zu.

## Nicht-Ziele

- Keine Rechte, Rollen oder Vererbung über Ordner. Wer eine Einrichtung
  verwaltet, verwaltet nur diese.
- Keine Einbettung der Ordnerseiten per iframe (später möglich, nicht jetzt).
- Keine Suche, keine Filter nach Datum oder Thema.
- Keine Übersetzung der Ordnernamen. Die Namen der Einrichtungen werden heute
  auch nicht übersetzt.
- Angemeldete Nutzende sehen die Übersicht nicht. Sie landen weiter auf
  „Veranstaltungen“.

## Anti-Ziele

- Eine interne Veranstaltung (zum Beispiel nur mit Einladungscode) erscheint
  ungewollt öffentlich in der Übersicht.
- Die Übersicht zeigt leere Ordner oder Einrichtungen ohne Angebot.
- Die Startseite verliert die gemeinsame Startkarte der -bar-Tools
  (Konvention „Kopfzeile: Anmelden und Kontomenü“ im README von `@basicbar/ui`).

## Ansätze

1. **Eigene Seiten je Ordner** (gewählt). Die Startseite zeigt die oberste
   Ebene. Ordner und Einrichtungen haben je eine öffentliche Seite mit eigener
   Adresse. Vorteil: verlinkbar, zum Beispiel von der Website des Fachbereichs,
   Zurück im Browser funktioniert, die Startseite bleibt klein. Nachteil: zwei
   neue öffentliche Seiten.
2. **Baum zum Aufklappen auf der Startseite.** Nur eine Seite, aber keine
   Adressen zum Verlinken, und die Seite wird lang, sobald mehrere Bereiche
   Ordner nutzen.

Der Mensch hat Ansatz 1 gewählt. Ebenso hat er entschieden: Jede veröffentlichte
Veranstaltung erscheint automatisch, lässt sich aber per Schalter ausblenden.

## Entscheidungen

### Daten

- Neues Modell `OrganizerFolder` in der App `organizers`:
  - `name` (max. 200),
  - `slug` (eindeutig unter den Ordnern; Ordner und Einrichtungen haben getrennte
    Adressräume `/f/` und `/o/`). Die Systemverwaltung tippt das Kürzel wie bei
    Einrichtungen, vorbelegt aus dem Namen. Es bleibt änderbar; das Formular
    warnt, dass bestehende Links dann ins Leere gehen. Keine Weiterleitung alter
    Kürzel. *(Entscheidung von Claude.)*
  - `parent` (Fremdschlüssel auf sich selbst, optional, `PROTECT`).
  - Sortiert nach Name.
- `Organizer.folder`: Fremdschlüssel auf `OrganizerFolder`, optional,
  `PROTECT`. Einrichtungen ohne Ordner stehen auf der obersten Ebene.
- **Höchstens drei Ordnerebenen** (die Einrichtung selbst zählt nicht mit; im
  Beispiel oben sind es drei Ordner plus Einrichtung). Beim Anlegen und Verschieben wird geprüft,
  dass keine Schleife entsteht und die Tiefe des Ordners plus die seiner
  Unterordner drei nicht übersteigt. Fehlercodes kommen in `manage/errors.py`.
- **Löschen nur, wenn leer.** Ein Ordner mit Unterordnern oder Einrichtungen
  lässt sich nicht löschen; das UI nennt den Grund. *(Entscheidung von Claude:
  kein stilles Umhängen.)*
- `Event.listed`: BooleanField, Standard `True`. Beim Kopieren einer
  Veranstaltung wird der Wert übernommen.

### Was gezählt wird

Eine Veranstaltung zählt, wenn sie auch in der Liste der Einrichtung erscheint:

- Sie ist öffentlich, also veröffentlicht oder pausiert und nicht von der
  Systemverwaltung gesperrt (wie `_public_events()`).
- Sie ist noch nicht zu Ende (`ends_at > now`).
- Sie hat `listed = True`.

Auch Veranstaltungen mit „Anmeldung beendet“ oder „Ausgebucht“ zählen mit, denn
die Liste zeigt sie ebenfalls. *(Entscheidung von Claude: Zahl und Liste müssen
übereinstimmen.)*

- Ein Ordner zählt alle Veranstaltungen in seinem ganzen Teilbaum.
- Ordner und Einrichtungen mit 0 werden nicht ausgeliefert.

`listed = False` wirkt auch auf die bestehende Liste „Alle Veranstaltungen von …“
(`/api/public/organizers/<slug>/events/` und deren Einbettung). Der direkte
Link, die Einbettung der einzelnen Veranstaltung, Hinweisseiten und das Programm
bleiben erreichbar.

### Öffentliche API

`GET /api/public/directory/` liefert den ganzen sichtbaren Baum, nur mit Zahlen
und ohne Veranstaltungen:

```json
{
  "folders":    [{"slug": "uos", "name": "Universität Osnabrück", "parent": null, "count": 14}],
  "organizers": [{"slug": "hoi", "name": "House of Innovation", "folder": "uos", "count": 3}]
}
```

- Ein GET, ändert nie Zustand.
- Wenige Abfragen: Zählung je Einrichtung per Aggregat, Summen der Ordner im
  Python-Code. Der Baum ist klein.
- `Cache-Control` wie bei den übrigen öffentlichen Listen.
- Die Veranstaltungen einer Einrichtung kommen weiter aus
  `GET /api/public/organizers/<slug>/events/`. Die Antwort bekommt zusätzlich
  den Pfad der Ordner für die Brotkrumen: `organizer.folders: [{slug, name}, …]`,
  von oben nach unten. Für eine bestehende Einrichtung ohne aktuelle
  Veranstaltung liefert der Endpunkt wie heute 200 mit leerer Liste (und dem
  Pfad); nur eine unbekannte Einrichtung ergibt 404.

### Öffentliche Seiten (Bundle `public.html`)

- `/f/<slug>`: Ordnerseite.
  - Brotkrumen (ticketBAR → Ebene 1 → …) und der Name als Überschrift.
  - Darunter Unterordner und Einrichtungen, jeweils mit Zahl.
  - Datenquelle ist `directory/`.
  - Unbekannter oder leerer Ordner: „Nicht gefunden“ mit Link zur Startseite.
- `/o/<slug>`: Seite der Einrichtung.
  - Brotkrumen, Name und die Veranstaltungsliste wie in der Einbettung
    (Datum, Ort, Status „Anmeldung möglich“ usw.).
  - Ein Klick führt nach `/e/<slug>`.
  - Ist die Liste leer, steht dort ein Hinweis, dass gerade keine
    Veranstaltungen angeboten werden. Die Seite bleibt erreichbar.
  - `OrganizerList` bekommt dafür eine Variante `page`/`embed`; die Einbettung
    bleibt unverändert.
- Die Seiten sind für alle öffentlich, auch für Angemeldete; keine
  Weiterleitung in die Verwaltung.
- Caddy: `/f/*` und `/o/*` kommen zum Matcher `@public`, sind also nicht
  einbettbar. `scripts/check-caddy-headers.sh` wird erweitert. Ebenso kommen
  beide Pfade in die Weiterleitung auf `public.html` im Vite-Dev-Server
  (`frontend/vite.config.ts`, wie `/e/…`).
- Import-Grenze und Budget des öffentlichen Bundles (120 KiB gzip) gelten.

### Startseite `/` (Bundle `index.html`)

- Gäste sehen die Startkarte (ticketBAR, Beschreibung, „Anmelden“) wie bisher,
  darunter die Überschrift „Aktuelle Veranstaltungen“ und die oberste Ebene als
  Liste von Karten oder Zeilen: Name und Zahl („3 Veranstaltungen“).
- Links sind einfache `<a href>` auf `/f/…` bzw. `/o/…` (anderes Bundle, voller
  Seitenwechsel), so wie heute die Fußzeilenlinks.
- Gibt es nichts, entfällt der Abschnitt ganz.
- Die Komponente lebt im Admin-Bundle mit dessen i18n. Das öffentliche Bundle
  importiert sie nicht.

### Verwaltung

- **Systemverwaltung**: neue Seite `/admin/ordner` („Ordner“).
  - Baumansicht mit Anlegen, Umbenennen, Verschieben (Oberordner wählen) und
    Löschen.
  - Löschen fragt per `useConfirm()` nach.
  - Die Seite hat ein `intro`.
  - Erreichbar über die Navigation der Systemverwaltung.
  - Eigene Verwaltungs-API unter `/api/manage/` (nicht `directory/`): zeigt
    auch leere Ordner, mit Zahl der Unterordner und Einrichtungen je Ordner.
- In der Verwaltung der Einrichtungen (`/admin/veranstalter`) wählt die
  Systemverwaltung den Ordner einer Einrichtung (Auswahl mit eingerücktem
  Pfad, oder „Kein Ordner“).
  - Nur die Systemverwaltung darf den Ordner setzen, nicht die Admins der
    Einrichtung.
- **Veranstaltung, Reiter Einstellungen**: Schalter „In Listen zeigen“ mit
  Erklärung. Text etwa: „Die Veranstaltung erscheint auf der Startseite und in
  der Liste aller Veranstaltungen der Einrichtung. Über ihren Link bleibt sie
  immer erreichbar.“

### Logo

„ticket“ in normaler Schriftfarbe, „BAR“ in der Akzentfarbe: `text-brand-600`,
im Dunkelmodus `text-brand-400`. Das gilt an allen drei Stellen: Kopfzeile und
Startkarte (`App.tsx`) sowie Kopfzeile der öffentlichen Seiten
(`public/layout.tsx`). Der zugängliche Name bleibt „ticketBAR“, zum Beispiel
durch zwei `span` ohne Leerzeichen dazwischen.

### Doku

- `website/anleitung/`:
  - Startseite und Ordner in `systemverwaltung.md`.
  - Der Schalter in `einstellungen.md`.
  - Hinweis in `einbinden.md`: Die Liste „Alle Veranstaltungen von …“
    beachtet den Schalter.
- Demo-Daten (`seed_demo`): ein Ordner „Universität Osnabrück“ mit Unterordner,
  das HOI darin, damit die Übersicht sofort etwas zeigt.

## Dem Bauenden überlassen

- Genaue Gestaltung der Karten/Zeilen (Tailwind, Ramps aus `tailwind.config.js`).
- Ob die Ordnerseite Unterordner und Einrichtungen getrennt oder gemischt
  sortiert. Vorschlag: erst Ordner, dann Einrichtungen, jeweils nach Name.
- Wortlaut der deutschen Texte im Rahmen der obigen Beispiele.

## Tests (Mindestumfang)

- **Backend**:
  - Tiefe größer als 3 und Schleifen werden abgelehnt.
  - Löschen eines nicht leeren Ordners wird abgelehnt.
  - Zählung schließt Entwürfe, gesperrte, vergangene und nicht gelistete
    Veranstaltungen aus.
  - Leere Ordner fehlen im Baum.
  - Die Zahl im Ordner ist die Summe seines Teilbaums.
  - `organizers/<slug>/events/` lässt nicht gelistete Veranstaltungen weg und
    liefert den Ordnerpfad.
  - Kopie übernimmt `listed`.
  - Nur die Systemverwaltung darf Ordner anlegen und zuweisen.
- **Frontend**:
  - Reine Hilfsfunktion für Baum, Pfad und Teilbaum mit Tests.
  - Seiten `/f/` und `/o/` (Brotkrumen, Nicht gefunden).
  - Startseite zeigt die oberste Ebene nur für Gäste.
  - Import-Grenze und Bundle-Budget bleiben grün.
