# ticketBAR Plan 1e – Mitglieder einer Einrichtung Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Jeder Veranstalter („Einrichtung“) bekommt eine Mitgliederliste mit
den Stufen Admin / Redaktion / Mitglied; Mitglieder legen Veranstaltungen an
und nehmen weitere Personen auf – direkt über die Personensuche oder per
Einladungslink (14 Tage).

**Architecture:** Neues Modell `organizers.Membership` ersetzt
`OrganizerAdmin` (Datenmigration: jeder Admin wird `Membership(role=admin)`);
`accounts/roles.py` liest Admin-Recht und Anlege-Recht daraus, `GroupGrant`
bleibt. `organizers.OrganizerInvitation` folgt `events.TeamInvitation`; die
vorhandenen Endpunkte `invitations/<token>/` und `…/accept/` bedienen beide
Arten. Die Verwaltungs-API ersetzt `organizers/<slug>/admins/` durch
`…/members/` und `…/invitations/`; im Frontend wird die Seite „Admins“ zu
„Mitglieder“ und ist für alle Mitglieder erreichbar.

**Tech Stack:** Django/DRF, React 18 + Tailwind, Vitest.

**Spec:** `docs/superpowers/specs/2026-11-26-ticketbar-mitglieder-design.md`
(Grundlage: `docs/superpowers/specs/2026-11-24-ticketbar-design.md` §5, §6.8).

## Global Constraints

- Alle Konventionen aus `CLAUDE.md` (SPDX, i18n en-Key + de, `errorText`, `useConfirm`, keine Browser-Dialoge, **GET ändert nie Zustand**, Fehler `{"code","fields"?}`, `intro` am `PageHeader`).
- Stufen: `admin`, `editor` („Redaktion“), `member` („Mitglied“). Einladungen nur als `editor` oder `member`, **nie `admin`**.
- **Anti-Ziel:** Niemand verliert Rechte durch die Migration; `GroupGrant` unverändert.
- **Anti-Ziel:** Mitgliedschaft allein gibt keinen Zugriff auf Veranstaltungen oder Teilnehmerdaten – nur Admin-Stufe (alle Veranstaltungen des Veranstalters) oder Team.
- **Anti-Ziel:** Ohne Admin-Recht kein Weg zur Stufe `editor`/`admin` (weder für sich noch für andere).
- Mitgliedschaften und Annahmen nur für OIDC-Konten (`subject` gesetzt); Systemadmins dürfen alles wie ein Admin.
- Einladung gültig **14 Tage**; höchstens **eine offene Einladung je (Veranstalter, Adresse)**; Mail-Schlüssel **`org-invite:<pk>`**, beim erneuten Senden **`org-invite:<pk>:<resent_count>`**.
- Aufräumen: angenommene/abgelaufene Einladungen **30 Tage** nach Annahme bzw. Ablauf löschen, ihre Mails mit.
- Letzte Admin-Person: weder entfernen, herabstufen noch austreten → **409 `last_admin`**, außer durch Systemadmin.
- Git: Branch `feature/plan-1e-mitglieder` (existiert, Spec committet); Dateien explizit stagen; Commit-Trailer `Co-Authored-By:` mit dem ausführenden Modell.

## Review Focus

1. **Zwei Admins entfernen sich gleichzeitig gegenseitig** (oder stufen sich herab) – genau eine Anfrage scheitert mit `last_admin`, nie null Admins. → Sperre des Veranstalters per `select_for_update()`; Test in Task 2 (`test_last_admin_guard_covers_demote_and_leave`).
2. **Person ist schon Admin und nimmt eine Mitglieds-Einladung an** – Stufe bleibt Admin, Einladung gilt als angenommen. → Test in Task 3 (`test_accept_never_downgrades`).
3. **Mitglied versucht, über Umwege höher zu stufen**: `POST members` mit `role=editor`, `PATCH` der eigenen Stufe, Einladung als `editor`, erneutes Senden einer fremden Einladung. → alles 403; Test in Task 2 (`test_member_cannot_escalate`).
4. **Ein Mitglied wird entfernt, seine offenen Einladungen gelten noch** – sonst kämen Leute in seinem Namen hinein. → offene Einladungen der entfernten Person werden mit gelöscht (wie beim Team); Test in Task 2 (`test_remove_withdraws_open_invitations_of_removed`).
5. **Eingeladene Adresse gehört schon einem Mitglied, in anderer Schreibweise** (`Anna@Uni-Osnabrueck.de`) – 409 `already_member`, keine Mail. → Test in Task 2 (`test_invite_existing_member_case_insensitive`).

