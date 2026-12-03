<!-- SPDX-License-Identifier: Apache-2.0 -->
# Projekt-Website

Quellen der Projekt-Website (GitHub Pages) mit Startseite, Anleitung und
Installationsüberblick — nur auf Deutsch, ohne Screenshots. Aufbau wie bei
ansehBAR und abstimmBAR.

## Website bauen und ansehen

Der Workflow `.github/workflows/docs.yml` baut die Website bei Änderungen in
`website/` (Pull Requests nur bauen, `main` auch veröffentlichen). Lokal, in
einer eigenen virtuellen Umgebung, alle Befehle **im Repo-Root**:

```bash
python3 -m venv /tmp/ticketbar-docs && . /tmp/ticketbar-docs/bin/activate
pip install -r website/requirements.txt
mkdocs serve -f website/mkdocs.yml             # http://127.0.0.1:8000/ticketbar/
mkdocs build --strict -f website/mkdocs.yml    # wie in CI, Ausgabe nach site/
```

`site/` im Repo-Root ist Build-Ausgabe und gehört nicht ins Repository.

## Aufbau

- `mkdocs.yml` — Konfiguration (Theme, Navigation, Markdown-Erweiterungen).
- `index.md` — Startseite; die Illustration im Kopf ist reines HTML/CSS.
- `anleitung/` — Anleitung, ein Kapitel pro Datei; neue Kapitel in `nav`
  von `mkdocs.yml` eintragen.
- `installation.md` — Überblick mit Links auf `docs/deployment.md` und
  `docs/embedding.md`. Die liegen außerhalb dieses Ordners, deshalb als
  absolute GitHub-Links.
- `assets/ticketbar.css` — Theme mit den Farb-Ramps der App
  (`frontend/tailwind.config.js`), Klassen mit Präfix `tb-`;
  `assets/logo.svg` — Logo wie `frontend/public/favicon.svg`.

## Schreiben

- Sie-Form, kurze Sätze, Knöpfe und Menüs **fett** und genau so, wie die
  Oberfläche sie zeigt (`frontend/src/locales/de/translation.json`,
  `frontend/src/public/locales/de.json`, Mails in
  `backend/locale/de/LC_MESSAGES/django.po`).
- Nur beschreiben, was der Code kann — nicht, was eine Spezifikation plant.
- Keine echten Personen, Adressen oder Hostnamen; Beispiele mit
  `example.org`.
- Platzhalter wie `<kennung>` immer in Backticks, sonst verschluckt Markdown
  sie als HTML.
- Keine externen Schriften: `theme.font` ist `false`, die CSS setzt eine
  Systemschrift.
