# ticketBAR

Anmeldung zu kostenlosen Veranstaltungen an der Universität Osnabrück — ein
Werkzeug des virtUOS aus der Familie der „-bar“-Tools.

## Worum es geht

Wer an der Universität Workshops, Vorträge oder Veranstaltungsreihen anbietet,
braucht eine Anmeldung mit begrenzten Plätzen, Warteliste und
verlässlichen Mails. ticketBAR übernimmt das:

- **Öffentliche Anmeldeseite** je Veranstaltung (ohne Konto), auch eingebettet
  in die Website der Einrichtung (`/embed`).
- **Plätze und Kontingente** mit Warteliste; Überbuchung ist
  ausgeschlossen, frei werdende Plätze rücken automatisch nach.
- **Mails mit Kalendereintrag:** Bestätigung, Erinnerung, Zusage zur
  Teilnahme („Ich komme“ / „Ich kann nicht“), Mitteilungen und Nachfragen des
  Teams; Teilnehmende verwalten ihre Anmeldung über „Meine Anmeldung“.
- **Verwaltung für Einrichtungen:** Mitglieder und Stufen,
  Orte, Gruppenfreigaben, Teams je Veranstaltung, Fragen, Einladungscodes,
  Export der Teilnehmenden.
- **Datenschutz:** Daten der Teilnehmenden gehören zur jeweiligen Veranstaltung und
  werden nach Fristen gelöscht.

Zuerst im Einsatz für das House of Innovation, später für weitere
Einrichtungen.