---

## Dateistruktur

```
backend/
  organizers/models.py               # Membership, OrganizerInvitation; OrganizerAdmin entfällt
  organizers/migrations/0004_…       # Modelle + Datenmigration + DeleteModel OrganizerAdmin
  organizers/invitations.py          # purge_old(now) für tick
  organizers/tests.py
  accounts/roles.py, accounts/views.py (whoami: member_organizers)
  manage/permissions.py              # get_organizer_for_member, membership_role
  manage/views/members.py            # neu: Mitglieder + Einladungen
  manage/views/organizers.py         # Admin-Views entfallen; Serializer liefert role
  manage/views/team.py               # Info/Accept für beide Arten
  manage/serializers/organizers.py, manage/urls.py, manage/errors.py (Doku der Codes)
  mailing/invitations.py, mailing/send.py (delete_mails), templates/mailing/organizer_invitation.txt
  registrations/retention.py         # nutzt mailing.send.delete_mails
  common/management/commands/tick.py # Schritt organizer_invitations
  events/management/commands/seed_demo.py, alle Tests mit OrganizerAdmin
frontend/src/
  api/types.ts, api/manage.ts, session.ts (+ test), main.tsx
  pages/setup/Members.tsx (ersetzt OrganizerAdmins.tsx), SetupShell.tsx, SetupHome.tsx
  components/Nav.tsx, components/RequireRole.tsx, pages/AcceptInvitation.tsx
  lib/errors.ts, lib/members.ts (+ test), locales/de/translation.json
```

---

### Task 1: Datenmodell, Migration und Rollen

**Files:**
- Modify: `backend/organizers/models.py`, `backend/organizers/tests.py`, `backend/accounts/roles.py`, `backend/accounts/test_roles.py`, `backend/accounts/views.py`, `backend/accounts/tests.py`, `backend/manage/permissions.py`, `backend/events/management/commands/seed_demo.py`, `backend/common/tests/test_tick.py`, alle Tests, die `OrganizerAdmin` anlegen (`grep -rn OrganizerAdmin backend`)
- Create: `backend/organizers/migrations/0004_membership.py` (Name frei), Datenmigrationstest in `backend/organizers/tests.py`

**Interfaces:**
- Produces:
  - `organizers.models.Membership(organizer FK→Organizer CASCADE related_name="memberships", user FK→User CASCADE related_name="organizer_memberships", role CharField(choices=Role), added_by FK→User SET_NULL null related_name="+", added_at DateTimeField(default=timezone.now))`, `UniqueConstraint(["organizer","user"], name="unique_membership")`.
  - `Membership.Role(TextChoices)`: `ADMIN="admin"`, `EDITOR="editor"`, `MEMBER="member"`; Klassenattribut `Membership.RANK = {"member": 0, "editor": 1, "admin": 2}`.
  - `organizers.models.OrganizerInvitation` – Felder wie `events.TeamInvitation` (`email`, `token` unique Default `secrets.token_urlsafe(32)`, `invited_by`, `created_at`, `expires_at`, `resent_count`, `accepted_at`, `accepted_by`, `accepted_email`, `VALID_DAYS = 14`, `save()` setzt `expires_at`, `is_expired(at=None)`), dazu `organizer FK CASCADE related_name="invitations"` und `role` (choices nur `editor`/`member`).
  - `OrganizerAdmin` entfällt. Migration in einer Datei: `CreateModel` × 2 → `RunPython(admins_to_memberships, memberships_to_admins)` → `DeleteModel("OrganizerAdmin")`. Rückwärts legt sie aus `role=admin` wieder `OrganizerAdmin` an.
  - `accounts.roles`:
    - `is_organizer_admin(user, organizer)` – Systemadmin oder `Membership(role=admin)`.
    - `membership_role(user, organizer) -> str | None` – Stufe oder `None`; Systemadmins: eigene Stufe oder `"admin"`.
    - `creatable_organizers(user)` – wie bisher, aber `Q(memberships__user=user)` (jede Stufe) statt Admins.
    - `admin_organizers(user)` – `filter(memberships__user=user, memberships__role="admin")` (in **einem** `filter`-Aufruf, damit es derselbe Join ist).
    - `member_organizers(user)` – Veranstalter mit Mitgliedschaft jeder Stufe (Systemadmins: nur echte Mitgliedschaften).
    - `can_manage_event` / `managed_events` – `Q(team__user=user) | Q(organizer__memberships__user=user, organizer__memberships__role="admin")`.
  - `role_payload(user)` (whoami) zusätzlich `"member_organizers": [{"slug","name","role"}]`, sortiert nach Name; Gäste `[]`.
  - `manage.permissions.get_organizer_for_member(user, slug) -> tuple[Organizer, str]` – Veranstalter und Stufe; unsichtbar → 404, sichtbar ohne Mitgliedschaft (z. B. nur `GroupGrant`) → 403.
  - `seed_demo`: `admin-demo` wird `Membership(role=admin)`, `demo` zusätzlich `Membership(role=member)` bei HOI (idempotent, `get_or_create`).

