# ticketBAR Teilplan 1: Hinweisseiten – Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Je Veranstaltung beliebig viele Hinweisseiten (Anfahrt, Hotels …), öffentlich
oder nur für bestätigte Angemeldete, verwaltbar im Team, eigenständig und eingebettet
anzeigbar.

**Architecture:** Neue Django-App `program` mit dem Modell `Page`. Die Verwaltung läuft
über `/api/manage/events/<pk>/pages/…` (Muster wie Fragen), die öffentlichen Seiten
über `/api/public/…` (Muster wie `PublicEventView`/`MyRegistrationView`). Im Frontend
gibt es den Reiter „Seiten“ im Veranstaltungs-Editor. Die öffentliche Veranstaltungsseite
bekommt eine Reiterleiste, „Meine Anmeldung“ Links auf die Seiten für Angemeldete, und
`/embed` den Parameter `page`.

**Tech Stack:** Django 5.1, DRF, modeltranslation, `basicbar_integrations.html_sanitize.clean_html`;
React 18, react-router 6, `@basicbar/ui` (`TranslatableField`, `RichTextEditor`), vitest.

**Spec:** `docs/superpowers/specs/2026-12-04-ticketbar-programm-design.md`
(Abschnitte „Hinweisseiten“, „Festlegungen“ 1, 9, 10). Teilpläne 2–4 (Einreichung,
Planer, öffentliches Programm) folgen getrennt.

## Global Constraints

- SPDX-Header in jeder neuen Quelldatei (`# SPDX-License-Identifier: Apache-2.0` /
  `# Copyright 2026 Universität Osnabrück (virtUOS)`, im Frontend mit `//`).
- Ein GET ändert nie Zustand.
- Fehler im UI nur über `errorText`/`errorMessage` bzw. `ErrorNote`; Rückfragen nur über
  `useConfirm()`; jede Verwaltungsseite hat ein `intro` am `PageHeader`.
- UI-Texte: Englisch als i18n-Key, Deutsch in `src/locales/de/translation.json`
  (öffentlich: `src/public/locales/de.json` und `en.json`).
- Öffentliches Bundle: keine Importe aus `src/pages`, `src/components`,
  `src/api/manage.ts`, `src/session.ts`; `npm run check:bundle` (120 KiB gzip) bleibt grün.
- Reservierte Seiten-Slugs: `program`, `register`. Seiten-Slugs sind Django-Slugs
  (`[-a-z0-9]`, Kleinbuchstaben), höchstens 60 Zeichen, eindeutig je Veranstaltung.
- Seiten „nur für Angemeldete“ sehen nur Anmeldungen mit Status `confirmed`, deren
  Mailadresse bestätigt ist (falls die Veranstaltung das verlangt). Alle anderen
  bekommen 404 `not_found`, nie 403.
- Nicht veröffentlichte Seiten und Seiten nicht öffentlicher Veranstaltungen liefern
  öffentlich 404 `not_found`.
- Englische Felder fallen öffentlich auf Deutsch zurück (wie bei `Event`).
- Befehle (aus CLAUDE.md):
  - `docker compose exec backend python manage.py test`
  - `docker compose exec frontend npx tsc -b`
  - `docker compose exec frontend npm test`
  - `docker compose exec frontend npm run check:bundle`
  - `docker compose exec backend sh -c "pip install -q ruff==0.14.14 && ruff check ."`

## Review Focus

1. Eine Seite mit `visibility=registered` wird über die öffentliche Event-URL angefragt.
   Erwartung: 404, und sie fehlt in `pages` von `public_event`.
2. Eine wartende, unbestätigte oder stornierte Anmeldung fragt eine Seite „nur für
   Angemeldete“ an. Erwartung: 404, und `pages` in `my_registration` ist leer.
3. Ein `<script>` oder `onclick` im Seitentext, egal in welcher Sprache. Erwartung: Es
   wird beim Speichern entfernt.
