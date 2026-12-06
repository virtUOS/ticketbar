# Öffentliche Startseite mit Ordnern — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gäste sehen auf `/` die Einrichtungen mit aktuellen Veranstaltungen, sortiert in bis zu drei Ordnerebenen, mit eigenen Seiten `/f/<slug>` und `/o/<slug>`; Veranstaltungen lassen sich per `listed` aus Listen heraushalten; „BAR“ im Logo in Akzentfarbe.

**Architecture:** Neues Modell `OrganizerFolder` (App `organizers`) mit Selbstbezug, `Organizer.folder`, `Event.listed`. Öffentlicher Endpunkt `GET /api/public/directory/` liefert den sichtbaren Baum mit Zahlen; eine reine Hilfsbibliothek `src/lib/directory.ts` baut daraus Ebenen und Pfade, genutzt vom Admin-Bundle (Startseite) und vom öffentlichen Bundle (Ordner- und Einrichtungsseite). Verwaltung der Ordner nur für die Systemverwaltung unter `/api/manage/folders/` und `/admin/ordner`.

**Tech Stack:** Django 5.2, DRF, React 18, react-router, Tailwind, vitest; docker compose.

**Spec:** `docs/superpowers/specs/2026-12-06-ticketbar-startseite-ordner-design.md`

## Global Constraints