- [ ] **Step 1: Failing tests**
  - `organizers/tests.py`: `test_membership_unique`, `test_invitation_expires_after_14_days`, `test_migration_turns_admins_into_admin_memberships` (Migration per `MigrationExecutor` von `0003` nach `0004`: zwei `OrganizerAdmin` → zwei `Membership(role="admin", added_by=None)`).
  - `accounts/test_roles.py`: bestehende Tests auf `Membership(role="admin")` umstellen; neu `test_member_and_editor_may_create_but_are_not_admin`, `test_member_without_team_cannot_manage_event` (Anti-Ziel), `test_admin_membership_manages_all_events`, `test_local_account_membership_grants_nothing` (ohne `subject` → `creatable_organizers` leer), `test_member_organizers_lists_role`.
  - `accounts/tests.py`: whoami enthält `member_organizers == [{"slug":"hoi","name":"HOI","role":"member"}]`.
- [ ] **Step 2:** `docker compose exec backend python manage.py test organizers accounts` → FAIL.
- [ ] **Step 3:** Modelle, Migration (`makemigrations` + RunPython ergänzen), Rollen, whoami, Permission-Helfer, Seed; alle `OrganizerAdmin`-Stellen in Tests auf `Membership.objects.create(..., role="admin")` umstellen. Die alten Views `OrganizerAdmin*View` bleiben vorerst, lesen aber `organizer.memberships.filter(role="admin")` (Task 2 ersetzt sie).
- [ ] **Step 4:** volle Backend-Suite, `ruff check .`, `makemigrations --check` → grün.
- [ ] **Step 5:** Commit `feat(organizers): Mitgliedschaften statt Admin-Liste`.

---

### Task 2: Verwaltungs-API für Mitglieder und Einladungen

**Files:**
- Create: `backend/manage/views/members.py`, `backend/manage/tests/test_members.py`, `backend/mailing/templates/mailing/organizer_invitation.txt`
- Modify: `backend/manage/urls.py`, `backend/manage/views/organizers.py` (Admin-Views und `AdminAddSerializer` entfernen), `backend/mailing/send.py`, `backend/registrations/retention.py`, `backend/manage/serializers/organizers.py`, `backend/mailing/invitations.py`, `backend/manage/tests/test_organizers.py` (Admin-Tests nach `test_members.py` überführen), `backend/locale/de/LC_MESSAGES/django.po` (+ `.mo`)