4. Die englische Fassung ist leer und wird mit `?lang=en` angefragt. Erwartung: Die
   deutsche Fassung wird geliefert, nicht leerer Text.
5. Eine Veranstaltung wird kopiert. Erwartung: Die Seiten werden mitkopiert, mit
   gleichem Slug, gleicher Reihenfolge und Sichtbarkeit, aber unveröffentlicht.

---

### Task 1: App `program` und Modell `Page`

**Files:**
- Create: `backend/program/__init__.py`, `apps.py`, `models.py`, `translation.py`, `tests.py`, `migrations/0001_initial.py` (per `makemigrations`)
- Modify: `backend/config/settings.py` (`INSTALLED_APPS`: `"program"` nach `"mailing"`, vor `"manage"`)

**Interfaces:**
- Produces:
  - `program.models.Page` mit den Feldern
    - `event` (FK `events.Event`, `CASCADE`, `related_name="pages"`)
    - `slug` (`SlugField(max_length=60)`)
    - `title` (`CharField(200)`) und `body` (`TextField(blank=True)`), beide übersetzt
    - `position` (`IntegerField(default=0)`)
    - `visibility` (`TextChoices` `Page.Visibility`: `PUBLIC="public"`, `REGISTERED="registered"`, Vorgabe `public`)
    - `is_published` (`BooleanField(default=False)`)
    - `updated_at` (`auto_now`)
  - Constraint `UniqueConstraint(fields=["event", "slug"], name="program_page_unique_slug")`.
  - `program.models.RESERVED_PAGE_SLUGS = frozenset({"program", "register"})`.
  - `Page.clean()` wirft `ValidationError({"slug": …}, code="slug_reserved")`, wenn der
    Slug reserviert ist.
  - `Page.save()` bereinigt `body_de` und `body_en` mit `clean_html`. Muster:
    `Event._description_fields`.
  - `Page.Meta.ordering = ["position", "id"]`.

- [ ] **Step 1: Tests in `backend/program/tests.py` schreiben**

```python
class PageModelTests(TestCase):
    def test_body_is_sanitised_in_both_languages(self):
        page = Page.objects.create(event=make_event(), slug="anfahrt", title_de="Anfahrt",
                                   body_de='<p onclick="x()">Hi</p><script>bad()</script>',
                                   body_en="<script>bad()</script><p>Hi</p>")
        page.refresh_from_db()
        self.assertNotIn("script", page.body_de); self.assertNotIn("onclick", page.body_de)
        self.assertNotIn("script", page.body_en); self.assertIn("<p>Hi</p>", page.body_en)

    def test_reserved_slug_rejected(self):
        for slug in ("program", "register"):
            with self.assertRaises(ValidationError) as ctx:
                Page(event=make_event(), slug=slug, title_de="x").full_clean()
            self.assertEqual(ctx.exception.error_dict["slug"][0].code, "slug_reserved")

    def test_slug_unique_per_event_only(self):
        a, b = make_event(), make_event()
        Page.objects.create(event=a, slug="hotels", title_de="Hotels")
        Page.objects.create(event=b, slug="hotels", title_de="Hotels")  # ok
        with self.assertRaises(IntegrityError):
            Page.objects.create(event=a, slug="hotels", title_de="Hotels 2")

    def test_defaults(self):
        page = Page.objects.create(event=make_event(), slug="x", title_de="X")
        self.assertEqual(page.visibility, Page.Visibility.PUBLIC)
        self.assertFalse(page.is_published)
```

Der Test mit `IntegrityError` läuft in `transaction.atomic()` oder in einer eigenen
`TransactionTestCase`-Methode, damit die Testdatenbank benutzbar bleibt.

- [ ] **Step 2: Tests laufen lassen und Fehlschlag sehen**

Run: `docker compose exec backend python manage.py test program`
Expected: ImportError / ModuleNotFoundError `program`

- [ ] **Step 3: App anlegen.** Dazu gehören das Modell, `translation.py`
  (`@register(Page)`, Felder `("title", "body")`), der Eintrag in `INSTALLED_APPS` und die
  Migration (`docker compose exec backend python manage.py makemigrations program`).