- SPDX-Header (`Apache-2.0`, `Copyright 2026 Universität Osnabrück (virtUOS)`) in jeder neuen Quelldatei.
- UI-Texte: Englisch als i18n-Key; Deutsch in `frontend/src/locales/de/translation.json` (Admin) bzw. `frontend/src/public/locales/de.json` (+ `en.json`) für das öffentliche Bundle.
- Fehler im UI nur über `errorText`/`errorMessage` (`lib/errors.ts`); Verwaltungsfehler als `{"code", "fields"?}` via `ApiError` (`manage/errors.py`).
- Rückfragen per `useConfirm()`; nie `window.confirm/alert/prompt`.
- Jede Seite hat `intro` am `PageHeader` (Admin-Bundle).
- Ein GET ändert nie Zustand.
- Öffentliches Bundle: nie aus `src/pages`, `src/components`, `src/api/manage.ts`, `src/session.ts` importieren; `src/lib` ist erlaubt. Budget 120 KiB gzip (`npm run build && npm run check:bundle`). Fetch mit `credentials: "omit"`.
- Nur `/embed` ist einbettbar; `/f/*` und `/o/*` bekommen `frame-ancestors 'none'`.
- Höchstens **3** Ordnerebenen (die Einrichtung zählt nicht mit).
- Gezählt wird eine Veranstaltung, wenn: Status in `PUBLIC_EVENT_STATUSES`, `locked_by_admin=False`, `ends_at > now`, `listed=True`.
- Ordner/Einrichtungen mit Zahl 0 werden öffentlich nicht ausgeliefert.
- Nur die Systemverwaltung legt Ordner an und setzt `Organizer.folder`.
- Logo: „ticket“ normale Schriftfarbe, „BAR“ `text-brand-600 dark:text-brand-400`; zugänglicher Name bleibt „ticketBAR“.
- `package-lock.json` nicht von npm umschreiben lassen (keine neuen Abhängigkeiten).
- Commits mit Trailer `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. Verschieben eines Ordners **mit Unterordnern** unter einen anderen: Gesamttiefe (Tiefe des Ziels + Höhe des Teilbaums) > 3 muss abgelehnt werden, nicht nur die Tiefe des Ordners selbst. → Test in Task 1.
2. Admin einer Einrichtung (nicht Systemverwaltung) schickt `folder` im PATCH der Einrichtung: muss abgelehnt bzw. ignoriert werden, ohne dass die übrigen Felder kaputtgehen. → Test in Task 2.
3. Ordner, dessen Teilbaum nur gesperrte oder nicht gelistete Veranstaltungen enthält: fehlt im Verzeichnis, `/f/<slug>` zeigt „Nicht gefunden“. → Tests in Task 3 und Task 5.
4. Einrichtung ohne aktuelle Veranstaltung unter `/o/<slug>`: 200 mit leerer Liste und Brotkrumen, Hinweis statt Fehlermeldung. → Tests in Task 3 und Task 5.
5. Angemeldete Nutzende auf `/`: keine Übersicht, Weiterleitung wie bisher; Fehler beim Laden des Verzeichnisses lässt die Startkarte stehen. → Test in Task 6.

---

### Task 1: Datenmodell (Ordner, Zuordnung, `listed`)

**Files:**
- Modify: `backend/organizers/models.py` (neues `OrganizerFolder`, Feld `Organizer.folder`)
- Create: `backend/organizers/folders.py` (Tiefenprüfung)
- Create: `backend/organizers/migrations/0005_organizerfolder_organizer_folder.py` (per `makemigrations`)
- Modify: `backend/events/models.py` (Feld `Event.listed`)
- Create: `backend/events/migrations/0014_event_listed.py` (per `makemigrations`)
- Modify: `backend/registrations/services.py` (`EVENT_COPY_FIELDS` + `"listed"`)
- Test: `backend/organizers/tests.py`, `backend/manage/tests/test_events.py`

**Interfaces:**
- Produces:
  - `OrganizerFolder(name: CharField(200), slug: SlugField(unique=True), parent: FK self null/blank, on_delete=PROTECT, related_name="children")`, `Meta.ordering = ["name"]`, `__str__` = name.
  - `Organizer.folder = FK(OrganizerFolder, null=True, blank=True, on_delete=PROTECT, related_name="organizers")`.
  - `Event.listed = BooleanField(default=True)`.
  - `organizers.folders.MAX_DEPTH = 3`
  - `organizers.folders.depth(folder: OrganizerFolder | None) -> int` — 0 für `None`, 1 für obersten Ordner.
  - `organizers.folders.height(folder: OrganizerFolder) -> int` — 1 für Ordner ohne Unterordner.
  - `organizers.folders.check_parent(folder: OrganizerFolder | None, parent: OrganizerFolder | None) -> str | None` — gibt `"folder_cycle"` (parent ist folder selbst oder liegt in dessen Teilbaum), `"folder_too_deep"` (`depth(parent) + (height(folder) if folder else 1) > MAX_DEPTH`) oder `None` zurück. `folder=None` heißt „neuer Ordner“.

- [ ] **Step 1: Failing tests** in `backend/organizers/tests.py`, Klasse `FolderDepthTests`:
  - `test_depth_and_height`: a ⊃ b ⊃ c → `depth(a)==1`, `depth(c)==3`, `height(a)==3`, `height(c)==1`, `depth(None)==0`.
  - `test_new_folder_under_level_three_is_too_deep`: `check_parent(None, c) == "folder_too_deep"`; `check_parent(None, b) is None`.
  - `test_moving_subtree_counts_its_height` (Review Focus 1): a ⊃ b ⊃ c, dazu x ⊃ y (beide oberste Ebene bzw. Ebene 2) → `check_parent(b, x) is None` (1 + 2 = 3) und `check_parent(b, y) == "folder_too_deep"` (2 + 2 = 4).
  - `test_cycle`: `check_parent(a, c) == "folder_cycle"`, `check_parent(a, a) == "folder_cycle"`.
  - `test_protect`: Löschen eines Ordners mit Einrichtung bzw. Unterordner wirft `ProtectedError`.
  - In `backend/manage/tests/test_events.py`: `test_copy_keeps_listed` — Veranstaltung mit `listed=False` kopieren → Kopie hat `listed=False`.
- [ ] **Step 2: Run** `docker compose exec backend python manage.py test organizers manage.tests.test_events` → FAIL (Import/Attribut fehlt).
- [ ] **Step 3: Implement** Modelle, `folders.py`, `makemigrations organizers events`, `"listed"` in `EVENT_COPY_FIELDS`.
- [ ] **Step 4: Run** dieselben Tests → PASS; `ruff check .` sauber.
- [ ] **Step 5: Commit** `feat(organizers): Ordner für Einrichtungen und Schalter listed an Veranstaltungen`

### Task 2: Verwaltungs-API (Ordner, Zuordnung, `listed`)

**Files:**
- Create: `backend/manage/serializers/folders.py`, `backend/manage/views/folders.py`
- Modify: `backend/manage/urls.py`, `backend/manage/serializers/organizers.py`, `backend/manage/views/organizers.py`, `backend/manage/serializers/events.py` (Feld `listed` in `fields`)
- Test: `backend/manage/tests/test_folders.py` (neu), `backend/manage/tests/test_organizers.py`, `backend/manage/tests/test_events.py`

**Interfaces:**
- Consumes: Task 1 (`OrganizerFolder`, `check_parent`).
- Produces (JSON):
  - `GET /api/manage/folders/` (jede Verwaltungsrolle, wie `question-templates/`) → `[{id, name, slug, parent: id|null, children_count, organizers_count}]`, sortiert nach Name; enthält leere Ordner.
  - `POST /api/manage/folders/` (Systemverwaltung) `{name, slug, parent}` → 201 Objekt wie oben.
  - `PATCH /api/manage/folders/<int:pk>/` (Systemverwaltung) `{name?, slug?, parent?}` — Slug änderbar.
  - `DELETE /api/manage/folders/<int:pk>/` (Systemverwaltung) → 204; mit Unterordnern oder Einrichtungen 409 `{"code": "folder_not_empty"}`.
  - Tiefe/Schleife → 400 `{"code": "invalid", "fields": {"parent": ["folder_too_deep" | "folder_cycle"]}}`.
  - `OrganizerSerializer` bekommt `folder` (id|null). In `OrganizerListView.post` und `OrganizerDetailView.patch` darf nur die Systemverwaltung `folder` setzen: enthält der Request `folder` und der Nutzer ist keine Systemverwaltung → 403 (`require_system_admin`), andere Felder unverändert.
  - Event-Serializer: `listed` (bool) lesbar und schreibbar.

- [ ] **Step 1: Failing tests** `backend/manage/tests/test_folders.py` (Basis aus `manage/tests/base.py`):
  - `test_list_includes_empty_folders_with_counts`
  - `test_create_requires_system_admin` (Org-Admin → 403)
  - `test_create_under_level_three_rejected` → 400, `fields.parent == ["folder_too_deep"]`
  - `test_move_into_own_subtree_rejected` → `["folder_cycle"]`
  - `test_slug_can_be_changed`
  - `test_delete_non_empty_is_409` (mit Unterordner und mit Einrichtung, je `code == "folder_not_empty"`), `test_delete_empty`
  - `test_organizers.py`: `test_system_admin_sets_folder`, `test_org_admin_cannot_set_folder` (Review Focus 2: 403, Name unverändert), `test_org_admin_patch_without_folder_still_works`
  - `test_events.py`: `test_listed_can_be_switched_off`
- [ ] **Step 2: Run** `docker compose exec backend python manage.py test manage` → FAIL.
- [ ] **Step 3: Implement** Views nach Muster `manage/views/question_templates.py`; Delete unter `transaction.atomic()` mit `ProtectedError` → `ApiError("folder_not_empty", status=409)`; `"folder_not_empty"` in `CONFLICT_CODES` nur falls nötig (ApiError setzt den Status selbst). Validierung im Serializer über `check_parent`, Fehler als `ValidationError(code=...)` am Feld `parent`. Frontend-Texte der neuen Codes kommen in Task 4.
- [ ] **Step 4: Run** → PASS; ruff sauber.
- [ ] **Step 5: Commit** `feat(manage): Ordner verwalten, Einrichtungen zuordnen, listed schalten`

### Task 3: Öffentliche API (Verzeichnis, `listed`, Ordnerpfad)

**Files:**
- Create: `backend/registrations/directory.py`
- Modify: `backend/registrations/api.py` (neue View, `OrganizerEventsView`), `backend/registrations/urls.py`
- Test: `backend/registrations/tests/test_directory.py` (neu), `backend/registrations/tests/test_api.py`

**Interfaces:**
- Consumes: Task 1.
- Produces:
  - `registrations.directory.listed_events(now) -> QuerySet[Event]` — `_public_events()`-Filter + `ends_at__gt=now`, `listed=True`. (`_public_events` dafür aus `api.py` importieren oder nach `directory.py` verschieben und dort importieren; keine zirkulären Imports.)
  - `registrations.directory.build_directory(now) -> {"folders": [...], "organizers": [...]}` mit `folders: [{slug, name, parent: slug|null, count}]`, `organizers: [{slug, name, folder: slug|null, count}]`; nur `count > 0`; je Liste nach `name` sortiert. Zählung je Einrichtung per `values("organizer").annotate(Count("id"))`, Summen der Ordner in Python über die Elternkette.
  - `registrations.directory.folder_path(organizer) -> list[{"slug", "name"}]` von oben nach unten (leer ohne Ordner).
  - `GET /api/public/directory/` → `build_directory(timezone.now())`; `DirectoryView(_PublicView)`, Pfad `directory/`.
  - `GET /api/public/organizers/<slug>/events/`: `events` nutzt `listed_events(now)`; `organizer` bekommt `folders: folder_path(organizer)`. Bestehende Einrichtung ohne Veranstaltungen → 200, `events: []`.

- [ ] **Step 1: Failing tests** `test_directory.py`:
  - `test_counts_exclude_draft_locked_past_unlisted` — je eine Veranstaltung pro Ausschlussgrund plus eine zählende → `count == 1`.
  - `test_paused_counts`
  - `test_folder_count_is_subtree_sum` — a ⊃ b; Einrichtung in a (2), in b (1) → a 3, b 1.
  - `test_empty_folders_and_organizers_omitted` (Review Focus 3: Ordner, in dem nur eine gesperrte und eine nicht gelistete Veranstaltung liegen, fehlt).
  - `test_organizer_without_folder_is_top_level` → `folder is None`.
  - `test_get_is_public_and_readonly` — ohne Login 200; POST → 405.
  - `test_api.py`: `test_organizer_events_skip_unlisted`, `test_organizer_events_have_folder_path` (`[{"slug": "uos", ...}, {"slug": "wiwi", ...}]`), `test_organizer_without_events_is_200_empty` (Review Focus 4), unbekannte Einrichtung bleibt 404.
- [ ] **Step 2: Run** `docker compose exec backend python manage.py test registrations` → FAIL.
- [ ] **Step 3: Implement** wie Interfaces; Sprache wie die übrigen öffentlichen Views (Namen sind nicht übersetzt, `lang` ist daher egal).
- [ ] **Step 4: Run** → PASS; ruff sauber.
- [ ] **Step 5: Commit** `feat(public): Verzeichnis der Einrichtungen und listed in der Liste`

### Task 4: Verwaltung im Frontend (Ordnerseite, Zuordnung, Schalter)

**Files:**
- Create: `frontend/src/pages/admin/Folders.tsx`, `frontend/src/lib/folders.ts`, `frontend/src/lib/folders.test.ts`
- Modify: `frontend/src/api/types.ts`, `frontend/src/api/manage.ts`, `frontend/src/main.tsx` (Route `admin/ordner`, `RequireRole role="systemAdmin"`), `frontend/src/components/Nav.tsx` (Link „Folders“ nach „Organizers“), `frontend/src/pages/admin/Organizers.tsx` (Auswahl „Folder“), `frontend/src/pages/events/EventSettings.tsx` (Schalter), `frontend/src/lib/errors.ts` (Codes), `frontend/src/locales/de/translation.json`

**Interfaces:**
- Consumes: Task 2 (JSON oben).
- Produces:
  - Typ `Folder = { id: number; name: string; slug: string; parent: number | null; children_count: number; organizers_count: number }`; `Organizer.folder: number | null`; Event-Typ `listed: boolean`.
  - `listFolders()`, `createFolder({name, slug, parent})`, `patchFolder(id, patch)`, `deleteFolder(id)` in `api/manage.ts`.
  - `lib/folders.ts`: `folderOptions(folders: Folder[], opts?: { exclude?: number; maxDepth?: number }) -> { id: number; label: string; depth: number }[]` — Baumreihenfolge (Eltern vor Kindern, Geschwister nach Name), `label` = Pfad „A › B › C“; `exclude` lässt den Ordner und seinen Teilbaum weg (für „Oberordner“ beim Verschieben); `maxDepth` lässt Ordner mit `depth > maxDepth` weg.

- [ ] **Step 1: Failing tests** `lib/folders.test.ts`:
  - Reihenfolge und Labels für a ⊃ b ⊃ c, x: `["A", "A › B", "A › B › C", "X"]`.
  - `exclude: b.id` → ohne B und C.
  - `maxDepth: 2` → ohne C.
- [ ] **Step 2: Run** `docker compose exec frontend npm test -- folders` → FAIL.
- [ ] **Step 3: Implement**
  - `lib/folders.ts`.
  - `Folders.tsx` nach Muster `Organizers.tsx`: Tabelle in Baumreihenfolge (Einrückung je Ebene), Spalten Name, Kürzel, „Contents“ (`n subfolders, m organizers`), Aktionen Bearbeiten/Löschen.
    - `PageHeader` `title={t("Folders")}`, `intro={t("Folders sort the organizers on the public start page, e.g. university › faculty › institute. They have no rights or settings. At most three levels.")}`.
    - Dialog: Name, Kürzel (folgt beim Anlegen dem Namen, `slugify`), Oberordner (`folderOptions` mit `exclude` = eigener Ordner, `maxDepth: 2`, plus „No parent folder“).
    - Beim Bearbeiten Hinweis am Kürzel: `t("Part of the public web address /f/…. Links to the old address stop working when you change it.")`.
    - Löschen über `useConfirm()`; 409 erscheint über `ErrorNote`.
  - `errors.ts`: `folder_not_empty: "The folder still contains subfolders or organizers and cannot be deleted."`, `folder_too_deep: "At most three folder levels are possible."`, `folder_cycle: "A folder cannot be moved into itself or one of its subfolders."`.
  - `Organizers.tsx`: Feld `t("Folder")` mit Auswahl `folderOptions(folders)` + „No folder (top level)“; Wert `folder` in Create und Patch.
  - `EventSettings.tsx`: neue `Card` „Visibility“ (oder an passender Stelle) mit Checkbox `t("Show in lists")` und Hinweis `t("The event appears on the start page and in the list of all events of the organizer. It stays reachable through its link.")`.
  - Deutsche Übersetzungen aller neuen Keys.
- [ ] **Step 4: Run** `npx tsc -b`, `npm test`, `npm run check:dialogs` → grün.
- [ ] **Step 5: Commit** `feat(admin): Ordner verwalten, Einrichtungen zuordnen, Schalter In Listen zeigen`

### Task 5: Öffentliche Seiten `/f/<slug>` und `/o/<slug>`

**Files:**
- Create: `frontend/src/lib/directory.ts`, `frontend/src/lib/directory.test.ts`, `frontend/src/public/pages/FolderPage.tsx`, `frontend/src/public/components/Breadcrumbs.tsx`, `frontend/src/public/components/DirectoryList.tsx`
- Modify: `frontend/src/public/pages/OrganizerList.tsx` (Variante `page`/`embed`, Brotkrumen, Leerhinweis), `frontend/src/public/pages/EmbedPage.tsx` (übergibt `variant="embed"`), `frontend/src/public/router.tsx`, `frontend/src/public/api.ts`, `frontend/src/public/locales/de.json`, `frontend/src/public/locales/en.json`, `frontend/vite.config.ts`, `Caddyfile` (Matcher `@public`), `scripts/check-caddy-headers.sh`
- Test: `frontend/src/lib/directory.test.ts`, bestehende Seitentests nach Muster `src/public/pages/program.test.ts`

**Interfaces:**
- Consumes: Task 3 (JSON).
- Produces:
  - `lib/directory.ts`:
    - Typen `DirFolder = { slug: string; name: string; parent: string | null; count: number }`, `DirOrganizer = { slug: string; name: string; folder: string | null; count: number }`, `Directory = { folders: DirFolder[]; organizers: DirOrganizer[] }`, `DirEntry = { kind: "folder" | "organizer"; slug: string; name: string; count: number; href: string }`.
    - `entriesIn(dir: Directory, folder: string | null) -> DirEntry[]` — erst Ordner, dann Einrichtungen, je nach Name (`localeCompare`); `href` = `/f/<slug>` bzw. `/o/<slug>` (encodeURIComponent).
    - `pathTo(dir: Directory, folder: string) -> { slug: string; name: string }[]` — von oben bis einschließlich `folder`; `[]` wenn unbekannt.
  - `public/api.ts`: `getDirectory(lang) -> Promise<Directory>`.
  - `Breadcrumbs({ items }: { items: { label: string; href?: string }[] })` — `<nav aria-label={t("Breadcrumb")}>`, erstes Element „ticketBAR“ → `/` (einfaches `<a>`, anderes Bundle), letztes mit `aria-current="page"` ohne Link.
  - `DirectoryList({ entries })` — Liste mit Name und Zahl (`t("{{count}} events", { count })`, Plural in de/en).
  - Routen: `/f/:slug` → `FolderRoute`, `/o/:slug` → `OrganizerRoute` (rendert `OrganizerList` mit `variant="page"`).

- [ ] **Step 1: Failing tests** `lib/directory.test.ts`:
  - `entriesIn(dir, null)` liefert oberste Ordner vor Einrichtungen ohne Ordner, sortiert; hrefs korrekt (`/f/uos`, `/o/vhs`).
  - `entriesIn(dir, "uos")` nur direkte Kinder.
  - `pathTo(dir, "wi")` → `[uos, wiwi, wi]`; `pathTo(dir, "nope")` → `[]`.
  - Seitentest: `/f/<unbekannt>` zeigt „Page not found“ mit Link auf `/` (Review Focus 3); `/o/<slug>` mit `events: []` zeigt `t("This organizer has no upcoming events at the moment.")` und Brotkrumen (Review Focus 4).
- [ ] **Step 2: Run** `npm test -- directory program` → FAIL.
- [ ] **Step 3: Implement**
  - `FolderPage`: `PageLayout`, Brotkrumen aus `pathTo`, `h1` = Ordnername, `DirectoryList` aus `entriesIn`; `document.title` = `"<Name> – ticketBAR"`; Lade- und Fehlerzustand wie `ProgramPage` (`publicErrorText`).
  - `OrganizerList`: Prop `variant: "page" | "embed"`; `page` nutzt `PageLayout` (mit `organizer`-Name), Brotkrumen aus `organizer.folders`, Links auf `/e/<slug>?lang=…` statt Embed-Links; `embed` unverändert. Leere Liste in beiden Varianten: Hinweistext oben.
  - Vite: Regex um `f\/[^?]+|o\/[^?]+` erweitern, Kommentar anpassen.
  - Caddy: `@public path /e/* /r/* /f/* /o/* …`; Prüfskript: `/f/x` und `/o/x` in die Schleifen für `public.html` und `frame-ancestors 'none'`.
- [ ] **Step 4: Run** `npx tsc -b`, `npm test`, `npm run build && npm run check:bundle` (≤ 122880 B), `scripts/check-caddy-headers.sh` → grün.
- [ ] **Step 5: Commit** `feat(public): Ordner- und Einrichtungsseiten`

### Task 6: Startseite für Gäste und Logo

**Files:**
- Modify: `frontend/src/App.tsx` (`Home`, Logo in Kopfzeile und Karte), `frontend/src/public/layout.tsx` (Logo), `frontend/src/locales/de/translation.json`
- Create: `frontend/src/components/Logo.tsx`, `frontend/src/components/GuestDirectory.tsx`, `frontend/src/components/GuestDirectory.test.tsx` (oder `.test.ts` nach Projektmuster)

**Interfaces:**
- Consumes: `lib/directory.ts` (`entriesIn`, `Directory`) aus Task 5; `GET /api/public/directory/` (direkt per `fetch("/api/public/directory/", { credentials: "omit" })`).
- Produces:
  - `Logo()` im Admin-Bundle: `<span>ticket<span className="text-brand-600 dark:text-brand-400">BAR</span></span>` (kein Leerzeichen dazwischen). Im öffentlichen `layout.tsx` dieselbe Auszeichnung inline (Import-Grenze); die bisherige Gesamtfarbe `text-brand-700` entfällt dort.
  - `GuestDirectory()`: lädt das Verzeichnis, rendert `h2` `t("Current events")` und je Eintrag aus `entriesIn(dir, null)` einen Link (`<a href>`) mit Name und `t("{{count}} events", { count })`; leeres Verzeichnis oder Ladefehler → rendert nichts.

- [ ] **Step 1: Failing tests** (`GuestDirectory`, Fetch gemockt): zeigt Einträge mit hrefs `/f/uos`, `/o/vhs` und Zahlen; leeres Verzeichnis → kein `h2`; Fetch-Fehler → nichts, kein Fehlertext. `Home` mit Session `user` rendert keine Übersicht (Review Focus 5).
- [ ] **Step 2: Run** `npm test -- GuestDirectory` → FAIL.
- [ ] **Step 3: Implement** `Home` (Gast): Startkarte unverändert (mit `Logo`), darunter `GuestDirectory` mit Abstand (`mt-10`, gleiche Breite wie die Karte oder etwas breiter, `max-w-2xl mx-auto`). Kopfzeile in `App` nutzt `Logo`.
- [ ] **Step 4: Run** `npx tsc -b`, `npm test`, `npm run check:dialogs`, `npm run build && npm run check:bundle` → grün.
- [ ] **Step 5: Commit** `feat: Startseite zeigt Einrichtungen mit aktuellen Veranstaltungen; BAR in Akzentfarbe`

### Task 7: Demo-Daten und Anleitung

**Files:**
- Modify: `backend/events/management/commands/seed_demo.py`, `website/anleitung/systemverwaltung.md`, `website/anleitung/einstellungen.md`, `website/anleitung/einbinden.md`
- Test: `backend/events/tests/test_seed_demo.py` — neuer Test `test_folders_seeded_idempotent` (zweimal ausführen → genau 2 Ordner, HOI in `uos`).

- [ ] **Step 1: Implement**
  - `seed_demo`: idempotent `OrganizerFolder` „Universität Osnabrück“ (`uos`) ⊃ „Fachbereich Wirtschaftswissenschaften“ (`wiwi`); HOI in `uos` einordnen (nur setzen, wenn `folder` leer ist).
  - `systemverwaltung.md`: neuer Abschnitt `## Ordner` (Zweck, höchstens drei Ebenen, Löschen nur leer, Kürzel und Links, Zuordnung im Dialog der Einrichtung) und ein Absatz zur öffentlichen Startseite (`/`, `/f/<Kürzel>`, `/o/<Kürzel>`, was gezählt wird, leere Ordner unsichtbar).
  - `einstellungen.md`: Abschnitt `## Sichtbarkeit` zum Schalter **In Listen zeigen**.
  - `einbinden.md`: unter „Liste aller Veranstaltungen“ der Hinweis, dass Veranstaltungen ohne **In Listen zeigen** dort fehlen.
- [ ] **Step 2: Run** `docker compose exec backend python manage.py test` (komplett), `seed_demo` zweimal hintereinander ohne Fehler; `mkdocs build --strict` (wie bisher, Ausgabe in den Scratchpad).
- [ ] **Step 3: Commit** `docs: Ordner, Startseite und Schalter In Listen zeigen; Demo-Ordner`