**Interfaces:**
- Consumes: Task 1 (`Membership`, `OrganizerInvitation`, `get_organizer_for_member`, `is_admin_of`).
- Produces (alle unter `/api/manage/organizers/<slug>/`, Zugriff über `get_organizer_for_member`; Systemadmins zählen als Admin):
  - `GET members/` → `{"my_role": str, "members": [Member], "invitations": [Invitation]}`. `Member = {user_id, name, email, role, added_by: name|null, added_at, is_self}`; `email` maskiert (`masked_user_entry`), außer für Admins und beim eigenen Eintrag. `Invitation = {id, email, role, invited_by: name|null, created_at, expires_at, can_manage}`; nur offene (nicht angenommen, nicht abgelaufen); `email` maskiert für Nicht-Admins, außer bei eigenen Einladungen; nie das Token. Sortierung Mitglieder nach Nachname/Vorname/Username, Einladungen nach `created_at`.
  - `POST members/` mit `{"user_id": int, "role"?: str}` **oder** `{"email": str, "role"?: str}` (genau eins, sonst 400 `user_id_or_email` wie `team._parse_body` – den Helfer dorthin verschieben oder importieren). `role` Standard `"member"`; unbekannt → 400 `fields.role=["invalid"]`.
    - Direkt: Nicht-Admin mit `role != "member"` → 403. Schon Mitglied → 400 `fields.user_id=["duplicate"]`. Sonst 201 `Member`, `added_by = request.user`.
    - Einladung: `role="admin"` → 400 `fields.role=["invalid"]`; Nicht-Admin mit `role="editor"` → 403. Adresse (case-insensitiv) gehört einem aktiven Mitglied → 409 `already_member`. Offene Einladung derselben Adresse: stammt sie von jemand anderem und fragt kein Admin → 409 `already_invited` (keine Mail, keine Übernahme); sonst wiederverwenden: `resent_count += 1`, `expires_at = now + 14 Tage`, `invited_by = request.user`, Stufe bleibt, 200. Keine offene → neu, 201. Unter `select_for_update()` des Veranstalters; Mail **nach** dem Commit.
  - `PATCH members/<user_id>/` `{"role"}` – nur Admins (sonst 403); unter `select_for_update()` des Veranstalters; unbekanntes Mitglied 404; Herabstufen der letzten Admin-Person → 409 `last_admin` (außer Systemadmin). Antwort `Member`.
  - `DELETE members/<user_id>/` – Admins jede Person, alle anderen nur sich selbst (sonst 403); unter `select_for_update()` des Veranstalters; letzte Admin-Person → 409 `last_admin` (außer Systemadmin); löscht im selben Schritt die offenen Einladungen, die diese Person verschickt hat, samt ihrer Mails. Teammitgliedschaften bleiben. 204.
  - `DELETE invitations/<id>/` und `POST invitations/<id>/resend/` – Admins alle, andere nur eigene (`invited_by == user`) → sonst 403; angenommene/abgelaufene/unbekannte → 404. Zurückziehen löscht auch die Mails (`delete_mails("org-invite", [pk])`). Erneut senden wie Wiederverwenden oben, 200 `Invitation`.
  - `added_by`/`invited_by` (Namen) werden für Nicht-Admins wie `name` in `masked_user_entry` maskiert, wenn sie eine Adresse sind.
  - `mailing.send.delete_mails(prefix: str, pks: Iterable[int]) -> None` – die bisherige `_delete_mails` aus `registrations/retention.py` hierher verschoben (Verhalten unverändert: exakter pk, `prefix:pk` und `prefix:pk:n`); `retention.py` nutzt sie.
  - Löschen eines Veranstalters (`OrganizerDetailView.delete`) löscht vorher die `org-invite`-Mails seiner Einladungen.
  - `OrganizerSerializer` zusätzlich `role` (Stufe des Anfragenden oder `null`; Systemadmin ohne Mitgliedschaft `"admin"`), Kontext `roles: {pk: role}` neben `admin_ids`.
  - `mailing.invitations.send_organizer_invitation(invitation, inviter)` – Schlüssel s. Global Constraints; Betreff „Einladung: {{organizer}} in ticketBAR“ (en-Key `Invitation: %(organizer)s in ticketBAR`); Text nennt Veranstalter, einladende Person, Stufe, Link `invitation_url(invitation)`, Ablaufdatum; Antwort an die einladende Person (sonst `organizer.contact_email`). Template analog `team_invitation.txt`.
  - `organizers/<slug>/admins/…` entfällt.
- Neue Fehlercodes `already_member` (409), `already_invited` (409).

