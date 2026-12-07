# Mitglieder und Login-Regeln Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gruppenfreigaben werden zu Login-Regeln (Merkmal + Werte oder „Alle Uni-Konten“) auf der Seite Mitglieder; die Redaktion verschwindet aus Auswahl und Texten.

**Architecture:** Neues Modell `organizers.LoginRule` ersetzt `GroupGrant` (Daten-Migration, danach `GroupGrant` gelöscht). Die Prüfung, für welche Veranstalter jemand per Regel anlegen darf, liest alle Regeln in einer Abfrage und vergleicht in Python mit `user.claims`. Neue API `/api/manage/organizers/<slug>/rules/`; das Frontend zeigt die Regeln als Abschnitt der Seite Mitglieder, die Seite „Gruppen“ entfällt.

**Tech Stack:** Django 5.2/DRF, React 18 + react-router, Tailwind, vitest (ohne DOM), docker compose.

**Spec:** `docs/superpowers/specs/2026-12-07-ticketbar-login-rules-design.md`

## Global Constraints

- SPDX-Header (`Apache-2.0`, `Copyright 2026 Universität Osnabrück (virtUOS)`) in jeder neuen Quelldatei.
- Fehler der Verwaltungs-API immer `{"code", "fields"?}` (`manage/errors.py`); Feldfehler-Codes: `required`, `duplicate`, `invalid`, `max_length`.
- UI-Texte: Englisch als i18n-Key, Deutsch in `frontend/src/locales/de/translation.json`; Fehler im UI nur über `errorText`/`ErrorNote`; Rückfragen nur per `useConfirm()`, nie `window.confirm/alert/prompt`.
- Jede Seite hat `intro` am `PageHeader`.
- Eine Regel gibt **nur** das Recht, Veranstaltungen anzulegen – keine Mitgliedschaft, keine Sicht auf die Seite Mitglieder, kein Aufnehmen anderer.
- Regeln gelten nur für Uni-Konten (`user.subject` gesetzt); Systemadmins dürfen ohnehin alles.
- Gruppen-Merkmal = `basicbar_auth.conf.get("OIDC_GROUPS_CLAIM")` (heute `groups`); für dieses Merkmal gilt die Normalisierung `strip()` + `strip("/")` auf Regel- und Login-Seite. Andere Merkmale: nur `strip()`, exakter Vergleich.
- Rollen im Angebot (API und UI): `member` und `admin`; Einladungen nur `member`. `editor` bleibt als Modellwert erhalten.
- Deutsche Begriffe (seit PR #28): der Veranstalter heißt „Einrichtung“, der Bereich `/einrichtung` heißt „Verwaltung“, Texte geschlechtsneutral; Rollen im Deutschen „Mitglied“ und „Admin“.
- `package-lock.json` nicht durch npm umschreiben lassen; basicbar-Pakete nie lokal patchen.

## Review Focus

1. Merkmal im Login als Text, als Liste, fehlend, oder mit Nicht-Text-Elementen (Zahl, dict, null) – nie ein Absturz; Text und Liste entscheiden gleich (Task 1, `test_rule_matching_shapes`).
2. Gruppen mit Schrägstrichen im Login (`/virtUOS/`) treffen die Regel `virtUOS` (Task 1, `test_groups_claim_normalized`).
3. Lokale Konten ohne `subject` treffen auch „Alle Uni-Konten“ nicht (Task 1, `test_local_account_never_matches`).
4. Wer nur per Regel anlegen darf, bekommt auf `…/rules/` und `…/members/` 404 (Task 1, `test_rule_only_user_cannot_list_rules`).
5. Alte Einladung mit Rolle `editor`, nach der Migration angenommen, ergibt `member` (Task 2, `test_editor_invitation_migrated`).

---

### Task 1: Login-Regeln im Backend (Modell, Migration, Prüfung, API)

**Files:**
- Modify: `backend/organizers/models.py` (`GroupGrant` → `LoginRule`)
- Create: `backend/organizers/migrations/0006_loginrule.py`, `0007_grants_to_rules.py` (Daten, mit Rückweg), `0008_delete_groupgrant.py`
- Create: `backend/organizers/rules.py` (reine Prüfung)
- Modify: `backend/accounts/roles.py` (`creatable_organizers`)
- Modify: `backend/manage/serializers/organizers.py`, `backend/manage/views/organizers.py`, `backend/manage/urls.py`
- Modify: `backend/events/management/commands/seed_demo.py` (statt `group="*"` eine Regel `all_accounts=True`)
- Test: `backend/organizers/tests.py`, `backend/accounts/test_roles.py`, `backend/manage/tests/test_organizers.py` (alle `GroupGrant`-Verwendungen umstellen; `GrantsTests` → `RulesTests`)

**Interfaces:**
- Produces: Modell `LoginRule(organizer FK related_name="login_rules" CASCADE, all_accounts: bool default False, claim_key: CharField(255, blank), claim_values: JSONField(list, default=list))`.
- Produces: `organizers.rules.claim_values_of(claims: dict | None, key: str) -> frozenset[str]` und `organizers.rules.rule_matches(rule_all: bool, key: str, values: list[str], claims: dict | None) -> bool`; `organizers.rules.normalize_value(key: str, value: str) -> str`.
- Produces: `accounts.roles.rule_organizer_ids(user) -> set[int]` (eine Abfrage über alle Regeln).
- Produces API (Task 3 nutzt sie):
  - `GET /api/manage/organizers/<slug>/rules/` – jedes Mitglied der Einrichtung (`get_organizer_for_member`) und Admins → `{"groups_claim": "groups", "rules": [{"id", "all_accounts", "claim_key", "claim_values"}]}`, „Alle Uni-Konten“ zuerst, dann nach `claim_key`, `pk`.
  - `POST …/rules/` – nur Admin. Body `{"all_accounts": true}` **oder** `{"claim_key": "...", "claim_values": ["..."]}` → 201 mit der Regel.
  - `DELETE …/rules/<id>/` – nur Admin → 204; fremde/unbekannte id 404.
  - Die alten Routen `…/grants/` entfallen.

- [ ] **Step 1: Tests schreiben** (`organizers/tests.py`, Klasse `RuleMatchingTests`, ohne DB wo möglich)

```python
def test_rule_matching_shapes(self):
    k = "eduPersonAffiliation"
    self.assertTrue(rule_matches(False, k, ["employee"], {k: "employee"}))
    self.assertTrue(rule_matches(False, k, ["employee"], {k: ["student", "employee"]}))
    self.assertFalse(rule_matches(False, k, ["employee"], {}))
    self.assertFalse(rule_matches(False, k, ["employee"], None))
    self.assertFalse(rule_matches(False, k, ["employee"], {k: {"x": 1}}))
    self.assertTrue(rule_matches(False, k, ["7"], {k: [7, None, {"a": 1}]}))
    self.assertFalse(rule_matches(False, k, ["Employee"], {k: "employee"}))  # exakt
    self.assertTrue(rule_matches(True, "", [], {}))

def test_groups_claim_normalized(self):
    self.assertTrue(rule_matches(False, "groups", ["virtUOS"], {"groups": ["/virtUOS/"]}))
    self.assertEqual(normalize_value("groups", " /a/b/ "), "a/b")
    self.assertEqual(normalize_value("dept", " /a/ "), "/a/")
```

In `accounts/test_roles.py` (bestehende Grant-Tests umstellen, plus):

```python
def test_local_account_never_matches(self):
    LoginRule.objects.create(organizer=self.hoi, all_accounts=True)
    # Nutzer ohne subject
    self.assertNotIn(self.hoi, creatable_organizers(self.local_user))

def test_creatable_via_claim_rule(self):
    LoginRule.objects.create(organizer=self.hoi, claim_key="eduPersonAffiliation",
                             claim_values=["employee", "faculty"])
    # OIDC-Nutzer mit claims={"eduPersonAffiliation": "faculty"} → HOI enthalten;
    # mit "student" → nicht enthalten
```

Plus: `creatable_organizers` braucht für beliebig viele Regeln eine konstante Zahl Abfragen (`assertNumQueries` mit 1 und 5 Regeln gleich).

In `manage/tests/test_organizers.py`, `RulesTests`:
- Admin `POST {"claim_key": "groups", "claim_values": [" /virtUOS/ ", "virtUOS", "zfw"]}` → 201, gespeichert `["virtUOS", "zfw"]` (normalisiert, ohne Doppelte, Reihenfolge der ersten Nennung).
- `POST {"all_accounts": true}` zweimal → zweites 400 `{"code": "invalid", "fields": {"all_accounts": ["duplicate"]}}`.
- Gleiche Wertemenge in anderer Reihenfolge → 400 `fields.claim_values == ["duplicate"]`.
- `{"claim_key": "groups", "claim_values": []}` und `["  "]` → `claim_values: ["required"]`; `{"claim_key": " ", "claim_values": ["x"]}` → `claim_key: ["required"]`; `claim_values` kein Liste oder Elemente keine Texte → `claim_values: ["invalid"]`; mehr als 50 Werte oder ein Wert über 255 Zeichen → `claim_values: ["max_length"]`.
- Bei `all_accounts: true` werden `claim_key`/`claim_values` ignoriert und leer gespeichert.
- Mitglied (`member`) darf `GET` (200), aber `POST`/`DELETE` → 403 bzw. 404 wie bei anderen Admin-Aktionen dieses Views (vorhandenes Muster von `get_organizer_for_admin` übernehmen).
- `test_rule_only_user_cannot_list_rules`: Nutzer, der nur per Regel anlegen darf → `GET …/rules/` 404 und `GET …/members/` 404.
- `GET` liefert `groups_claim` = `"groups"` und „Alle Uni-Konten“ zuerst.

Migrationstest (in `organizers/tests.py`, mit `MigrationExecutor` von 0005 → 0008): Grants `*` und `/hoi/orga/` werden zu `all_accounts=True` und `claim_key="groups", claim_values=["hoi/orga"]`; Rückweg 0008 → 0005 stellt beide Grants wieder her (Regeln mit anderem Merkmal entfallen beim Rückweg).

- [ ] **Step 2: Tests laufen lassen, sie scheitern**

Run: `docker compose exec backend python manage.py test organizers accounts manage.tests.test_organizers`
Expected: FAIL (ImportError `LoginRule` / `organizers.rules`)

- [ ] **Step 3: Implementieren**

`rules.py` rein (kein ORM). `claim_values_of`: Text → `{normalize(text)}`; Liste/Tupel → normalisierte Elemente, die `str` oder `int` (nicht `bool`) sind, als `str`; sonst leer; leere Strings verworfen. `rule_organizer_ids`: `[]`/`set()` ohne aktives OIDC-Konto; sonst `LoginRule.objects.values_list("organizer_id", "all_accounts", "claim_key", "claim_values")` und `rule_matches`. `creatable_organizers`: `Q(memberships__user=user) | Q(pk__in=rule_organizer_ids(user))`. `groups_of` bleibt (anderweitig genutzt? prüfen; sonst entfernen). Die Daten-Migration liest das Gruppen-Merkmal über `basicbar_auth.conf.get("OIDC_GROUPS_CLAIM")`. Doppelprüfung in der Serializer-Validierung über `frozenset(values)`; `IntegrityError` braucht es nicht (keine DB-Unique-Constraint auf JSON).

- [ ] **Step 4: Tests laufen, alle grün; ruff sauber**

Run: `docker compose exec backend python manage.py test` und `docker compose exec backend sh -c "pip install -q ruff==0.14.14 && ruff check ."`
Expected: OK, `All checks passed!`

- [ ] **Step 5: Migrationen in der Dev-DB anwenden und committen**

```bash
docker compose exec backend python manage.py migrate
git add backend && git commit -m "feat: Login-Regeln statt Gruppenfreigaben"
```

---

### Task 2: Redaktion im Backend ausblenden

**Files:**
- Create: `backend/organizers/migrations/0009_editor_to_member.py` (Daten: `Membership` und `OrganizerInvitation` mit `role="editor"` → `"member"`; Rückweg: nichts tun)
- Modify: `backend/manage/views/members.py` (erlaubte Rollen), `backend/mailing/invitations.py` (`_organizer_role_label` ohne `editor`)
- Test: `backend/manage/tests/test_members.py`, `backend/organizers/tests.py`, `backend/accounts/test_roles.py` (Schleifen über `("member", "editor")` auf `("member",)` kürzen, wo sie Angebote prüfen; Rang-Tests in `organizers/invitations.py` dürfen `editor` behalten)

**Interfaces:**
- Consumes: Migration 0008 aus Task 1 (Abhängigkeit der neuen Migration).
- Produces: `POST …/members/` akzeptiert `role` ∈ {`member`, `admin`} beim Hinzufügen und nur `member` beim Einladen; `PATCH`/Rollenänderung ∈ {`member`, `admin`}. `editor` → 400 `{"code": "invalid", "fields": {"role": ["invalid"]}}`.

- [ ] **Step 1: Tests schreiben**
  - `test_editor_role_rejected`: Admin fügt mit `role: "editor"` hinzu, lädt mit `role: "editor"` ein, ändert eine Rolle auf `editor` → jeweils 400 mit `fields.role == ["invalid"]`.
  - `test_admin_invite_rejected_or_member_only`: Einladung mit `role: "admin"` bleibt abgelehnt (heutiges Verhalten prüfen und beibehalten).
  - `test_editor_invitation_migrated` (Migrationstest 0008 → 0009): Mitgliedschaft und offene Einladung mit `editor` sind danach `member`.
- [ ] **Step 2: Laufen lassen, scheitern** – `docker compose exec backend python manage.py test manage.tests.test_members organizers`
- [ ] **Step 3: Implementieren** (erlaubte Werte als Konstanten in `members.py`, z. B. `ADD_ROLES = ("member", "admin")`, `INVITE_ROLES = ("member",)`)
- [ ] **Step 4: Alle Backend-Tests und ruff grün** (Befehle wie Task 1); `python manage.py migrate`; `python manage.py mail_samples` läuft ohne Fehler.
- [ ] **Step 5: Commit** – `git commit -m "feat: Redaktion ausgeblendet, bestehende werden Mitglied"`

---

### Task 3: Frontend – Regeln auf der Seite Mitglieder, Gruppen-Seite entfällt, Redaktion raus

**Files:**
- Create: `frontend/src/lib/loginRules.ts` + `loginRules.test.ts`
- Create: `frontend/src/pages/setup/LoginRules.tsx` (Abschnitt + Dialog)
- Delete: `frontend/src/pages/setup/Groups.tsx`
- Modify: `frontend/src/api/types.ts` (`GroupGrant` → `LoginRule`, `LoginRuleList`), `frontend/src/api/manage.ts` (`listLoginRules`, `createLoginRule`, `deleteLoginRule`; Grant-Funktionen weg)
- Modify: `frontend/src/pages/setup/Members.tsx` (Abschnitte „Personen“ und „Per Login-Regel“, neues Intro, ROLE_HINTS ohne `editor`), `SetupShell.tsx` (Reiter „Gruppen“ weg), `SetupHome.tsx` (Link weg), `frontend/src/main.tsx` (Route `einrichtung/:org/gruppen` → `<Navigate to="../mitglieder" replace />` oder gleichwertig mit Org-Slug), `frontend/src/lib/members.ts` (+ Test: `roleOptions` ohne `editor`)
- Modify: `frontend/src/locales/de/translation.json` (neue Keys; verwaiste Keys von Groups.tsx und Redaktion entfernen)

**Interfaces:**
- Consumes: API aus Task 1 (`{"groups_claim", "rules": [...]}`), Rollen aus Task 2.
- Produces: `type LoginRule = { id: number; all_accounts: boolean; claim_key: string; claim_values: string[] }`; `ruleLabel(rule: LoginRule, groupsClaim: string, t: TFunction) -> string`; `parseValues(text: string) -> string[]` (trennt an Komma und Zeilenumbruch, trimmt, verwirft Leeres, entfernt Doppelte, Reihenfolge der ersten Nennung).

- [ ] **Step 1: Tests schreiben** (`loginRules.test.ts`, `t` als Identität mit Interpolation wie in vorhandenen Tests)
  - `ruleLabel({all_accounts: true, …}, "groups", t)` → `"All university accounts"`.
  - `ruleLabel({claim_key: "groups", claim_values: ["virtUOS"]}, "groups", t)` → `"Groups is virtUOS"`.
  - `ruleLabel({claim_key: "eduPersonAffiliation", claim_values: ["employee", "faculty"]}, "groups", t)` → `"eduPersonAffiliation is employee or faculty"` (Werte mit `" or "` bzw. übersetztem „oder“ verbunden; Key `"{{claim}} is {{values}}"`, Verbindung `t(" or ")` → `" oder "`).
  - `parseValues(" a, b\nb ,, c ")` → `["a", "b", "c"]`.
  - `members.test.ts`: `roleOptions("admin", "add")` → `["member", "admin"]`; `roleOptions("admin", "invite")` → `["member"]`.
- [ ] **Step 2: Laufen lassen, scheitern** – `docker compose exec frontend npm test`
- [ ] **Step 3: Implementieren**
  - Abschnitt „Per Login-Regel“ (`People`/`Personen` und `Per login rule`/`Per Login-Regel` als Überschriften `h2`) unter der Personenliste; Erklärung: EN „Everyone whose university login matches one of these rules may create events for this organizer. A rule does not make anyone a member.“ / DE „Alle, deren Uni-Login eine dieser Regeln erfüllt, dürfen für diese Einrichtung Veranstaltungen anlegen. Mitglied wird dadurch niemand.“
  - Leerzustand: EN „No rule yet. Only the people listed above may create events.“ / DE „Noch keine Regel. Nur die oben genannten Personen dürfen Veranstaltungen anlegen.“
  - Tabelle: Regeltext (`ruleLabel`), bei „Alle Uni-Konten“ `Badge tone="warn"`; Entfernen nur für Admins mit `useConfirm` (EN „Remove this rule?“ / DE „Diese Regel entfernen?“, Text: bestehende Formulierung „Its members can no longer create new events …“ sinngemäß: EN „People who match only this rule can no longer create new events for this organizer. Existing events and teams stay unchanged.“ / DE „Wer nur diese Regel erfüllt, kann keine neuen Veranstaltungen für diese Einrichtung mehr anlegen. Bestehende Veranstaltungen und Teams bleiben unverändert.“).
  - Knopf „Add rule“/„Regel hinzufügen“ nur für Admins. Dialog: Radiogruppe „Login attribute“/„Login-Merkmal“ (Vorgabe) und „All university accounts“/„Alle Uni-Konten“. Bei Merkmal: Feld „Attribute“/„Merkmal“ (vorbelegt mit `groups_claim`, Hinweis EN „Name of the attribute as the university login sends it, e.g. “eduPersonAffiliation”. Preset: the groups.“ / DE „Name des Merkmals, wie der Uni-Login es mitschickt, z. B. „eduPersonAffiliation“. Vorbelegt: die Gruppen.“) und Textfeld „Values“/„Werte“ (Hinweis EN „One or more values, separated by commas or line breaks. The rule applies if the attribute contains one of them.“ / DE „Ein oder mehrere Werte, getrennt durch Komma oder Zeilenumbruch. Die Regel trifft zu, wenn das Merkmal einen davon enthält.“). Bei „Alle Uni-Konten“ vor dem Speichern die vorhandene Rückfrage (Titel „Allow all university accounts?“), Text angepasst ohne `*`: EN „Every account of the university login may then create events for this organizer.“ / DE „Dann darf jedes Konto des Uni-Logins Veranstaltungen für diese Einrichtung anlegen.“ Feldfehler über `ErrorNote shownFields={["claim_key","claim_values","all_accounts"]}` und `fieldError`.
  - Neues Intro der Seite: EN „Who may create events here: individual people, and everyone a login rule applies to. Members can add further people. Admins manage venues, members and rules and see all events.“ / DE „Wer hier Veranstaltungen anlegen darf: einzelne Personen und alle, auf die eine Login-Regel zutrifft. Mitglieder können weitere Personen aufnehmen. Admins verwalten Orte, Mitglieder und Regeln und sehen alle Veranstaltungen.“
  - ROLE_HINTS admin: EN „Admins manage venues, members and rules and see all events of the organizer.“; `editor`-Eintrag für eine bestehende Anzeige behalten (Typ `MemberRole` bleibt), aber nirgends angeboten.
- [ ] **Step 4: Prüfen** – `docker compose exec frontend npx tsc -b`, `npm test`, `npm run check:dialogs`, `npm run check:bundle` grün; im Browser (`admin-demo`/`demo`, localhost) `/einrichtung/hoi/mitglieder` zeigt beide Abschnitte, Regel anlegen/entfernen, `/einrichtung/hoi/gruppen` leitet um.
- [ ] **Step 5: Commit** – `git commit -m "feat: Login-Regeln auf der Seite Mitglieder, Gruppen-Seite entfällt"`

---

### Task 4: Anleitung

**Files:**
- Modify: `website/anleitung/einrichtung.md`, `website/anleitung/zugang.md`, `website/anleitung/index.md` (Zeile „Redaktion und Mitglied, Gruppenfreigaben“), `website/installation.md` (Zeilen 44–45: Claims für Login-Regeln, nicht nur Gruppen)

- [ ] **Step 1:** Gruppenfreigaben und Redaktion durch Personen und Login-Regeln ersetzen: Abschnitte „Personen“ und „Per Login-Regel“, Beispiel „eduPersonAffiliation ist employee oder faculty“, „Alle Uni-Konten“, eine Regel gibt nur das Anlegen. Pfadangaben „Verwaltung › Mitglieder“.
- [ ] **Step 2:** `grep -rn "Redaktion\|Gruppenfreigabe\|gruppen" website` – nur noch Treffer, die nichts mit Rollen zu tun haben (Web-Redaktion, Empfängergruppen).
- [ ] **Step 3:** `docker compose exec backend sh -c "cd /website 2>/dev/null || true"` entfällt – Prüfung wie bisher: `mkdocs build --strict` (Weg wie im letzten Plan: `pipx run --spec mkdocs-material mkdocs build --strict -f website/../mkdocs.yml` bzw. der im Repo dokumentierte Befehl) grün.
- [ ] **Step 4: Commit** – `git commit -m "docs: Anleitung zu Mitgliedern und Login-Regeln"`