- [ ] **Step 4: Tests laufen lassen**

Run: `docker compose exec backend python manage.py test program && docker compose exec backend python manage.py makemigrations --check`
Expected: OK, „No changes detected“

- [ ] **Step 5: Commit** `feat(program): Modell für Hinweisseiten`

---

### Task 2: Verwaltungs-API für Seiten und Kopieren

**Files:**
- Create: `backend/manage/serializers/pages.py`, `backend/manage/views/pages.py`, `backend/manage/tests/test_pages.py`
- Modify: `backend/manage/urls.py`, `backend/registrations/services.py` (`copy_event`)

**Interfaces:**
- Consumes: `Page`, `RESERVED_PAGE_SLUGS` (Task 1); `get_managed_event`, `get_writable_event`
  (`manage.permissions`); `TranslatedColumnsMixin` (`manage.serializers.events`); `ApiError`
  (`manage.errors`); `_validated`-Muster aus `manage/views/events.py`.
- Produces:
  - `GET  /api/manage/events/<pk>/pages/` liefert eine Liste von
    `{"id", "slug", "title_de", "title_en", "body_de", "body_en", "position", "visibility", "is_published", "updated_at"}`,
    sortiert nach `position, id`.
  - `POST /api/manage/events/<pk>/pages/` liefert 201 mit demselben Objekt. Die neue
    Seite bekommt `position` = bisheriges Maximum + 1.
  - `PATCH /api/manage/events/<pk>/pages/<pid>/` liefert 200, `DELETE` liefert 204.
  - `POST /api/manage/events/<pk>/pages/order/` mit Body `{"ids": [int, …]}` (genau alle
    Seiten der Veranstaltung) setzt `position` = Index und liefert die Liste. Fehlende,
    doppelte oder fremde IDs ergeben 400 `invalid`.
  - Fehlercodes:
    - Slug doppelt: 409 `{"code": "page_slug_taken", "fields": ["slug"]}`.
    - Slug reserviert: 400 mit Feld `slug` und Code `slug_reserved`.
  - `PageSerializer(TranslatedColumnsMixin, ModelSerializer)` mit
    `TRANSLATED = {"title": 200, "body": None}`.

- [ ] **Step 1: Tests in `backend/manage/tests/test_pages.py` (Basis `ManageTestCase`)**

Testnamen und Kernaussagen:
- `test_member_lists_pages_in_order`: GET liefert die Seiten nach `position`.
- `test_create_appends_position`: Zwei POSTs ergeben die Positionen 0 und 1.
- `test_create_requires_title_de`: Fehlt `title_de`, kommt 400 mit Feld `title_de`.
- `test_reserved_slug_rejected`: `slug="program"` ergibt 400 mit Feld `slug`, Code
  `slug_reserved`.
- `test_duplicate_slug_conflict`: Ergibt 409 mit `code == "page_slug_taken"`.
- `test_patch_sanitises_body`: `body_de` mit `<script>` wird ohne `script` gespeichert.
- `test_order_sets_positions` und `test_order_rejects_incomplete_ids`: Fehlt eine ID,
  kommt 400.
- `test_outsider_gets_404` und `test_read_only_member_cannot_write`: Rechte wie bei den
  Fragen (`QuestionListView`/`QuestionDetailView`). Die Testfälle aus `test_events.py`
  für Fragen dienen als Vorlage.
- `test_copy_event_copies_pages_unpublished` in `registrations/tests` (oder hier):
  `copy_event` kopiert alle Seiten mit Slug, Texten, Position und Sichtbarkeit und setzt
  `is_published=False`.

- [ ] **Step 2: Fehlschlag sehen.** `docker compose exec backend python manage.py test manage.tests.test_pages` ergibt 404 bzw. ImportError.