- [ ] **Step 1: Failing tests** `test_members.py`:
  - Sichtbarkeit: `test_list_requires_membership` (Gruppenfreigabe ohne Mitgliedschaft 403, fremder Veranstalter 404, Systemadmin 200), `test_list_masks_for_non_admins` (eigener Eintrag und eigene Einladung unmaskiert).
  - Hinzufügen: `test_admin_adds_with_any_role`, `test_member_adds_member`, `test_member_cannot_escalate` (Review Focus 3: `POST role=editor` direkt und per Mail, `PATCH` eigene Stufe, `resend` und `DELETE` fremder Einladung → je 403; `POST email` an eine Adresse mit fremder offener Einladung → 409 `already_invited`, `invited_by` unverändert), `test_add_duplicate`, `test_add_local_account_rejected` (ohne `subject` → 400 `user_id`).
  - Einladen: `test_invite_sends_mail_with_key` (`SentMail.key == f"org-invite:{pk}"`, Link enthält Token), `test_reinvite_renews_and_resends` (200, `org-invite:<pk>:1`, `expires_at` neu), `test_invite_admin_role_invalid`, `test_invite_existing_member_case_insensitive` (Review Focus 5), `test_expired_invitation_not_reused` (neue Einladung, 201).
  - Stufen/Entfernen: `test_admin_changes_role`, `test_last_admin_guard_covers_demote_and_leave` (Review Focus 1: Entfernen, Herabstufen, Austreten der letzten Admin-Person → 409; Systemadmin darf), `test_member_leaves_self`, `test_member_cannot_remove_other`, `test_remove_withdraws_open_invitations_of_removed` (Review Focus 4), `test_removed_member_keeps_team`.
  - Einladungen verwalten: `test_withdraw_own_and_admin_any`, `test_resend_accepted_is_404`, `test_withdraw_deletes_mails` (auch beim Entfernen der einladenden Person und beim Löschen des Veranstalters), `test_list_masks_added_by_address`.
  - Sperre: `test_member_changes_lock_organizer` (prüft per `CaptureQueriesContext`, dass `PATCH`/`DELETE` ein `SELECT … FOR UPDATE` auf den Veranstalter absetzen; Postgres).
  - `test_organizer_list_has_role`.
- [ ] **Step 2:** `manage.py test manage.tests.test_members` → FAIL.
- [ ] **Step 3:** Views, URLs, Serializer-Feld, Mail, Template, Übersetzung (`makemessages`/`compilemessages` wie im Projekt üblich).
- [ ] **Step 4:** volle Backend-Suite, ruff → grün.
- [ ] **Step 5:** Commit `feat(manage): Mitglieder und Einladungen einer Einrichtung`.

---

### Task 3: Einladung annehmen und Aufräumen

**Files:**
- Create: `backend/organizers/invitations.py`
- Modify: `backend/manage/views/team.py` (`InvitationInfoView`, `InvitationAcceptView`), `backend/common/management/commands/tick.py`, `backend/manage/tests/test_team.py` bzw. neue `backend/manage/tests/test_invitation_accept.py`, `backend/common/tests/test_tick.py`, `backend/organizers/tests.py`

**Interfaces:**
- Consumes: Task 1 und 2.
- Produces:
  - `GET invitations/<token>/` sucht erst `TeamInvitation`, dann `OrganizerInvitation`. Antwort Team: bisherige Felder plus `"kind": "team"`. Antwort Veranstalter: `{"kind": "organizer", "organizer": name, "role": str, "expired": bool, "accepted": bool}`. Unbekannt 404. Ändert nichts.
  - `POST invitations/<token>/accept/` (Login, nur OIDC): Team wie bisher, Antwort `{"kind": "team", "event_id"}`. Veranstalter: unter `select_for_update()` der Einladung **und** des Veranstalters (gegen gleichzeitiges `PATCH`); schon von anderer Person angenommen → 409 `invitation_used`; von derselben → idempotent; abgelaufen → 410 `invitation_expired`; sonst `Membership` anlegen bzw. **nur hochstufen** (`Membership.RANK`), `added_by = invitation.invited_by`; Einladung als angenommen markieren (`accepted_email = user.email`). Antwort `{"kind": "organizer", "organizer": slug}`.
  - `organizers.invitations.purge_old(now=None) -> int` – löscht `OrganizerInvitation` mit `accepted_at <= now − 30 Tage` oder (`accepted_at` leer und `expires_at <= now − 30 Tage`) samt Mails `org-invite` (`delete_mails` aus Task 2); gibt die Anzahl zurück.
  - `tick`: neuer Schritt `("organizer_invitations", purge_old)` nach `retention`.
