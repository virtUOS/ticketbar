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
  Für den Uni-Login im Anmeldeformular (siehe unten) braucht der Login
  mindestens `email` (ohne Adresse gibt es keinen Nachweis), sinnvoll sind
  Vor- und Nachname und, falls ein Kontingent nur bestimmte Personen
  zulassen soll, ein Merkmal wie `eduPersonAffiliation`.
  Ändern sich Gruppen oder Merkmale einer Person, wirkt das erst bei ihrem
  nächsten Login.
- **SMTP-Server** für die Mails an Teilnehmende und Teams.
- Optional ein **Übersetzungsdienst** (LibreTranslate, selbst betrieben), damit
  ticketBAR englische Texte vorschlägt.

## Uni-Login im Anmeldeformular

Kontingente können auf Personen mit Uni-Konto beschränkt werden. Der Login
läuft über denselben OIDC-Client wie die Verwaltung (`OIDC_*`), erzeugt aber
weder ein Konto noch eine Sitzung der Verwaltung. Tragen Sie beim Identity
Provider genau diese beiden Redirect-URIs ein, die der Verwaltung und die
des Uni-Logins:

```
<PUBLIC_BASE_URL>/oidc/callback/
<PUBLIC_BASE_URL>/oidc/participant/callback/
```

z. B. `https://anmeldung.example.org/oidc/callback/` und
`https://anmeldung.example.org/oidc/participant/callback/`. Verzichten Sie
auf Platzhalter wie `https://anmeldung.example.org/*`: Exakte Adressen
lassen keine fremden Rücksprungziele zu.
Das Anmeldeformular und `/oidc/*` müssen unter derselben Adresse
erreichbar sein; das ist mit dem mitgelieferten Caddyfile der Fall.

„Alle Uni-Konten“ am Kontingent heißt: jedes Konto, das sich beim Identity
Provider anmelden kann. Enthält der Realm auch Gast- oder externe Konten,
nutzen Sie stattdessen eine Regel mit einem Merkmal, z. B.
`eduPersonAffiliation`.

Das Formular fragt alle 2 Sekunden nach, ob der Login abgeschlossen ist,
höchstens 5 Minuten lang (bis zu 150 Abfragen je Login). Diese Abfragen
drosselt `TICKETBAR_THROTTLE_POLL` je IP-Adresse, vorgegeben sind
`600/hour`. Das reicht rechnerisch für etwa vier Logins je Stunde und IP.
Hinter einem Campus-NAT (z. B. eduroam) teilen sich viele Personen eine
Adresse; erhöhen Sie den Wert bei größeren Veranstaltungen, z. B. auf
`6000/hour`.

Was dabei verarbeitet wird, für Ihre Datenschutzerklärung: E-Mail-Adresse,
Vor- und Nachname und die Merkmale (Claims) des Logins. Sie gelten 30
Minuten als Nachweis; `tick` löscht sie danach, also bei laufendem Cron
wenige Minuten später. Bei der Anmeldung selbst werden sie nicht
gespeichert, nur Name und Adresse, die die Person im Formular bestätigt, und
im Verlauf der Eintrag `{"uni_login": true}`. Das Login-Fenster nutzt das
technisch nötige Sitzungs-Cookie von ticketBAR. Die Login-Daten darin
(Kopplung, OIDC-Status) werden nach einem abgeschlossenen Login entfernt.
Schließt die Person das Fenster vorher, bleiben eine zufällige
Kopplungskennung und der OIDC-Status bis zum Ablauf der Sitzung (höchstens
zwei Wochen) darin, aber keine personenbezogenen Daten. Der Entwurf der Datenschutzerklärung im
Repository enthält einen Abschnitt dazu; prüfen und anpassen.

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