**Technik:** erzeugt aus dem
[basicbar-Template](https://github.com/virtUOS/basicbar) — Django + DRF,
React + Vite, OIDC via Keycloak, @basicbar/ui-Designsystem.

**Website und Anleitung:** [virtuos.github.io/ticketbar](https://virtuos.github.io/ticketbar/)
(Quellen in [`website/`](website/README.md)).

**Lizenz:** [Apache-2.0](LICENSE), siehe auch [NOTICE](NOTICE) und
[AUTHORS.md](AUTHORS.md). Copyright 2026 Universität Osnabrück (virtUOS).

## Entwicklung

```bash
docker compose up -d        # Postgres 5440, Keycloak 8088, Backend 8009, Frontend 5181, Mailpit 8025
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py test
```

- SPA: http://localhost:5181 — Login mit `demo`/`demo`
  (Admin: `admin-demo`/`demo`, via Keycloak-Gruppe `ticketbar-admins`).
- Keycloak-Admin: http://localhost:8088 (`admin`/`admin`).
- Django-Admin: http://localhost:8009/admin/ (Break-glass-Konto
  per `docker compose exec backend python manage.py createsuperuser`).
- Mails werden in der Entwicklung nicht versendet, sondern von Mailpit
  aufgefangen: http://localhost:8025 (siehe „Mails ansehen“).

### Mails ansehen

Alle Mails, die das Backend in der Entwicklung verschickt (Anmeldung, Einladungen,
Mitteilungen …), landen in Mailpit unter http://localhost:8025 – Text- und
HTML-Ansicht, Quelltext und Anhänge.

```bash
docker compose exec backend python manage.py mail_samples   # Mustermails aller Arten
```

`mail_samples` verschickt 18 Mustermails mit festen Beispieldaten (Betreff mit
Präfix `[Muster]`) und läuft nur mit `DEBUG`; Optionen `--to ADRESSE` und
`--lang de|en`. Über „Download .eml“ in Mailpit lässt sich eine Mail
herunterladen und in Outlook, Apple Mail oder Thunderbird öffnen, um die
Darstellung im echten Mailprogramm zu prüfen.

## Rollen

- **Systemadmin:** Mitglied der IdP-Gruppe (Entwicklung: `ticketbar-admins`); legt
  Einrichtungen an und bestimmt deren Admins.
- **Mitglied einer Einrichtung** mit drei Stufen:
  - **Admin:** pflegt Orte, Gruppenfreigaben und Mitglieder (auch Stufen ändern) und
    sieht alle Veranstaltungen der Einrichtung.
  - **Redaktion:** darf Mitglieder hinzufügen oder einladen, aber nur als Mitglied.
  - **Mitglied:** sieht die Einrichtung (Mitgliederliste mit maskierten Adressen) und
    legt Veranstaltungen an; sieht nur Veranstaltungen, in deren Team es ist. Darf
    ebenfalls weitere Personen hinzufügen oder einladen, aber nur als Mitglied.
  - Der letzte Admin kann nicht austreten oder herabgestuft werden (nur aktive Konten
    zählen); ein Systemadmin darf diesen Schutz übergehen.
- **Gruppenfreigabe:** Mitglieder einer IdP-Gruppe (oder `*` für alle Uni-Angehörigen)
  dürfen für die Einrichtung Veranstaltungen anlegen.
- **Team:** Wer eine Veranstaltung angelegt hat oder per Einladungslink beigetreten ist,
  verwaltet diese Veranstaltung (Teilnehmende, Kontingente, Export).

## Erste Veranstaltung

1. Als Systemadmin unter „Admin“ eine Einrichtung anlegen und einen
   Admin eintragen.
2. Der Admin legt unter „Verwaltung“ einen Ort und die Gruppenfreigaben fest.
3. Eine freigegebene Person wählt „Veranstaltungen“ → „Neue Veranstaltung“, füllt Titel, Tage, Ort und
   Kontingente aus und veröffentlicht die Veranstaltung.
4. Weitere Teammitglieder lädt man unter „Team“ per Link ein; der Link führt auf
   `/einladung/<token>`.

In der Entwicklung legt `python manage.py seed_demo` Demo-Daten an. `demo` und
`admin-demo` müssen sich dafür einmal anmelden und der Befehl danach erneut laufen,
damit sie als Team-Mitglied bzw. HOI-Admin eingetragen werden. Der Seed gibt
die Demo-Links aus: `/e/design-thinking-basics`, `/e/design-sprint` (mehrtägig)
und `/embed?organizer=hoi`.

### Tage und Startzeiten

Eine Veranstaltung hat **1 bis 14 Tage**. Jeder Tag hat ein Datum, eine Startzeit und
eine Dauer; die Anmeldung gilt für alle Tage gemeinsam, es gibt also nur eine Anmeldung
je Person.

- **Startzeit:** Raster von 15 Minuten (:00, :15, :30, :45) zwischen 06:00 und 22:00 Uhr;
  22:00 ist erlaubt, 22:15 nicht. Die Grenzen setzen `TICKETBAR_START_HOUR_MIN` und
  `TICKETBAR_START_HOUR_MAX`.
- **Dauer:** 15 Minuten bis 12 Stunden, in 15-Minuten-Schritten. Angegeben wird die Dauer,
  das Ende ergibt sich daraus.
- **Tage:** Datumsangaben müssen verschieden sein. `starts_at` und `ends_at` der
  Veranstaltung ergeben sich aus den Tagen (erster Beginn bis letztes Ende).
- **Bestehende Veranstaltungen** erhielten bei der Migration je einen Tag mit unveränderten
  Zeiten. Die Regeln gelten erst, wenn Tage gespeichert werden.
- **Kalender:** Die ICS-Datei enthält je Tag einen Eintrag. Der erste Tag behält die
  bisherige UID, damit bestehende Kalendereinträge erhalten bleiben.
- **Ergänzende Ortsangabe:** Mehrzeilig (bis 2000 Zeichen, Zeilenumbrüche bleiben
  erhalten) und wird unterhalb des gewählten Ortes angezeigt.

## Produktion

Ein Release ist **ein Image** (Root-`Dockerfile`: SPA gebaut und ins
Django-Image gebacken). `docker-compose.prod.yml` fährt PostgreSQL, die App
(uvicorn, migriert und sammelt Statics beim Start) und Caddy (TLS, serviert
SPA/Statics/Media direkt aus Volumes):

```bash
cp .env.prod.example .env      # ausfüllen — Pflichtvariablen erzwingt compose
# .env: PUBLIC_BASE_URL, ACME_EMAIL, TICKETBAR_FRAME_ANCESTORS eintragen
docker compose -f docker-compose.prod.yml up -d --build
```

Die CI-Pipeline lintet, testet und baut; das Release-Image
wird auf dem Server per `up -d --build` aus dem Checkout gebaut.

Die Settings verweigern den Start mit dem Entwicklungs-`SECRET_KEY`, sobald
`DJANGO_DEBUG=0` ist.

## Öffentliche Seiten und Einbettung

Teilnehmende nutzen ein eigenes, schlankes Bundle (`frontend/public.html`,
`src/public/`) ohne Anmeldung am Konto:

- `/e/<slug>` – Veranstaltungsseite mit Anmeldeformular
- `/r/<token>` – „Meine Anmeldung“ (Bestätigen, Absagen, Kalender); der Link steht nur in Mails
- `/embed?event=<slug>` bzw. `/embed?organizer=<slug>` – einbettbare Ansicht
- `/datenschutz`, `/barrierefreiheit` – Entwurfstexte aus `src/legal/content`
  (vor Go-live rechtlich prüfen und anpassen)

Nur `/embed` darf in fremden Seiten per iframe erscheinen. Die erlaubten
Einbettungsquellen setzt `TICKETBAR_FRAME_ANCESTORS` (Caddy-Header
`frame-ancestors`); alle anderen Pfade sind nicht einbettbar. Prüfung:
`scripts/check-caddy-headers.sh`. Einbettungscode, Größenanpassung
(`embed-resizer.js`) und Freigabe stehen in [docs/embedding.md](docs/embedding.md),
Caddy-Variablen (`PUBLIC_BASE_URL`, `ACME_EMAIL`) in
[docs/deployment.md](docs/deployment.md). Die Seiten laden keine externen
Schriften oder Skripte und setzen keine Tracker.

## Mitglieder einer Einrichtung

Die Seite „Mitglieder“ (`/einrichtung/<slug>/mitglieder`, früher `/admins`, leitet
um) ist für Nicht-Admins unter „Meine Einrichtungen“ erreichbar. Wer bereits ein
Konto hat, wird direkt hinzugefügt, alle anderen per Mail eingeladen: Die Einladung
gilt 14 Tage, je Adresse gibt es nur eine offene. Nicht-Admins fügen nur als
Mitglied hinzu und erneuern nur Einladungen auf Mitglieds-Stufe; Admins können
nicht per Einladung ernannt werden, sondern nur durch Stufenänderung. Die letzte
Admin-Person ist geschützt (kein Entfernen, kein Austreten). Angenommen wird über
`/einladung/<token>` (nur per POST), ohne Herabstufung bestehender Stufen.
Angenommene und abgelaufene Einladungen samt ihren Mails löscht der Schritt
`organizer_invitations` von `manage.py tick` nach 30 Tagen. Frühere Admins der Einrichtung
wurden per Migration zu Admin-Mitgliedern; Gruppenfreigaben bleiben unverändert.

## Datenschutz / Löschfristen

Personendaten einer Veranstaltung (Anmeldungen samt Verlauf und Mails,
Team-Einladungen, E-Mail-Adressen an Einladungscodes) werden
`retention_days` Tage nach Veranstaltungsende gelöscht. Die Frist
(Standard 180, erlaubt 30 bis 3650) pflegen die Admins an der
Einrichtung. Vor dem Löschen schreibt `registrations/retention.py` einen
anonymen Zahlen-Snapshot (`EventStats`); den Lauf übernimmt der Schritt
`retention` von `manage.py tick`. Die Liste der Teilnehmenden zeigt danach einen
Hinweis mit dem Löschdatum.

## Betrieb

Der Hintergrundlauf (Kontingente freigeben, unbestätigte Anmeldungen
verfallen lassen, Wartende nachrücken lassen, verpasste Mails der letzten drei
Tage nachholen, fehlgeschlagene Mails erneut senden) läuft per Host-Cron alle fünf Minuten:

```cron
*/5 * * * * docker compose -f docker-compose.prod.yml exec -T app python manage.py tick
```

Je Schritt gibt `tick` eine Zeile mit der Anzahl aus; scheitert ein Schritt,
laufen die übrigen trotzdem und der Exit-Code ist 1. Demo-Daten gibt es nur
in der Entwicklung: `python manage.py seed_demo` (verlangt `DJANGO_DEBUG=1`).

Umgebungsvariablen (in `.env`, Standardwerte in Klammern):

| Variable | Bedeutung |
|---|---|
| `PUBLIC_BASE_URL` / `TICKETBAR_PUBLIC_BASE_URL` | öffentliche URL für Links in Mails (Prod: aus `PUBLIC_BASE_URL` abgeleitet; Entwicklung `http://localhost:5181`) |
| `TICKETBAR_MAIL_FROM` | Absenderadresse (`ticketbar@localhost`) |
| `EMAIL_HOST`, `EMAIL_PORT` | SMTP-Server (`localhost`, `25`) |
| `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` | SMTP-Zugang (leer) |
| `EMAIL_USE_TLS`, `EMAIL_USE_SSL` | `1` aktiviert STARTTLS bzw. SSL (`0`) |
| `EMAIL_TIMEOUT` | SMTP-Timeout in Sekunden (`10`) |
| `TICKETBAR_THROTTLE_WRITE` | Drossel für schreibende öffentliche Aufrufe je IP (`60/hour`) |
| `TICKETBAR_THROTTLE_READ` | Drossel für lesende öffentliche Aufrufe je IP (`300/hour`) |
| `TICKETBAR_THROTTLE_POLL` | Drossel für die Nachfragen des Uni-Logins im Anmeldeformular je IP (`600/hour`, siehe `website/installation.md`) |
| `TICKETBAR_START_HOUR_MIN` | früheste wählbare Startstunde für Veranstaltungstage (`6`) |
| `TICKETBAR_START_HOUR_MAX` | späteste wählbare Startstunde; 22:00 ist erlaubt, 22:15 nicht (`22`) |
| `NUM_PROXIES` | vertrauenswürdige Proxys vor dem App-Peer (`0`, siehe unten) |

**Drosselung und Proxy:** Die Drosselung je IP setzt voraus, dass Caddy der
Edge-Proxy ist. uvicorn läuft mit `--proxy-headers` und setzt damit die
Client-IP aus Caddys `X-Forwarded-For`; deshalb gilt
`REST_FRAMEWORK["NUM_PROXIES"] = 0`. Steht ein Load-Balancer vor Caddy,
muss in Caddy `trusted_proxies` auf dessen Adresse gesetzt werden, sonst
sehen alle Anfragen wie vom Load-Balancer aus.

## Basis aktualisieren

Die gemeinsamen Bausteine kommen aus dem basicbar-Repo (Changelog dort ist
die Upgrade-Anleitung):

- **Backend-Pakete** (`backend/requirements.txt`): Tag in der URL heben.
- **@basicbar/ui** (`frontend/package.json`): Tarball-Version heben.
- **Projektgerüst**: `pipx run copier update --vcs-ref HEAD` spielt
  Template-Änderungen ein. Identitäts- und Inhaltsdateien (Farb-Ramps,
  `App.tsx`, Kataloge, README/CLAUDE.md, Keycloak-Realm, Caddyfile,
  `.env.prod.example`) überschreibt es nicht — die gehören diesem Tool.

## Konventionen

Apache-2.0 mit SPDX-Headern; jede App hält Tests neben dem Code
(`docker compose exec backend python manage.py test`); Frontend-Typecheck
mit `docker compose exec frontend npx tsc -b`; Lint mit ruff
(`backend/pyproject.toml`, inkl. Import-Sortierung). CI:
Lint, Backend-Tests gegen PostgreSQL, Frontend-Build.