- [ ] **Step 1: Failing tests**
  - `test_info_organizer_kind` (kein Token/keine Adresse in der Antwort), `test_info_team_has_kind`.
  - `test_accept_creates_membership`, `test_accept_never_downgrades` (Review Focus 2: Admin nimmt Mitglieds-Einladung an → bleibt Admin; Mitglied nimmt Redaktions-Einladung an → Redaktion), `test_accept_expired_410`, `test_accept_used_by_other_409`, `test_accept_idempotent_same_user`, `test_accept_local_account_403`, `test_accept_is_post_only` (GET auf `accept/` → 405).
  - `organizers/tests.py`: `test_purge_old_invitations` (29 Tage nach Ablauf bleibt, 31 Tage weg, Mails `org-invite:<pk>` und `org-invite:<pk>:1` weg, Mail einer anderen pk mit gleichem Präfix bleibt).
  - `test_tick.py`: Schrittliste enthält `organizer_invitations`.
- [ ] **Step 2:** Tests → FAIL. **Step 3:** umsetzen. **Step 4:** volle Backend-Suite, ruff → grün.
- [ ] **Step 5:** Commit `feat: Einrichtungs-Einladungen annehmen und aufräumen`.

---

### Task 4: Frontend – Seite „Mitglieder“ und Zugang

**Files:**
- Create: `frontend/src/pages/setup/Members.tsx`, `frontend/src/lib/members.ts`, `frontend/src/lib/members.test.ts`
- Delete: `frontend/src/pages/setup/OrganizerAdmins.tsx`
- Modify: `frontend/src/api/types.ts`, `frontend/src/api/manage.ts`, `frontend/src/session.ts`, `frontend/src/session.test.ts`, `frontend/src/main.tsx`, `frontend/src/components/RequireRole.tsx`, `frontend/src/components/Nav.tsx`, `frontend/src/pages/setup/SetupShell.tsx`, `frontend/src/pages/setup/SetupHome.tsx`, `frontend/src/lib/errors.ts`, `frontend/src/locales/de/translation.json`

