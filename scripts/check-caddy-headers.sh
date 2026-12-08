#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)
#
# Prüft die Antwort-Header des Caddyfile (Embed-Rahmen, Cache, CORS, HSTS).
# Startet caddy:2 im reinen HTTP-Testmodus mit Stub-Dateien; nur Pfade, die
# nicht an die App weitergereicht werden. Braucht Docker und curl auf dem Host.
#   scripts/check-caddy-headers.sh
set -u
cd "$(dirname "$0")/.."

PORT="${CHECK_PORT:-18089}"
ANCESTORS="https://www.uni-osnabrueck.de https://example.org"
TMP="$(mktemp -d)"
NAME="ticketbar_caddy_check_$$"
FAILS=0
trap 'docker rm -f "$NAME" >/dev/null 2>&1; rm -rf "$TMP"' EXIT

mkdir -p "$TMP/www"
for f in index.html public.html embed-resizer.js; do echo "stub $f" > "$TMP/www/$f"; done

start() { # $1 = TICKETBAR_FRAME_ANCESTORS
  docker rm -f "$NAME" >/dev/null 2>&1
  # Stubs per docker cp statt Bind-Mount (temporäre Host-Verzeichnisse sind in
  # Docker Desktop nicht immer freigegeben).
  docker create --name "$NAME" -p "$PORT:$PORT" \
    -e PUBLIC_BASE_URL="http://localhost:$PORT" -e ACME_EMAIL=test@example.org \
    -e TICKETBAR_FRAME_ANCESTORS="$1" \
    -v "$PWD/Caddyfile:/etc/caddy/Caddyfile:ro" \
    caddy:2 >/dev/null || { echo "FAIL: caddy konnte nicht angelegt werden"; exit 1; }
  docker cp "$TMP/www/." "$NAME:/srv/www" >/dev/null
  docker start "$NAME" >/dev/null || { echo "FAIL: caddy konnte nicht starten"; exit 1; }
  for _ in $(seq 1 30); do
    curl -s -o /dev/null "http://localhost:$PORT/" && return 0
    sleep 0.5
  done
  echo "FAIL: caddy antwortet nicht"; docker logs "$NAME" 2>&1 | tail -5; exit 1
}

# expect <Pfad> <Header-Name> <erwarteter Wert | ABSENT>
expect() {
  local path="$1" name="$2" want="$3" got
  got="$(curl -s -D - -o /dev/null "http://localhost:$PORT$path" \
    | tr -d '\r' | awk -v n="$(echo "$name" | tr A-Z a-z)" \
      'BEGIN{FS=": "} tolower($1)==n {sub(/^[^:]*: */,""); print; exit}')"
  [ -z "$got" ] && got="ABSENT"
  if [ "$got" = "$want" ]; then echo "ok    $path  $name: $got"
  else echo "FAIL  $path  $name: erwartet '$want', erhalten '$got'"; FAILS=$((FAILS+1)); fi
}

common() { # $1 = Pfad
  expect "$1" Referrer-Policy "strict-origin-when-cross-origin"
  expect "$1" X-Content-Type-Options "nosniff"
  expect "$1" Strict-Transport-Security "max-age=86400"
}

echo "== Lauf 1: TICKETBAR_FRAME_ANCESTORS='$ANCESTORS'"
start "$ANCESTORS"
for p in /embed /embed/x; do
  expect "$p" Content-Security-Policy "frame-ancestors $ANCESTORS"
  expect "$p" X-Frame-Options ABSENT
  common "$p"
done
for p in /e/x /e/x/y /r/x /r/x/y /vorschau/x /f/x /o/x / /datenschutz /barrierefreiheit /irgendwas; do
  expect "$p" Content-Security-Policy "frame-ancestors 'none'"
  expect "$p" X-Frame-Options DENY
  common "$p"
done
expect /r/x X-Robots-Tag "noindex"
expect /r/x Cache-Control "no-store"
expect /r/x/y X-Robots-Tag "noindex"
expect /r/x/y Cache-Control "no-store"
expect /vorschau/x X-Robots-Tag "noindex"
expect /vorschau/x Cache-Control "no-store"
expect /e/x/y X-Robots-Tag ABSENT
expect /e/x X-Robots-Tag ABSENT
expect /e/x Cache-Control ABSENT
expect /embed-resizer.js Cache-Control "public, max-age=3600"
expect /embed-resizer.js Access-Control-Allow-Origin "*"
expect /embed-resizer.js X-Frame-Options DENY
common /embed-resizer.js
# Weiterleitung auf die richtige Datei (Stub-Inhalt).
for pair in "/e/x:public.html" "/e/x/y:public.html" "/r/x:public.html" "/r/x/y:public.html" "/vorschau/x:public.html" "/f/x:public.html" "/o/x:public.html" "/embed:public.html" "/datenschutz:public.html" "/:index.html" "/foo:index.html"; do
  p="${pair%%:*}"; f="${pair##*:}"
  body="$(curl -s "http://localhost:$PORT$p")"
  if [ "$body" = "stub $f" ]; then echo "ok    $p  -> $f"
  else echo "FAIL  $p  erwartet $f, erhalten '$body'"; FAILS=$((FAILS+1)); fi
done

echo "== Lauf 2: TICKETBAR_FRAME_ANCESTORS leer (Embed aus)"
start ""
expect /embed Content-Security-Policy "frame-ancestors 'none'"
expect /embed X-Frame-Options ABSENT
expect /e/x Content-Security-Policy "frame-ancestors 'none'"

if [ "$FAILS" -ne 0 ]; then echo "$FAILS Prüfung(en) fehlgeschlagen"; exit 1; fi
echo "Alle Prüfungen bestanden"