- [ ] **Step 3: Serializer, Views und URLs umsetzen, `copy_event` erweitern.**
  - Die URL-Namen folgen dem bestehenden Stil in `manage/urls.py`.
  - Die Views lesen über `get_managed_event` und schreiben über `get_writable_event`.
  - Der Slug-Konflikt wird vor dem Speichern geprüft (`exists()`), dazu wird
    `IntegrityError` abgefangen.
  - Die Reihenfolge wird in `transaction.atomic()` geschrieben.

- [ ] **Step 4: Tests laufen lassen.** `docker compose exec backend python manage.py test manage program registrations` ergibt OK.

- [ ] **Step 5: Commit** `feat(manage): Verwaltungs-API für Hinweisseiten`

---

### Task 3: Öffentliche API für Seiten

**Files:**
- Create: `backend/program/public.py` (Serializer-Funktionen und Views)
- Modify:
  - `backend/registrations/urls.py`
  - `backend/registrations/serializers.py` (`public_event`, `my_registration`)
  - `backend/program/tests.py`

**Interfaces:**
- Consumes: `_PublicView`, `_public_events`, `_registration`, `_request_language`,
  `NOT_FOUND` aus `registrations.api`.
- Produces:
  - `program.public.public_pages(event) -> list[dict]` liefert `[{"slug", "title"}]` für
    veröffentlichte Seiten mit `visibility=public`, sortiert nach Position.
  - `program.public.participant_pages(registration) -> list[dict]` liefert dasselbe für
    `visibility=registered`. Die Liste ist leer, wenn die Anmeldung nicht `confirmed` ist
    oder die Mailadresse noch nicht bestätigt wurde, obwohl die Veranstaltung das
    verlangt.
  - `public_event(...)` bekommt den Schlüssel `"pages": public_pages(event)`,
    `my_registration(...)` den Schlüssel `"pages": participant_pages(registration)`.
  - `GET /api/public/events/<slug>/pages/<page>/` liefert
    `{"slug", "title", "body", "event": {"slug", "title"}, "pages": public_pages(event)}`.
  - `GET /api/public/registrations/<token>/pages/<page>/` liefert dasselbe Format, aber
    mit `"pages": participant_pages(registration)`.
  - Alles Unzulässige ergibt 404 `{"code": "not_found"}`.
  - Die Sprache folgt `?lang=` wie bei `PublicEventView`.

- [ ] **Step 1: Tests (`program/tests.py`, Klasse `PublicPageTests`, `APIClient` ohne Login)**

Testnamen und Kernaussagen:
- `test_public_event_lists_only_published_public_pages`: Eine unveröffentlichte und eine
  `registered`-Seite fehlen in `pages`.
- `test_public_page_ok` liefert 200 mit `body`. `test_unpublished_page_404`,
  `test_registered_page_via_public_url_404` und `test_page_of_draft_event_404` liefern
  jeweils 404 mit `code == "not_found"`.
- `test_english_falls_back_to_german`: `body_en` ist leer, `?lang=en` liefert `body_de`.
- `test_confirmed_registration_sees_registered_pages`: `my_registration` enthält die
  Seite in `pages`, und die Token-URL liefert 200.
- `test_waitlisted_registration_gets_404` und `test_unverified_registration_gets_404`:
  Die Veranstaltung verlangt Bestätigung, `email_verified_at` ist leer. Ergebnis: 404,
  und `pages` ist leer.
- `test_cancelled_registration_gets_404`.
- `test_get_does_not_change_state`: Der Zähler von `TimelineEntry` und `updated_at` der
  Seite bleiben unverändert.

- [ ] **Step 2: Fehlschlag sehen.** `docker compose exec backend python manage.py test program` meldet 404 bzw. einen KeyError `pages`.

- [ ] **Step 3: `program/public.py` umsetzen, die URLs in `registrations/urls.py`
  eintragen und die beiden Payloads erweitern.**
  - Die Views erben von `_PublicView` und werden in `registrations/urls.py` importiert.
    Diese Datei ist der einzige Ort unter `/api/public/`.
  - `registrations/serializers.py` importiert dazu `program.public` (nicht
    `program.api`); Zyklen vermeiden.