**Interfaces:**
- Consumes: API aus Task 2.
- Produces:
  - Typen `MemberRole = "admin" | "editor" | "member"`, `OrganizerMember`, `OrganizerInvitation`, `MembersPage = {my_role, members, invitations}`; `Whoami.member_organizers: (OrganizerRef & {role: MemberRole})[]`; `Organizer.role: MemberRole | null`.
  - `api/manage.ts`: `getMembers(slug)`, `addMember(slug, userId, role?)`, `inviteMember(slug, email, role?)` (201 neu / 200 erneuert), `changeMemberRole(slug, userId, role)`, `removeMember(slug, userId)`, `withdrawOrganizerInvitation(slug, id)`, `resendOrganizerInvitation(slug, id)`; die `*OrganizerAdmin*`-Funktionen entfallen.
  - `session.ts`: neue Rolle `"orgMember"` (Systemadmin oder `member_organizers` enthält `org`; ohne `org`: irgendeine Mitgliedschaft); `RequireRole` reicht `org` auch für `orgMember` durch. `setupHome(whoami)`: Admins wie bisher; Nicht-Admins mit genau einer Mitgliedschaft → `/einrichtung/<slug>/mitglieder`, mit mehreren → `/einrichtung`; sonst `null`.
  - `lib/members.ts` (reine Funktionen): `roleOptions(myRole, kind: "add" | "invite") -> MemberRole[]` (Admin/add: alle drei; Admin/invite: member, editor; sonst `["member"]`), `canRemove(myRole, member) -> boolean` (Admin oder `is_self`), `orgLanding(slug, role)` (s. Routen).
  - Routen: `einrichtung/:org/mitglieder` mit `RequireRole role="orgMember"` → `Members`; `einrichtung/:org/admins` → `<Navigate to="../mitglieder" replace />`; `einrichtung` mit `orgMember`. `orte`/`gruppen` bleiben `orgAdmin`. Die Weiterleitung `einrichtung/:org` (heute fest auf `orte`) und die Direktweiterleitung in `SetupHome` (ein Veranstalter) führen über `orgLanding(slug, role) -> string` in `lib/members.ts`: Admin (oder Systemadmin) → `/einrichtung/<slug>/orte`, sonst `/einrichtung/<slug>/mitglieder`; für `einrichtung/:org` eine kleine Komponente, die die Stufe aus whoami liest.
  - `SetupShell`: Reiter „Orte“, „Gruppen“ nur für Admins, „Mitglieder“ für alle; Auswahl der Veranstalter aus `listOrganizers()` gefiltert auf `role !== null` (Admin-Seiten: `is_admin`). Nav-Eintrag heißt für Admins weiter „Einrichtung“ (en `Setup`), für Nicht-Admins „Meine Einrichtungen“ (en `My organizers`). `SetupHome` zeigt je Zeile nur erlaubte Links.
  - `Members.tsx`: Tabelle wie Spec-Skizze (Name, E-Mail, Stufe, „hinzugefügt von … am …“, Aktionen), Stufe bei Admins als `<Select>` in der Zeile (Änderung mit `useConfirm`), „Entfernen“ bzw. für sich selbst „Austreten“ (beides `useConfirm`, Fokus Abbrechen; nach eigenem Austritt `window.location.assign("/")`, damit whoami neu lädt). Abschnitt „Offene Einladungen“ mit „Erneut senden“/„Zurückziehen“ nur bei `can_manage`. Kopf-Aktionen „Person hinzufügen“ (Dialog mit `UserPicker`, Stufe nur wenn `roleOptions` > 1) und „Per Mail einladen“ (Dialog: Adresse, Stufe ggf., Hinweis „Der Link ist 14 Tage gültig.“). `intro`: „Mitglieder legen Veranstaltungen an und können weitere Personen aufnehmen. Die Redaktion darf zusätzlich später Nachrichten an Abonnierende schreiben. Admins verwalten Orte, Gruppen und Mitglieder und sehen alle Veranstaltungen.“
  - Fehlertext `already_member`: en „This address already belongs to a member.“ / de „Diese Adresse gehört bereits zu einem Mitglied.“; `already_invited`: en „This address has already been invited by someone else.“ / de „Diese Adresse wurde bereits von jemand anderem eingeladen.“; `last_admin` neu: „The last admin cannot be removed or changed. Please make someone else an admin first.“ / „Die letzte Admin-Person kann nicht entfernt oder herabgestuft werden. Bitte zuerst jemand anderen zum Admin machen.“ Stufen-Labels de: „Admin“, „Redaktion“, „Mitglied“. Admin-Texte in der Sie-Form.
- [ ] **Step 1: Failing tests** `members.test.ts` (`roleOptions` alle Kombinationen, `canRemove`, `orgLanding` für Admin/Redaktion/Mitglied, Slug kodiert), `session.test.ts` (`orgMember` mit/ohne org, `setupHome` für Mitglied mit einem/zwei Veranstaltern, Admin unverändert), `errors.test.ts` (Codes `already_member`, `already_invited` haben Text und Übersetzung).
- [ ] **Step 2:** `npm test` → FAIL. **Step 3:** umsetzen.
- [ ] **Step 4:** `npx tsc -b`, `npm test`, `npm run check:dialogs`, `npm run build` → grün.
- [ ] **Step 5:** Commit `feat(ui): Mitglieder einer Einrichtung verwalten`.

---

### Task 5: Frontend – Einladung annehmen für beide Arten

**Files:**
- Modify: `frontend/src/pages/AcceptInvitation.tsx`, `frontend/src/api/types.ts`, `frontend/src/api/manage.ts`, `frontend/src/locales/de/translation.json`

