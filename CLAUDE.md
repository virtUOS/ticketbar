# ticketBAR — Hinweise für Claude

Anmeldung zu Veranstaltungen Django-Backend (`backend/`, Apps `config`/`accounts`/
`common`) + React/Vite-SPA (`frontend/`). Gemeinsame Basis der virtUOS
"-bar"-Tools aus dem basicbar-Repo: `basicbar-auth` (OIDC), `basicbar-integrations`
(LibreTranslate/LiteLLM) und `@basicbar/ui`
(Tailwind-Preset, base.css, Theme, i18n, TranslatableField, Preferences). Paketcode
nie lokal patchen — Änderungen gehören ins basicbar-Repo, Upgrade per
Versions-Bump (Changelog dort = Migrationsanleitung).

## Befehle

```bash
docker compose exec backend python manage.py test      # Backend-Tests
docker compose exec frontend npx tsc -b                # Frontend-Typecheck
docker compose exec frontend npm test                  # Frontend-Tests (vitest)
docker compose exec frontend npm run check:dialogs     # Selbsttest: keine Browser-Dialoge
docker compose exec backend sh -c "pip install -q ruff==0.14.14 && ruff check ."  # Lint (wie CI, Config in backend/pyproject.toml)
docker compose exec frontend npm run check:bundle     # Budget des öffentlichen Bundles (120 KiB gzip)
scripts/check-caddy-headers.sh                         # Caddy-Header: nur /embed einbettbar (Host, braucht docker)
docker compose exec backend python manage.py tick       # Hintergrundlauf (Prod: Host-Cron alle 5 Min.)
docker compose exec backend python manage.py seed_demo  # Demo-Daten (nur mit DJANGO_DEBUG=1, idempotent)
docker compose exec backend python manage.py mail_samples  # Mustermails aller Arten nach Mailpit (nur DEBUG)
```

## Workflow

- Branch + PR/MR, nie direkt auf `main`; der Mensch merged.
- Release = Git-Tag `vX.Y.Z`;
  Deployment über `docker-compose.prod.yml` (siehe README).
- Gerüst-Updates: `pipx run copier update --vcs-ref HEAD` (Identitäts- und
  Inhaltsdateien sind davon ausgenommen, siehe README).

## Konventionen

- Apache-2.0, SPDX-Header in jeder Quelldatei.
- Jede App hält mindestens Basis-Tests in ihrer `tests.py`.
- UI-Texte: Englisch als i18n-Key, Deutsch in `src/locales/de/translation.json`.
- Kopfzeile, Kontomenü und Startkarte für Gäste wie in allen -bar-Tools: Konvention „Kopfzeile:
  Anmelden und Kontomenü“ im README von `@basicbar/ui` (`components/UserMenu.tsx` erweitern, nicht
  neu bauen; Sprache/Erscheinungsbild nur im Kontomenü, Gäste: „Anmelden“-Pille, dann
  `PreferencesMenu`).
- Design: Ramps in `tailwind.config.js` sind die Identität dieses Tools;
  Struktur kommt aus dem @basicbar/ui-Preset.

## Projekt

- Anmeldung zu kostenlosen Veranstaltungen; erst für das House of Innovation (HOI), später für KM.
- Spec: `docs/superpowers/specs/2026-11-24-ticketbar-design.md`; Pläne in `docs/superpowers/plans/`.
- Ports (Entwicklung): Frontend 5181, Backend 8009, Keycloak 8088, Postgres 5440, Mailpit 8025 (Mails ansehen).
- Apps: `organizers` (Mitglieder, Einladungen, Gruppenfreigaben), `venues` (Orte), `program` (Hinweisseiten, Beiträge; später Programm), `participants` (Uni-Login der Teilnehmenden: kurzlebiger Nachweis `UniProof`, kein Konto; Popup unter `/oidc/participant/`, Nachweis als Header `X-Ticketbar-Proof`, 30 Minuten gültig, Merkmale landen nie an der Anmeldung), `events` (Veranstaltung,
  Kontingente, Fragen, Team, Einladungscodes), `registrations` (Anmeldung, Verlauf, Services;
  reiner Platzvergabe-Kern in `registrations/engine/`, ohne Django-Import), `mailing` (idempotente
  Mails, ICS); `manage` (Verwaltungs-API `/api/manage/`: Views, Serializer, Exporte, Fehlercodes
  `{"code", "fields"?}` in `manage/errors.py`, Rechte in `manage/permissions.py`); Rollenprüfung in
  `accounts/roles.py`.
- Frontend (`frontend/src/`): `api/` (Client, Typen, `manage.ts`), `components/` (UI-Bausteine
  in `ui.tsx`, `ConfirmProvider`), `lib/` (reine Hilfsfunktionen mit Tests, `errors.ts`),
  `pages/` (Seiten je Bereich: `events/`, `setup/`, `admin/`), `session.ts` (whoami, Rollen).
- Öffentliches Bundle: `frontend/public.html` + `src/public/` (eigenes i18n, kein Login). Import-Grenze:
  nie aus `src/pages`, `src/components`, `src/api/manage.ts`, `src/session.ts` importieren (Test
  erzwingt das); Budget 120 KiB gzip (`npm run check:bundle`). Fetch mit `credentials: "omit"`,
  keine Tracker/externen Fonts. Nur `/embed` ist frameable (`TICKETBAR_FRAME_ANCESTORS`).
- Fehler im UI immer über `errorText`/`errorMessage` (`lib/errors.ts`), nie rohe Codes.
- Rückfragen per `useConfirm()` (Fokus auf „Abbrechen“); nie `window.confirm/alert/prompt`
  (prüft `npm run check:dialogs`).
- Jede Seite erklärt sich mit `intro` am `PageHeader`.
- **Ein GET ändert nie Zustand** (Link-Scanner in Mail-Programmen): Bestätigen, Absagen, Einlösen nur per POST.
- **Platzentscheidungen nur unter `select_for_update()` der Veranstaltung** – Überbuchung ist ausgeschlossen.
- Jede Mail entsteht aus einem Verlaufseintrag, Schlüssel `tl:<id>` (höchstens einmal versendet).
- Hintergrundlauf: `python manage.py tick` per Host-Cron alle 5 Minuten.
- Teilnehmerdaten gehören zur jeweiligen Veranstaltung; veranstaltungsübergreifend nur mit Einwilligung.
