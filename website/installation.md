---
title: Installation
description: ticketBAR selbst betreiben — Aufbau, Voraussetzungen, Hintergrundlauf und die ausführlichen Anleitungen im Repository.
---

# Installation

ticketBAR läuft als Docker-Compose-Stack auf einem eigenen Linux-Server. Das
Repository enthält keine Angaben zu einer bestimmten Einrichtung: Domain,
Identity Provider, Mailserver und die Websites, die ticketBAR einbetten
dürfen, richtet jeder Standort selbst ein.

Die Anleitungen stehen im Repository:

- [README](https://github.com/virtUOS/ticketbar#readme) — Überblick, Rollen,
  Entwicklung, Produktion, Betrieb und alle Umgebungsvariablen.
- [Auslieferung (docs/deployment.md)](https://github.com/virtUOS/ticketbar/blob/main/docs/deployment.md)
  — Caddy-Variablen, Routing, Rahmenschutz, Logs und die Prüfung der Header.
- [Einbetten (docs/embedding.md)](https://github.com/virtUOS/ticketbar/blob/main/docs/embedding.md)
  — Einbettungscode für die Web-Redaktion, Größenanpassung, Freigabe der
  Websites, `sandbox` und Checkliste.

## Aufbau

| Dienst | Aufgabe |
|---|---|
| `db` | PostgreSQL 16 |
| `app` | Django (uvicorn) mit Verwaltungsoberfläche, öffentlichen Seiten und API; migriert beim Start |
| `caddy` | Reverse-Proxy mit automatischem HTTPS; liefert Oberfläche und statische Dateien aus und setzt die Sicherheits-Header |

Ein Release ist ein Image: Das `Dockerfile` im Repository baut die
Oberfläche und backt sie ins Django-Image. Auf dem Server genügt:

```bash
cp .env.prod.example .env      # ausfüllen — Pflichtvariablen erzwingt compose
docker compose -f docker-compose.prod.yml up -d --build
```

## Voraussetzungen

- **Linux-Server** mit Docker und Docker Compose, erreichbar über eine eigene
  Domain, z. B. `anmeldung.example.org`, mit den Ports 80 und 443.
- **Identity Provider** mit OIDC, z. B. Keycloak, für die Anmeldung der
  Veranstaltungsteams; eine Gruppe für die Systemadmins und gegebenenfalls
  die Claims (Gruppen oder andere Merkmale wie `eduPersonAffiliation`), auf
  die sich Login-Regeln stützen. Teilnehmende brauchen kein Konto.
  Diese Claims müssen vom Login mitgeliefert werden (ID-Token oder Userinfo).
  Ändern sich Gruppen oder Merkmale einer Person, wirkt das erst bei ihrem
  nächsten Login.
- **SMTP-Server** für die Mails an Teilnehmende und Teams.
- Optional ein **Übersetzungsdienst** (LibreTranslate, selbst betrieben), damit
  ticketBAR englische Texte vorschlägt.

## Hintergrundlauf

Kontingente freigeben, unbestätigte Anmeldungen verfallen lassen, Wartende
nachrücken lassen, Erinnerungen und Zusage-Anfragen verschicken, Personendaten
nach der Löschfrist löschen: Das erledigt ein Management-Befehl, den der
Host-Cron alle fünf Minuten startet.

```cron
*/5 * * * * docker compose -f docker-compose.prod.yml exec -T app python manage.py tick
```

Jede Mail entsteht aus einem Eintrag im Verlauf einer Anmeldung und wird
höchstens einmal verschickt; verpasste Läufe holt `tick` nach.

## Einbetten freigeben

Nur `/embed` darf in fremden Seiten erscheinen, und nur auf den Websites, die
in `.env` unter `TICKETBAR_FRAME_ANCESTORS` stehen, z. B.:

```
TICKETBAR_FRAME_ANCESTORS=https://www.example.org https://cms-test.example.org
```

Alle anderen Pfade sind nicht einbettbar. Einzelheiten stehen in
[docs/embedding.md](https://github.com/virtUOS/ticketbar/blob/main/docs/embedding.md).

## Datenschutz

- Die öffentlichen Seiten laden keine externen Schriften oder Skripte und
  setzen keine Tracker.
- Das Zugriffsprotokoll von uvicorn ist aus, damit keine Client-IPs und keine
  persönlichen Links in Logs landen.
- Personendaten werden nach der Löschfrist der Einrichtung gelöscht; es
  bleiben anonyme Zahlen.
- Die Texte für Datenschutzerklärung und Erklärung zur Barrierefreiheit im
  Repository sind Entwürfe — vor dem Start rechtlich prüfen und anpassen.