**Interfaces:**
- Consumes: Task 3.
- Produces:
  - `InvitationInfo` als Union über `kind` (`"team"` mit `event_title`; `"organizer"` mit `role`); `acceptInvitation` → `{kind:"team", event_id} | {kind:"organizer", organizer}`.
  - Seite: `intro` je Art („Sie wurden eingeladen, bei der Verwaltung einer Veranstaltung mitzuhelfen.“ bzw. „Sie wurden eingeladen, Mitglied einer Einrichtung in ticketBAR zu werden.“); Kopfzeilen „Einrichtung: …“, „Stufe: …“; nach Annahme Team → `navigate` wie bisher, Veranstalter → `window.location.assign("/einrichtung/<slug>/mitglieder")` (frisches whoami). „Bereits angenommen“-Knopf entsprechend „Zur Einrichtung“.
- [ ] **Step 1:** Reine Hilfsfunktion `invitationTarget(result) -> string` in `lib/members.ts` mit Test (beide Arten, Slug wird kodiert) → FAIL. **Step 2–3:** umsetzen.
- [ ] **Step 4:** `tsc -b`, `npm test`, `build` → grün; im Browser (Testinstanz, `seed_demo`): als `admin-demo` Einladung an eine Adresse schicken, Link aus `SentMail` öffnen, als `demo` annehmen, Mitgliederliste prüfen.
- [ ] **Step 5:** Commit `feat(ui): Einladung in eine Einrichtung annehmen`.

---

### Task 6: Abschluss

**Files:**
- Modify: `README.md` (Rollen: Mitglieder/Redaktion/Admin, Einladungen, Aufräumen nach 30 Tagen), `CLAUDE.md` (Apps-Zeile `organizers`: „Mitglieder, Einladungen, Gruppenfreigaben“)

- [ ] **Step 1:** Doku.
- [ ] **Step 2:** Gesamtlauf: Backend-Suite, ruff, `makemigrations --check`; Frontend `tsc -b`, `npm test`, `build`, `check:bundle`, `check:dialogs`; `seed_demo` zweimal; Migration auf der lokalen Testinstanz anwenden und prüfen, dass bisherige Admins Admins sind.
- [ ] **Step 3:** Commit `docs: Mitglieder einer Einrichtung`.

---

## Abdeckung

| Spec (Mitglieder) | Task |
|---|---|
| Membership mit drei Stufen, OrganizerAdmin migriert | 1 |
| Anlegen für alle Mitglieder (nur OIDC), GroupGrant bleibt | 1 |
| Mitglieder sehen nur Team-Veranstaltungen (Anti-Ziel) | 1 |
| Liste sehen, maskierte Adressen | 2, 4 |
| Hinzufügen/Einladen mit Stufen-Regeln, keine Admin-Einladung | 2, 4 |
| Stufe ändern nur Admins; Entfernen/Austreten; letzte Admin-Person | 2, 4 |
| Einladung zurückziehen/erneut senden (Admins alle, sonst eigene) | 2, 4 |
| Eine offene Einladung je Adresse, `already_member` | 2 |
| Mails `org-invite:<pk>[:n]` | 2 |
| Annahme über `/einladung/<token>`, keine Herabstufung | 3, 5 |
| Aufräumen nach 30 Tagen im `tick` | 3 |
| Seite „Mitglieder“, Einstieg „Meine Einrichtungen“, `intro` | 4 |
| whoami `member_organizers` | 1, 4 |

## Entscheidungen dieses Plans (über die Spec hinaus)

- Offene Einladungen einer entfernten Person werden mit gelöscht (wie beim Team), ebenso die Mails jeder gelöschten oder zurückgezogenen Einladung.
- Lädt ein Mitglied eine Adresse ein, die jemand anderes schon offen eingeladen hat → 409 `already_invited`; nur Admins (oder die einladende Person) senden fremde Einladungen erneut.
- Adressen offener Einladungen sind für Nicht-Admins maskiert, außer bei eigenen.
- Bei angenommener Einladung gilt `added_by` = einladende Person.
- Nav-Eintrag heißt für Nicht-Admins „Meine Einrichtungen“, für Admins weiter „Einrichtung“; kein zusätzlicher Eintrag im Kontomenü.
- Einladungslogik: gemeinsamer Annahme-Endpunkt und Mail-Helfer; die Modelle bleiben getrennt (kleine Doppelung der Felder statt abstrakter Basisklasse über zwei Apps).