- [ ] **Step 4: Tests laufen lassen.** `docker compose exec backend python manage.py test` meldet alle Tests grün.

- [ ] **Step 5: Commit** `feat(program): öffentliche Hinweisseiten`

---

### Task 4: Hinweis in Bestätigungs- und Erinnerungsmail

**Files:**
- Modify:
  - `backend/mailing/compose.py` (`my_registration_section`)
  - `backend/mailing/notify.py` (Kontext)
  - `backend/mailing/management/commands/mail_samples.py`
  - `backend/locale/de/LC_MESSAGES/django.po`
  - `backend/mailing/tests/test_compose.py`

**Interfaces:**
- Consumes: `participant_pages(registration)` (Task 3).
- Produces:
  - Kontextschlüssel `has_participant_pages: bool`. Er wird für die Vorlagen `confirmed`
    und `reminder` gesetzt, und zwar `True`, wenn `participant_pages(registration)` nicht
    leer ist.
  - `my_registration_section` stellt dann diesen Satz vor den Text, analog zu
    `has_messages`:
    `_('Further information for participants (for example hotels) is available under "My registration".')`
    Deutsch: „Weitere Informationen für Teilnehmende (zum Beispiel zu Hotels) finden Sie
    unter „Meine Anmeldung“.“

- [ ] **Step 1: Tests in `mailing/tests/test_compose.py`.**
  - `test_confirmed_mentions_participant_pages`: Mit `has_participant_pages=True` steht
    der Satz in Text und HTML.
  - `test_confirmed_without_pages_has_no_hint`.
  - Den bestehenden Linkgleichheits-Test unverändert grün halten.
- [ ] **Step 2: Fehlschlag sehen** (`docker compose exec backend python manage.py test mailing`).
- [ ] **Step 3: Umsetzen.**
  - `mail_samples` setzt `has_participant_pages=True` in `_participant_context`.
  - In `django.po` den msgid ergänzen und übersetzen, ohne `makemessages` (siehe
    Nachlese HTML-Mails).
  - Danach `msgfmt --check` ausführen.
- [ ] **Step 4: Prüfen.** `docker compose exec backend python manage.py test mailing` und `docker compose exec backend sh -c "msgfmt --check -o /dev/null locale/de/LC_MESSAGES/django.po"` sind beide grün.
- [ ] **Step 5: Commit** `feat(mailing): Hinweis auf Seiten für Angemeldete`

---

### Task 5: Reiter „Seiten“ in der Verwaltung

**Files:**
- Create: `frontend/src/pages/events/EventPages.tsx`, `frontend/src/lib/pages.ts`, `frontend/src/lib/pages.test.ts`
- Modify:
  - `frontend/src/api/manage.ts` und `frontend/src/api/types.ts`
  - `frontend/src/main.tsx` (Route `seiten`)
  - `frontend/src/pages/events/EventEditor.tsx` (Tab `{ path: "seiten", label: "Pages" }` nach `fragen`)
  - `frontend/src/locales/de/translation.json`
  - `frontend/src/lib/errors.ts` (Text für `page_slug_taken`, `slug_reserved`)

**Interfaces:**
- Consumes: die API aus Task 2.
- Produces:
  - Typ `ManagedPage` (Felder wie die API) und `PageVisibility = "public" | "registered"`.
  - Funktionen `listPages(eventId)`, `createPage(eventId, body)`,
    `patchPage(eventId, id, body)`, `deletePage(eventId, id)` und
    `orderPages(eventId, ids: number[])`.
  - `lib/pages.ts`:
    - `suggestPageSlug(title: string, taken: string[]): string` nutzt den bestehenden
      Slug-Helfer `slugify` aus `lib/slug.ts`. Es kürzt auf 60 Zeichen, weicht reservierten oder
      vergebenen Slugs mit `-2`, `-3` … aus und liefert für einen leeren Titel `"seite"`.
    - `moveId(ids: number[], id: number, delta: -1 | 1): number[]` hält die Grenzen ein.

