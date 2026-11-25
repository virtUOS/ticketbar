<!-- SPDX-License-Identifier: Apache-2.0 -->
# Auslieferung (Produktion)

Betrieb über `docker-compose.prod.yml` (siehe README). Caddy terminiert TLS und
liefert die Oberfläche aus; das `Caddyfile` braucht keine Anpassung, es wird
ausschließlich über Umgebungsvariablen in `.env` konfiguriert
(Vorlage: `.env.prod.example`).

## Variablen für Caddy

| Variable | Bedeutung |
| --- | --- |
| `PUBLIC_BASE_URL` | Öffentliche Adresse ohne Pfad, z. B. `https://anmeldung.example.org` (Site-Adresse von Caddy). |
| `ACME_EMAIL` | Kontakt für Let's Encrypt (Ablaufhinweise). |
| `TICKETBAR_FRAME_ANCESTORS` | Leerzeichengetrennte Origins, die `/embed` in einem iframe einbinden dürfen, z. B. `https://www.uni-osnabrueck.de`. Leer oder nicht gesetzt: Einbetten ist aus (`frame-ancestors 'none'`). |

## Routing und Rahmenschutz

- `/api/*`, `/admin/*`, `/oidc/*` gehen an die App.
- `/embed`, `/e/*`, `/r/*`, `/datenschutz`, `/barrierefreiheit` liefern `public.html`
  (öffentliche Seiten), alles andere die Verwaltungsoberfläche `index.html`.
- Nur `/embed` darf von den oben genannten Origins eingerahmt werden. Alle anderen Pfade
  senden `frame-ancestors 'none'` und `X-Frame-Options: DENY`.
- `/embed-resizer.js` ist eine statische Datei (1 Stunde Cache, CORS `*`), die fremde
  Seiten einbinden.
- Überall: `Referrer-Policy`, `X-Content-Type-Options`, HSTS (zunächst ein Tag).

## Logs

uvicorn läuft mit `--no-access-log`: Das Zugriffsprotokoll würde Client-IPs
(`--proxy-headers`) und Pfade wie `/api/public/registrations/<token>/` mit dem
Bearer-Token der Anmeldung festhalten. Das widerspräche der Datenschutzerklärung
und würde Zugangslinks in Logs verteilen. Fehler der Anwendung werden weiter
protokolliert; die Entwicklungsumgebung behält ihr Log.

## Header prüfen

```bash
scripts/check-caddy-headers.sh
```

Startet `caddy:2` mit dem `Caddyfile` im HTTP-Testmodus (Port 18089, änderbar mit
`CHECK_PORT`) und Stub-Dateien, prüft die Header je Pfad mit `curl` und beendet sich mit
Exit-Code 1 bei Abweichungen. Braucht Docker und curl auf dem Host.