- [ ] **Step 1: Tests in `lib/pages.test.ts`**

```ts
expect(suggestPageSlug("Anfahrt & Parken", [])).toBe("anfahrt-parken");
expect(suggestPageSlug("Program", [])).toBe("program-2");
expect(suggestPageSlug("Hotels", ["hotels"])).toBe("hotels-2");
expect(suggestPageSlug("", [])).toBe("seite");
expect(moveId([1, 2, 3], 3, 1)).toEqual([1, 2, 3]);
expect(moveId([1, 2, 3], 2, -1)).toEqual([2, 1, 3]);
```

- [ ] **Step 2: Fehlschlag sehen** (`docker compose exec frontend npm test -- pages`).
- [ ] **Step 3: Seite bauen**
  - `PageHeader` mit Intro: „Seiten mit weiteren Hinweisen, etwa Anfahrt oder Hotels.
    Öffentliche Seiten erscheinen als Reiter auf der Veranstaltungsseite; Seiten ‚nur
    für Angemeldete‘ sehen bestätigte Teilnehmende unter ‚Meine Anmeldung‘.“
  - Liste mit Titel, Sichtbarkeit und Status, dazu Knöpfe „Nach oben“ und „Nach unten“.
    Die Knöpfe sind tastaturbedienbar und rufen `orderPages` auf.
  - Bearbeiten im `Dialog`:
    - `TranslatableField` für den Titel.
    - `TranslatableField` mit `format="html"` und statisch importiertem `RichTextEditor`
      (wie in `EventEditor`) für den Text. Der Übersetzungsvorschlag kommt dabei
      automatisch mit.
    - Slug-Feld, vorbelegt über `suggestPageSlug`, bis es von Hand geändert wird.
    - Auswahl der Sichtbarkeit, Häkchen „Veröffentlicht“.
  - Löschen mit `useConfirm()`, Fehler über `ErrorNote`.
  - Rechte: `readOnly` aus `useEventContext()` wie in `EventQuestions.tsx`.
- [ ] **Step 4: Prüfen.** `docker compose exec frontend npx tsc -b`, `docker compose exec frontend npm test` und `docker compose exec frontend npm run check:dialogs` sind grün.
- [ ] **Step 5: Commit** `feat(frontend): Hinweisseiten verwalten`

---

### Task 6: Öffentliche Ansicht, „Meine Anmeldung“, Einbettung

**Files:**
- Create:
  - `frontend/src/public/pages/InfoPage.tsx`
  - `frontend/src/public/components/EventTabs.tsx`
  - `frontend/src/public/lib/tabs.ts` und `frontend/src/public/lib/tabs.test.ts`
- Modify:
  - `frontend/src/public/router.tsx`, `public/api.ts`
  - `public/pages/EventPage.tsx`, `public/pages/MyRegistration.tsx`, `public/pages/EmbedPage.tsx`
  - `frontend/src/lib/embedCode.ts`, `embedCode.test.ts`, `pages/events/EmbedCode.tsx`
  - Die öffentlichen Locales.

**Interfaces:**
- Consumes: die Payloads aus Task 3.
- Produces:
  - `public/api.ts` bekommt `getPage(slug, page, lang)` und
    `getParticipantPage(token, page, lang)`, beide mit `credentials: "omit"` über den
    bestehenden `request`.
  - `public/lib/tabs.ts`:
    `eventTabs(pages: {slug: string; title: string}[], base: string, embedQuery?: URLSearchParams): {key: string; label: string | null; href: string}[]`.
    - Der erste Reiter ist die Übersicht (`key: ""`, `label: null`; der Aufrufer setzt
      „Übersicht“ ein).
    - Danach kommt je Seite ein Reiter.
    - Eigenständig zeigen die Reiter auf `/e/<slug>` bzw. `/e/<slug>/<page>`.
    - Eingebettet zeigen sie auf `/embed?event=<slug>&page=<page>&lang=…`, wobei andere
      Parameter (z. B. `organizer`) erhalten bleiben.
    - Ist `pages` leer, gibt es gar keine Reiter (leere Liste). Dann wird keine Leiste
      angezeigt.
  - Neue Routen `{ path: "/e/:slug/:page" }` und `{ path: "/r/:token/:page" }`.
  - `/embed?event=…&page=…` rendert `InfoPage` im `EmbedLayout`.
  - `embedCode.ts` bekommt
    `pageSnippet(origin, eventSlug, pageSlug, title, lang)` mit dem Iframe-Titel
    `"<Titel>"` und der Query `event=…&page=…&lang=…`.

- [ ] **Step 1: Tests**
  - `public/lib/tabs.test.ts`: kein Reiter ohne Seiten; Reihenfolge Übersicht, dann
    Seiten; die Embed-Variante behält `organizer` und `lang`.
  - `embedCode.test.ts`: `pageSnippet` maskiert den Titel und kodiert beide Slugs per
    URL.
  - `public/imports.test.ts` bleibt grün (Importgrenze).
- [ ] **Step 2: Fehlschlag sehen** (`docker compose exec frontend npm test`).
- [ ] **Step 3: Umsetzen**
  - `EventTabs` ist eine `nav` mit `aria-label`, die aktive Seite trägt
    `aria-current="page"`.
  - `InfoPage` zeigt Titel und den Text in `div.rich-text` (wie die Beschreibung).
    - Bei 404 erscheint der Text „Page not found“ mit einem Link zur Veranstaltung.
    - Unter „Meine Anmeldung“ zeigt die Seite einen Link „Zurück zu Meine Anmeldung“.
  - `MyRegistration` zeigt bei nicht leerem `pages` den Abschnitt „Informationen für
    Teilnehmende“ mit Links auf `/r/<token>/<page>`.
  - `EmbedCode.tsx` bietet je veröffentlichter öffentlicher Seite einen Snippet. Dazu
    wird `listPages` aus Task 5 genutzt; das ist erlaubt, denn `EmbedCode` liegt nicht
    im öffentlichen Bundle.
- [ ] **Step 4: Prüfen.**
  - `docker compose exec frontend npx tsc -b`, `npm test` und `npm run check:bundle` sind
    grün; die Bundlegröße wird im Commit-Text notiert.
  - Danach `scripts/check-caddy-headers.sh`: `/e/x/y` ist nicht einbettbar, `/embed`
    schon.
- [ ] **Step 5: Sichtprüfung im Browser** (Frontend 5181, `seed_demo`):
  - eine öffentliche und eine Seite „nur für Angemeldete“ anlegen;
  - Reiter, Direktlink, `?lang=en` und Einbettung ansehen;
  - „Meine Anmeldung“ einer bestätigten und einer wartenden Anmeldung vergleichen;
  - die Bestätigungsmail in Mailpit ansehen.
- [ ] **Step 6: Commit** `feat(public): Hinweisseiten anzeigen und einbetten`

---

### Task 7: Dokumentation

**Files:**
- Modify:
  - `CLAUDE.md` (App `program` in der App-Liste)
  - `website/anleitung/` (neues Kapitel `seiten.md` und Eintrag in `website/mkdocs.yml`)

- [ ] **Step 1:** Das Kapitel „Hinweisseiten“ schreiben:
  - Wozu die Seiten dienen.
  - Was „öffentlich“ und „nur für Angemeldete“ jeweils bewirkt.
  - Reihenfolge, Einbettung und den Hinweis in der Bestätigungsmail.
- [ ] **Step 2:** `docker run --rm -v "$PWD/website:/docs" -w /docs python:3.12-slim sh -c "pip install -q -r requirements.txt && mkdocs build --strict"` läuft fehlerfrei.
- [ ] **Step 3: Commit** `docs: Hinweisseiten`
