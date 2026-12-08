# Uni-Plätze (Stufe A) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Kontingente lassen sich auf Uni-Konten beschränken („Alle Uni-Konten“ oder Merkmal plus Werte). Teilnehmende weisen sich im öffentlichen Formular, auch im TYPO3-iframe, per Uni-Login in einem kleinen Fenster aus.

**Architecture:** `Quota` bekommt den Schalter `uni_only` plus eine Regel wie `LoginRule`. Der Schalter „Nur mit Einladungscode“ bleibt das vorhandene Feld `access` (`public`/`code`), denn Feldnamen überlässt die Spec dem Entwickler (§12). So entfällt eine Umbenennung quer durch Code und Tests. Ein zweiter OIDC-Weg (`/oidc/participant/…`) legt **keinen** `User` an. Er speichert einen kurzlebigen Nachweis (`participants.UniProof`) unter einer Kopplungs-ID, die das Formular per POST abholt. Bei der Anmeldung geht der Nachweis als Header `X-Ticketbar-Proof` mit. `services.register` prüft die Regeln unter der Sperre der Veranstaltung; der Kern `engine/allocation.py` bekommt nur die Menge passender Uni-Kontingente.

**Tech Stack:** Django 5.2/DRF, mozilla-django-oidc 4.0.1 über `basicbar_auth.oidc.OIDCBackend`, React 18 + Vite (öffentliches Bundle und Verwaltungs-SPA), vitest (ohne DOM), docker compose.

**Spec:** `docs/superpowers/specs/2026-12-07-ticketbar-teilnehmende-konto-design.md` (§3, §4 Bauweise 1, §5)

## Global Constraints

- SPDX-Header (`Apache-2.0`, `Copyright 2026 Universität Osnabrück (virtUOS)`) in jeder neuen Quelldatei.
- **Ein GET ändert nie Zustand.** Die Kopplung wird per POST abgeholt. `GET /oidc/participant/start/` legt nur OIDC-`state`/`nonce` in der Django-Sitzung des Fensters an, wie der vorhandene Login.
- **Platzentscheidungen nur unter `select_for_update()` der Veranstaltung.** Die Regelprüfung des Nachweises gehört in `services.register` nach `Event.objects.select_for_update()`.
- `registrations/engine/` bleibt ohne Django-Import.
- Öffentliches Bundle: `credentials: "omit"` bleibt. Der Nachweis geht nur als Header `X-Ticketbar-Proof`, nie als Cookie. Kein Import aus `src/pages`, `src/components`, `src/api/manage.ts`, `src/session.ts`. Budget 120 KiB gzip (`npm run check:bundle`).
- Der Teilnehmenden-Login ruft **nie** `django.contrib.auth.authenticate`/`login` auf und legt keinen `accounts.User` an.
- Nachweis: 30 Minuten gültig ab dem Login, innerhalb der Frist mehrfach nutzbar. Die Claims verlassen den Server nie. Die Anmeldung speichert keine Claims, nur `{"uni_login": true}` im Verlaufseintrag `registered`.
- Regel eines Uni-Kontingents: `uni_all_accounts` (Standard `true`) **oder** `uni_claim_key` + `uni_claim_values`, geprüft mit `organizers.rules.rule_matches`. Gleiche Normalisierung und Feldfehler-Codes (`required`, `invalid`, `max_length`) wie bei `LoginRule`.
- Neue Fehlercodes: öffentlich `uni_login_required`, `uni_rule_mismatch`, `proof_expired`, `proof_no_email`, `proof_pending` (nur beim Abholen); Verwaltung `quota_has_waitlist`.
- basicbar-Pakete nie lokal patchen. Die Bausteine von mozilla-django-oidc werden genutzt, nicht verändert.
- UI-Texte: Englisch als Key, Deutsch in `frontend/src/locales/de/translation.json` (Verwaltung) bzw. `frontend/src/public/locales/de.json` (öffentlich). Fehler nur über `errorText`/`publicErrorText`. Rückfragen nur per `useConfirm()`.
- Begriffe: „Einrichtung“, „Uni-Login“, „Uni-Konto“; Texte geschlechtsneutral.
- `package-lock.json` nicht umschreiben lassen.

## Review Focus

0. **Untergeschobener Login-Link.** Jemand verschickt `…/oidc/participant/start/?pairing=P` mit selbst gewählter Kopplung. Ohne Schutz würde eine Uni-Angehörige mit SSO-Sitzung still angemeldet, und der Absender holt Name, Adresse und Nachweis ab. Erwartet: Ohne `Sec-Fetch-Site: same-origin` startet kein Login, stattdessen kommt eine Seite mit Knopf (POST) (Task 3 `test_start_cross_site_needs_click`).
1. **Nachweis läuft ab, während jemand das Formular ausfüllt** (Login, dann 40 Minuten Pause, dann Absenden). Erwartet: 400 `proof_expired`. Das Formular behält alle Eingaben, vergisst den Nachweis und zeigt den Knopf „Mit Uni-Login anmelden“ wieder (Task 3 `test_expired_proof_rejected`, Task 5 `proofAfterError`).
2. **Persönlicher Code für die private Adresse, eingelöst mit Uni-Login** (Uni-Adresse). Erwartet: `code_email_mismatch`, denn verglichen wird die Adresse aus dem Login (Task 3 `test_personal_code_checked_against_proof_email`).
3. **Fenster geschlossen oder Login abgebrochen.** Erwartet: Die Abfrage endet spätestens nach 5 Minuten, kein Endlos-Spinner, der Knopf ist wieder bedienbar (Task 5 `pollingStops`).
4. **Login-Merkmal fehlt, ist Text statt Liste, oder passt nicht.** Erwartet: kein Absturz. Gibt es öffentliche Plätze, gilt die öffentliche Anmeldung; beim Code-Kontingent mit Uni-Pflicht kommt `uni_rule_mismatch` (Task 3 `test_claim_shapes_for_quota_rule`).
5. **Nur noch Uni-Plätze frei.** Erwartet: Gäste sehen `state: "full"` (bzw. Warteliste) und daneben den Uni-Hinweis, nicht „frei“ (Task 4 `test_public_state_ignores_uni_quotas`).

---

### Task 1: Uni-Regel am Kontingent (Modell, Migration, Validierung, Verwaltungs-API)

**Files:**
- Modify: `backend/events/models.py` (`Quota`)
- Create: `backend/events/migrations/00NN_quota_uni.py` (nächste freie Nummer)
- Modify: `backend/events/validation.py` (`validate_quota`)
- Modify: `backend/organizers/rules.py` (neue reine Funktion `clean_rule_input`)
- Modify: `backend/manage/serializers/organizers.py` (`LoginRuleSerializer` nutzt `clean_rule_input`, Verhalten unverändert)
- Modify: `backend/manage/serializers/events.py` (`QuotaSerializer`)
- Modify: `backend/registrations/services.py` (`update_quota`, Liste der Kontingentfelder für `copy_event` bei Zeile ~985)
- Modify: `backend/events/testing.py` (`make_quota`-Standardwerte)
- Test: `backend/organizers/tests.py`, `backend/manage/tests/test_events.py`, `backend/registrations/tests/test_transitions.py`

**Interfaces:**
- Produces: `Quota.uni_only: BooleanField(default=False)`, `Quota.uni_all_accounts: BooleanField(default=True)`, `Quota.uni_claim_key: CharField(max_length=255, blank=True)`, `Quota.uni_claim_values: JSONField(default=list, blank=True)`.
- Produces: `Quota.uni_rule_matches(self, claims: dict | None) -> bool`: `False`, wenn nicht `uni_only`, sonst `rule_matches(self.uni_all_accounts, self.uni_claim_key, self.uni_claim_values, claims)`.
- Produces: `organizers.rules.clean_rule_input(key: str | None, raw_values: object) -> tuple[str, list[str], dict[str, str]]`. Gibt den getrimmten Schlüssel, normalisierte und entdoppelte Werte und Fehlercodes je Feld zurück (`{"key": "required"}`, `{"values": "required"|"invalid"|"max_length"}`). Grenzen `MAX_CLAIM_VALUES = 50`, `MAX_LENGTH = 255` ziehen mit nach `organizers/rules.py`.
- Produces API: `QuotaSerializer` liest und schreibt zusätzlich `uni_only`, `uni_all_accounts`, `uni_claim_key`, `uni_claim_values`. Feldfehler heißen `uni_claim_key`/`uni_claim_values`. Mit `uni_all_accounts=true` oder `uni_only=false` werden Schlüssel und Werte leer gespeichert.
- Produces: `RegistrationError("quota_has_waitlist")` aus `update_quota`.

- [ ] **Step 1: Tests schreiben**

```python
# organizers/tests.py
def test_clean_rule_input(self):
    self.assertEqual(clean_rule_input(" groups ", ["/virtUOS/", "virtUOS", " "]), ("groups", ["virtUOS"], {}))
    self.assertEqual(clean_rule_input("", ["a"])[2], {"key": "required"})
    self.assertEqual(clean_rule_input("k", [])[2], {"values": "required"})
    self.assertEqual(clean_rule_input("k", "a")[2], {"values": "invalid"})
    self.assertEqual(clean_rule_input("k", ["x" * 256])[2], {"values": "max_length"})

# manage/tests/test_events.py  (Kontingent-API)
def test_quota_uni_rule_roundtrip(self):
    # POST {"name": "Uni", "seats": 5, "uni_only": True, "uni_all_accounts": False,
    #       "uni_claim_key": "eduPersonAffiliation", "uni_claim_values": ["employee", " employee"]}
    # → 201, uni_claim_values == ["employee"]
def test_quota_uni_rule_requires_values(self):
    # uni_only True, uni_all_accounts False, uni_claim_values [] → 400, fields {"uni_claim_values": ["required"]}
def test_quota_uni_all_accounts_clears_claims(self):
    # uni_all_accounts True with key/values → stored "" / []
def test_quota_uni_defaults(self):
    # POST without uni fields → uni_only False, uni_all_accounts True

# registrations/tests/test_transitions.py
def test_switch_to_uni_only_refused_with_waitlist(self):
    # quota with one WAITLISTED registration; update_quota(q, {"uni_only": True}) → RegistrationError("quota_has_waitlist")
def test_change_uni_rule_refused_with_waitlist(self):
    # uni_only quota with a waiter; change uni_claim_values → quota_has_waitlist; seats change alone → ok
def test_switch_to_uni_only_allowed_with_confirmed(self):
    # only CONFIRMED registrations → ok, they keep their quota
def test_copy_event_copies_uni_rule(self):
```

- [ ] **Step 2: Tests laufen lassen, sie schlagen fehl**

Run: `docker compose exec backend python manage.py test organizers manage.tests.test_events registrations.tests.test_transitions`
Expected: FAIL (`clean_rule_input` fehlt, unbekannte Felder).

- [ ] **Step 3: Umsetzen**

`clean_rule_input` übernimmt die Prüfung aus `LoginRuleSerializer.validate`. Der Serializer ruft sie auf und mappt `key`/`values` auf `claim_key`/`claim_values`; seine Tests bleiben unverändert grün. `QuotaSerializer.validate` ruft sie nur bei `uni_only and not uni_all_accounts` auf. Bei `partial=True` werden die Werte der Instanz ergänzt. `validate_quota` wiederholt die Pflichtprüfung (Schlüssel und mindestens ein Wert) mit Code `required` für Speicherungen außerhalb der API. `update_quota` lehnt ab, wenn nach der Änderung `uni_only` gilt **und** (`uni_only` vorher aus war **oder** sich `uni_all_accounts`/`uni_claim_key`/`uni_claim_values` geändert haben) **und** das Kontingent Anmeldungen mit Status `WAITLISTED` hat. Die Prüfung läuft unter der vorhandenen Sperre.

- [ ] **Step 4: Tests laufen lassen, sie bestehen**

Run: wie Step 2, danach `docker compose exec backend python manage.py test`
Expected: PASS, auch alle bisherigen Tests.

- [ ] **Step 5: Commit**

```bash
git add backend
git commit -m "feat: Uni-Regel am Kontingent"
```

---

### Task 2: Platzvergabe im Kern (Uni vor öffentlich, Nachrücken nur im eigenen Kontingent)

**Files:**
- Modify: `backend/registrations/engine/allocation.py`
- Modify: `backend/registrations/services.py` (`quota_states` füllt `uni_only`)
- Modify: `backend/registrations/queries.py` (`_positions` übergibt `is_public`)
- Modify: `backend/registrations/serializers.py` (`_public_quota_states` filtert zusätzlich `not uni_only`)
- Test: `backend/registrations/tests/test_engine.py`

**Interfaces:**
- Consumes: `Quota.uni_only` (Task 1).
- Produces: `QuotaState.uni_only: bool` (neues Feld, nach `access`).
- Produces: `is_public(q: QuotaState) -> bool` = `q.access == "public" and not q.uni_only`.
- Produces: `choose_quota(quotas, now, code_quota_id, size=1, uni_quota_ids: frozenset[int] = frozenset()) -> QuotaState | None`.
- Produces: `waiting_order(quotas: list[tuple[int, bool]], waitlist) -> list[int]`. Das Tupel ist jetzt `(quota_id, is_public)` statt `(quota_id, access)`.

- [ ] **Step 1: Tests schreiben** (`test_engine.py`; der Helfer `q(...)` bekommt `"uni_only": False` als Standard)

```python
def test_uni_free_seat_first(self):
    pub = q(id=1); uni = q(id=2, uni_only=True)
    self.assertEqual(choose_quota([pub, uni], NOW, None, uni_quota_ids=frozenset({2})).id, 2)
def test_public_free_seat_before_uni_waitlist(self):
    pub = q(id=1); uni = q(id=2, uni_only=True, seats=1, held=1)
    self.assertEqual(choose_quota([pub, uni], NOW, None, uni_quota_ids=frozenset({2})).id, 1)
def test_uni_waitlist_before_public_waitlist(self):
    pub = q(id=1, seats=1, held=1); uni = q(id=2, uni_only=True, seats=1, held=1)
    self.assertEqual(choose_quota([pub, uni], NOW, None, uni_quota_ids=frozenset({2})).id, 2)
def test_uni_quota_invisible_without_match(self):
    uni = q(id=2, uni_only=True)
    self.assertIsNone(choose_quota([uni], NOW, None))
    self.assertIsNone(choose_quota([uni], NOW, None, uni_quota_ids=frozenset({99})))
def test_uni_quota_ordered_by_closing(self):
    a = q(id=1, uni_only=True); b = q(id=2, uni_only=True, closes_at=NOW + timedelta(days=1))
    self.assertEqual(choose_quota([a, b], NOW, None, uni_quota_ids=frozenset({1, 2})).id, 2)
def test_uni_seat_promotes_only_own_waiters(self):
    pub = q(id=1, seats=1, held=1); uni = q(id=2, uni_only=True, seats=1, held=0)
    waitlist = [WaitEntry(10, 1, 1, True), WaitEntry(11, 2, 1, True)]
    self.assertEqual(promotions([pub, uni], waitlist), [(11, 2, CONFIRMED)])
def test_public_seat_not_given_to_uni_waiters(self):
    pub = q(id=1, seats=1, held=0); uni = q(id=2, uni_only=True, seats=1, held=1)
    self.assertEqual(promotions([pub, uni], [WaitEntry(11, 2, 1, True)]), [])
def test_waiting_order_uni_separate(self):
    self.assertEqual(
        waiting_order([(1, True), (2, False)], [WaitEntry(10, 2, 1, True), WaitEntry(11, 1, 1, True)]),
        [11, 10],
    )
```

- [ ] **Step 2: Tests laufen lassen, sie schlagen fehl**

Run: `docker compose exec backend python manage.py test registrations.tests.test_engine`
Expected: FAIL (`uni_only` unbekannt).

- [ ] **Step 3: Umsetzen**

Reihenfolge ohne Code in `choose_quota` (Spec §5.4): Es gibt zwei Kandidatenlisten, je nach `(closes_at is None, closes_at)` sortiert: `uni` (offen, `access == "public"`, `uni_only`, id in `uni_quota_ids`) und `pub` (offen, `is_public`). Gewählt wird der erste Treffer aus: freier Platz in `uni`, freier Platz in `pub`, Warteliste in `uni`, Warteliste in `pub`. Gibt es keinen Treffer, gilt `(uni + pub)[0]` (für `full_closed`), sonst `None`. Der Code-Pfad bleibt unverändert. `_candidates`, `waiting_order` und `promotions` nutzen `is_public` statt `access == "public"`. `waiting_order` erhält dafür die Tupel `(id, is_public)`, `queries._positions` liest `uni_only` mit. `_public_quota_states` nimmt nur Kontingente mit `access == PUBLIC and not uni_only`.

- [ ] **Step 4: Tests laufen lassen, sie bestehen**

Run: `docker compose exec backend python manage.py test registrations`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/registrations
git commit -m "feat: Platzvergabe mit Uni-Kontingenten"
```

---

### Task 3: Teilnehmenden-Login und Nachweis (Backend)

**Files:**
- Create: App `backend/participants/` (`__init__.py`, `apps.py`, `models.py`, `proofs.py`, `oidc.py`, `views.py`, `urls.py`, `tests.py`, `migrations/0001_initial.py`, `templates/participants/login_done.html`)
- Modify: `backend/config/settings.py` (`INSTALLED_APPS`; `CORS_ALLOW_HEADERS = (*default_headers, "x-ticketbar-proof")` aus `corsheaders.defaults`)
- Modify: `backend/config/urls.py` (`path("oidc/participant/", include("participants.urls"))` **vor** `include("basicbar_auth.urls")`)
- Modify: `backend/registrations/urls.py` (Abholen der Kopplung)
- Modify: `backend/registrations/api.py` (`RegisterView` liest den Header; `CONFLICT_CODES` += `uni_login_required`, `uni_rule_mismatch`)
- Modify: `backend/registrations/services.py` (`register(..., proof=None)`)
- Modify: `backend/common/management/commands/tick.py` (`purge_expired`)
- Modify: `backend/common/throttling.py` (`UniLoginPollThrottle`), `backend/config/settings.py` (`TICKETBAR_THROTTLE_POLL`)
- Modify: `backend/locale/de/LC_MESSAGES/django.po` (Texte der Fensterseite)
- Test: `backend/participants/tests.py`, `backend/registrations/tests/test_register.py`, `backend/registrations/tests/test_api.py`

**Interfaces:**
- Consumes: `Quota.uni_rule_matches` (Task 1), `choose_quota(..., uni_quota_ids=...)` (Task 2).
- Produces: Modell `UniProof(pairing_hash: CharField(64, unique, null=True), key_hash: CharField(64, unique, null=True), claims: JSONField, email: EmailField(blank=True), first_name, last_name: CharField(70, blank=True), error: CharField(20, blank=True), created_at, expires_at: DateTimeField)`. Hashes sind SHA-256-Hex des Rohwerts.
- Produces: `participants.proofs.store_login(pairing: str, claims: dict, now) -> UniProof`. Setzt `expires_at = now + 30 min`, E-Mail und Namen über `basicbar_auth.conf` (`OIDC_CLAIM_EMAIL`, `…_FIRST_NAME`, `…_LAST_NAME`), E-Mail `strip().lower()`. Ohne E-Mail ist `error = "no_email"`.
- Produces: `participants.proofs.claim(pairing: str, now) -> tuple[str, UniProof]`. Erzeugt den Rohschlüssel (`secrets.token_urlsafe(32)`), speichert `key_hash` und löscht `pairing_hash`, damit die Kopplung nur einmal abholbar ist. Wirft `ProofError("proof_pending" | "proof_expired" | "proof_no_email" | "not_found")`.
- Produces: `participants.proofs.find(key: str, now) -> UniProof`; wirft `ProofError("proof_expired")` bei unbekanntem oder abgelaufenem Schlüssel.
- Produces: `participants.proofs.purge_expired(now) -> int`.
- Produces: `participants.oidc.fetch_claims(request, *, code: str, nonce: str, code_verifier: str | None, redirect_uri: str) -> dict`. Nutzt eine Instanz von `basicbar_auth.oidc.OIDCBackend` (`get_token`, `verify_token(id_token, nonce=nonce)`, `get_userinfo`) und gibt die Userinfo-Claims zurück, wie sie die Verwaltung in `user.claims` speichert. Ruft nie `authenticate`/`filter_users_by_claims`/`create_user` auf. Auch `verify_claims` ruft sie **nicht** auf, denn das lehnt eine fehlende E-Mail ab, bevor `store_login` sie als `proof_no_email` melden kann. Gepinnt ist mozilla-django-oidc 4.0.1 (`backend/requirements.txt`). Vor dem Bauen im Quellcode der installierten Version prüfen: das Format von `session["oidc_states"][state]` (`nonce`, `code_verifier`, `added_on`), `mozilla_django_oidc.utils.add_state_and_verifier_and_nonce_to_session` und wie die Request-View die Rücksprung-URL bestimmt (`OIDC_AUTHENTICATION_CALLBACK_URL`).
- Produces Routen:
  - `GET /oidc/participant/start/?pairing=<id>&lang=de|en`: Unterklasse von `mozilla_django_oidc.views.OIDCAuthenticationRequestView` mit Rücksprung auf die Route `participant-oidc-callback`. Beim ersten Versuch mit `prompt=none`. `pairing` (16–128 Zeichen `[A-Za-z0-9_-]`, sonst 400) und `silent` liegen in `request.session["participant_login"]`. **Schutz gegen untergeschobene Links:** Der Login startet sofort nur bei `Sec-Fetch-Site: same-origin`; mit `DEBUG` reicht auch `same-site`, weil Vite (5181) und Backend (8009) verschiedene Ursprünge sind. Sonst (`cross-site`, `none`, Header fehlt) zeigt die Route eine Seite „Mit Uni-Login bei ticketBAR anmelden?“ mit Knopf. Der Knopf schickt ein POST mit CSRF-Token an dieselbe Route, und dieser POST startet den Login. Ein fremder Link führt so nie zu einem stillen Login.
  - `GET /oidc/participant/callback/` (Name `participant-oidc-callback`): prüft `state` gegen `request.session["oidc_states"]` (Eintrag danach entfernen). Bei `error=login_required` während `silent` geht es zurück zu `start` ohne `prompt=none`. Bei Erfolg folgen `fetch_claims` und `store_login`, dann die Seite `login_done.html`. Sie zeigt „Angemeldet, du kannst dieses Fenster schließen“, ohne E-Mail die Meldung zu `proof_no_email`, bei Abbruch oder Fehler „Anmeldung abgebrochen“. Sie ruft `window.opener?.postMessage({type: "ticketbar-uni-login"}, location.origin)` und `window.close()` auf. Den Rücksprung hier ruft der IdP auf; er legt einen Nachweis an und ist kein Link aus einer Mail.
  - `POST /api/public/events/<slug>/uni-login/` Body `{"pairing": "<id>"}` → 200 `{"proof", "email", "first_name", "last_name", "expires_at", "quotas": [{"name", "state"}]}`. `quotas` sind die offenen Uni-Kontingente der Veranstaltung, deren Regel passt (`state` wie `quota_state`). Fehler: 202 `{"code": "proof_pending"}`, 400 `proof_no_email`/`proof_expired`, 404 `not_found`. **Eigene Drossel:** Die allgemeine Schreib-Drossel (`TICKETBAR_THROTTLE_WRITE`, Standard 60/Stunde, Scope `public_write`) würde schon die 150 Abfragen eines Logins sprengen und danach die Anmeldung selbst sperren. Deshalb bekommt diese Route `common.throttling.UniLoginPollThrottle` (Scope `uni_login_poll`, Einstellung `TICKETBAR_THROTTLE_POLL`, Standard `"600/hour"`) und **nicht** `PublicWriteThrottle`.
- Produces: `services.register(..., proof: UniProof | None = None)`.

- [ ] **Step 1: Tests schreiben**

```python
# participants/tests.py
def test_store_and_claim_once(self):
    store_login("p" * 32, {"email": "A@Uni.de", "given_name": "Ada", "family_name": "L"}, NOW)
    key, proof = claim("p" * 32, NOW)
    self.assertEqual(proof.email, "a@uni.de")
    with self.assertRaises(ProofError): claim("p" * 32, NOW)          # pairing gone → not_found
    self.assertEqual(find(key, NOW + timedelta(minutes=29)).pk, proof.pk)
    with self.assertRaises(ProofError): find(key, NOW + timedelta(minutes=31))
def test_claim_pending_and_no_email(self):
    # unknown pairing → not_found; stored without email → proof_no_email
def test_purge_expired(self):
def test_callback_creates_no_user(self):
    # patch participants.oidc.fetch_claims → claims; session with participant_login + oidc_states[state]
    # GET /oidc/participant/callback/?code=c&state=s → 200, User.objects.count() == 0, UniProof exists,
    # response has no Set-Cookie for a logged-in management session (no "_auth_user_id" in session)
def test_callback_unknown_state(self):
    # state not in session → 200 page "aborted", no UniProof
def test_silent_failure_retries_interactive(self):
    # error=login_required with silent=True → 302 to /oidc/participant/start/ ; session silent False
def test_start_rejects_bad_pairing(self):
def test_start_cross_site_needs_click(self):
    # GET start with HTTP_SEC_FETCH_SITE="cross-site" (and without the header) → 200 confirm page, no redirect
    # to the IdP, no "oidc_states" in session; POST with CSRF token → 302 to the IdP
    # GET with HTTP_SEC_FETCH_SITE="same-origin" → 302 to the IdP with prompt=none
def test_claim_poll_has_own_throttle(self):
    # 61 claim POSTs from one IP → still 202 (not 429); a register POST afterwards is not throttled

# registrations/tests/test_register.py
def test_uni_proof_takes_uni_quota_and_verifies(self):
    # event requires e-mail verification; quotas: public, uni(all accounts)
    # register(..., email="other@x.de", proof=proof(email="a@uni.de")) → quota uni, email "a@uni.de",
    # email_verified_at set, timeline registered data == {"status": ..., "uni_login": True}
    # mailing.notify.choose_template(registered entry) is the status template (confirmed), not VERIFY;
    # attendance handling runs like on an event without verification (attendance_due_at set if the
    # event asks for attendance confirmation)
def test_uni_rule_mismatch_falls_back_to_public(self):
    # uni quota rule eduPersonAffiliation=employee, claims affiliation "student" → public quota
def test_claim_shapes_for_quota_rule(self):
    # claims value "employee" (str), ["employee"], missing, {"x": 1} → no exception; match only for first two
def test_code_quota_with_uni_requires_proof(self):
    # code quota access=code + uni_only; with code, no proof → "uni_login_required";
    # proof not matching → "uni_rule_mismatch"; matching proof → registered in code quota
def test_personal_code_checked_against_proof_email(self):
    # personal code for "privat@x.de", proof email "a@uni.de" → "code_email_mismatch"
def test_only_uni_quota_without_proof(self):
    # event with only a uni quota, no proof → "no_open_quota"

# registrations/tests/test_api.py
def test_register_with_proof_header(self):
    # event with require_email_verification; POST with HTTP_X_TICKETBAR_PROOF=key → 201,
    # body "email_verification_required" is False
def test_expired_proof_rejected(self):
    # expired key → 400 {"code": "proof_expired"}; no registration created
def test_uni_login_claim_endpoint(self):
    # pending → 202 proof_pending; after store_login → 200 with email and matching quota names only
```

- [ ] **Step 2: Tests laufen lassen, sie schlagen fehl**

Run: `docker compose exec backend python manage.py test participants registrations.tests.test_register registrations.tests.test_api`
Expected: FAIL (App fehlt).

- [ ] **Step 3: Umsetzen**

In `register` wird, nach dem Sperren der Veranstaltung, mit `uni_ids = frozenset(q.pk for q in event.quotas.filter(uni_only=True) if q.uni_rule_matches(proof.claims))` gerechnet (leer ohne Nachweis). Mit Nachweis ersetzt `proof.email` die übergebene Adresse **vor** der Code-Prüfung und vor `already_registered`. Hat das Code-Kontingent `uni_only` und ist es nicht in `uni_ids`, gibt es `uni_login_required` (ohne Nachweis) bzw. `uni_rule_mismatch`. `email_verified_at = now`, wenn ein Nachweis vorliegt. Ohne Bestätigungspflicht bleibt es wie heute. Die Bedingung für `_attendance_on_confirm` in `register` lautet künftig `registration.email_verified_at is not None` statt `not event.require_email_verification`. `RegisterView` meldet `email_verification_required = event.require_email_verification and registration.email_verified_at is None`. Die Mail-Auswahl (`mailing.notify._needs_verification`) prüft schon `email_verified_at` und braucht keine Änderung. `RegisterView` liest `request.headers.get("X-Ticketbar-Proof")`: Fehlt der Header, gibt es keinen Nachweis. Ist er gesetzt, aber `find` scheitert, antwortet die View mit 400 `proof_expired`. `tick` ruft `purge_expired` auf.

- [ ] **Step 4: Tests laufen lassen, sie bestehen**

Run: `docker compose exec backend python manage.py test` und `docker compose exec backend sh -c "pip install -q ruff==0.14.14 && ruff check ."`
Expected: PASS, ruff ohne Befund.

- [ ] **Step 5: Commit**

```bash
git add backend
git commit -m "feat: Uni-Login für Teilnehmende mit kurzlebigem Nachweis"
```

---

### Task 4: Öffentliche Veranstaltungsdaten mit Uni-Plätzen

**Files:**
- Modify: `backend/registrations/serializers.py` (`public_event`, `public_event_list_item`)
- Test: `backend/registrations/tests/test_api.py`

**Interfaces:**
- Consumes: `QuotaState.uni_only` (Task 2).
- Produces: `public_event(...)` liefert zusätzlich `"uni_state": "open"|"waitlist"|"full"|"closed"|"not_yet"`. Berechnet wird er mit `event_state` über die Uni-Kontingente ohne Code; ohne solche Kontingente ist er `"closed"`. `state` und `quotas` bleiben ohne Uni-Kontingente.

- [ ] **Step 1: Tests schreiben**

```python
def test_public_state_ignores_uni_quotas(self):
    # public quota full+closed, uni quota with free seats → state "full", uni_state "open"
def test_uni_state_closed_without_uni_quotas(self):
def test_uni_code_quota_not_in_uni_state(self):
    # access=code + uni_only only → uni_state "closed"
```

- [ ] **Step 2: Tests laufen lassen, sie schlagen fehl**

Run: `docker compose exec backend python manage.py test registrations.tests.test_api`
Expected: FAIL

- [ ] **Step 3: `uni_state` in `public_event` ergänzen** (Listen-Einträge brauchen ihn nicht).

- [ ] **Step 4: Tests laufen lassen, sie bestehen**

Run: wie Step 2
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/registrations
git commit -m "feat: öffentlicher Zustand der Uni-Plätze"
```

---

### Task 5: Öffentliches Formular mit Uni-Login (Embed und eigene Seite)

**Files:**
- Create: `frontend/src/public/lib/uniLogin.ts`, `frontend/src/public/lib/uniLogin.test.ts`
- Create: `frontend/src/public/components/UniLogin.tsx` (Knopf, Fenster, Abfrage, Kopfzeile „Angemeldet als …“)
- Modify: `frontend/src/public/api.ts` (`claimUniLogin`, `register` mit optionalem Nachweis; `request` nimmt zusätzliche Header)
- Modify: `frontend/src/public/lib/form.ts` (`PublicEvent.uni_state`, `formVisibility`, `emptyValues`/`buildBody` mit Nachweis)
- Modify: `frontend/src/public/components/RegistrationForm.tsx`, `frontend/src/public/pages/EventPage.tsx`
- Modify: `frontend/src/public/lib/errors.ts`, `frontend/src/public/locales/de.json`, `en.json`
- Test: `frontend/src/public/lib/uniLogin.test.ts`, `frontend/src/public/lib/form.test.ts`, `frontend/src/public/api.test.ts`

**Interfaces:**
- Consumes: `POST /api/public/events/<slug>/uni-login/`, Header `X-Ticketbar-Proof`, `uni_state` (Tasks 3, 4).
- Produces: `type UniProof = { proof: string; email: string; first_name: string; last_name: string; expires_at: string; quotas: { name: string; state: string }[] }`.
- Produces in `uniLogin.ts`:
  - `newPairingId(): string` (32 Byte aus `crypto.getRandomValues`, base64url),
  - `startUrl(pairing: string, lang: Lang): string` (`${API_BASE}/oidc/participant/start/?pairing=…&lang=…`),
  - `POLL_INTERVAL_MS = 2000`, `POLL_DEADLINE_MS = 300000`, `shouldKeepPolling(startedAt: number, now: number): boolean`,
  - `proofAfterError(code: string, proof: UniProof | null): UniProof | null` (`proof_expired` → `null`, sonst unverändert),
  - `uniOffer(event: PublicEvent, proof: UniProof | null): "none" | "hint" | "only"`: `"hint"`, wenn ohne Nachweis `state` open/waitlist **und** `uni_state` open/waitlist; `"only"`, wenn ohne Nachweis nur `uni_state` open/waitlist; sonst `"none"`.
- Produces: `formVisibility(state, invited, codeRegistrationOpen, uniState: EventState, proof: UniProof | null): boolean`. Mit Nachweis gilt: sichtbar, wenn `state` open/waitlist oder ein Eintrag in `proof.quotas` open/waitlist ist.
- Produces: `api.claimUniLogin(slug: string, pairing: string): Promise<UniProof | "pending">`, `api.register(slug, body, proof?: string)`.

- [ ] **Step 1: Tests schreiben**

```ts
// uniLogin.test.ts
it("pollingStops", () => {
  expect(shouldKeepPolling(0, 299_999)).toBe(true);
  expect(shouldKeepPolling(0, 300_000)).toBe(false);
});
it("newPairingId is url-safe and long enough", () => {
  const id = newPairingId();
  expect(id).toMatch(/^[A-Za-z0-9_-]{43}$/);
  expect(newPairingId()).not.toBe(id);
});
it("proofAfterError", () => {
  expect(proofAfterError("proof_expired", PROOF)).toBeNull();
  expect(proofAfterError("closed", PROOF)).toBe(PROOF);
});
it("uniOffer", () => {
  expect(uniOffer(ev({ state: "open", uni_state: "open" }), null)).toBe("hint");
  expect(uniOffer(ev({ state: "full", uni_state: "open" }), null)).toBe("only");
  expect(uniOffer(ev({ state: "open", uni_state: "closed" }), null)).toBe("none");
  expect(uniOffer(ev({ state: "full", uni_state: "open" }), PROOF)).toBe("none");
});
// form.test.ts
it("form visible with proof for a matching uni quota", () => {
  expect(formVisibility("full", false, false, "open", { ...PROOF, quotas: [{ name: "Uni", state: "open" }] })).toBe(true);
  expect(formVisibility("full", false, false, "open", null)).toBe(false);
});
it("buildBody takes the e-mail from the proof", () => { /* values.email "x@y.de", proof.email "a@uni.de" → body.email "a@uni.de" */ });
// api.test.ts
it("register sends the proof header and still omits credentials", () => {
  /* fetch mock: headers["X-Ticketbar-Proof"] === "k", credentials === "omit" */
});
```

- [ ] **Step 2: Tests laufen lassen, sie schlagen fehl**

Run: `docker compose exec frontend npm test -- src/public`
Expected: FAIL

- [ ] **Step 3: Umsetzen**

`UniLogin.tsx` öffnet `window.open(startUrl(...), "ticketbar-uni-login", "popup,width=520,height=640")` **synchron im Klick-Handler**, sonst greift der Popup-Blocker. Ist das Ergebnis `null`, zeigt die Komponente den Link „Auf ticketBAR anmelden“ (`/e/<slug>` in neuem Tab, `rel="noopener"`). Danach fragt sie alle 2 s `claimUniLogin` ab, bis ein Nachweis kommt, ein Fehler kommt oder `shouldKeepPolling` falsch wird. Ein `message`-Ereignis vom eigenen Ursprung mit `type === "ticketbar-uni-login"` löst die nächste Abfrage sofort aus. Den Nachweis hält nur der React-Zustand, nicht `localStorage`. Mit Nachweis gilt im Formular: Kopfzeile „Signed in as {{email}} (university login)“ mit „Sign out“ (vergisst den Nachweis). Das E-Mail-Feld zeigt die Adresse schreibgeschützt. Vor- und Nachname werden einmalig vorbelegt, wenn sie leer sind. Ein Fehler setzt den Nachweis über `proofAfterError`. `EventPage` zeigt je nach `uniOffer` den Hinweis „There are further places for university members.“ mit Knopf „Sign in with university login“ oder nur den Knopf. Neue Fehlertexte für `uni_login_required`, `uni_rule_mismatch`, `proof_expired` („Your university login has expired. Please sign in again.“), `proof_no_email`.

- [ ] **Step 4: Prüfen**

Run: `docker compose exec frontend npm test`, `docker compose exec frontend npx tsc -b`, `docker compose exec frontend npm run check:bundle`, `docker compose exec frontend npm run check:dialogs`
Expected: alles grün, Bundle unter 120 KiB gzip.

- [ ] **Step 5: Im Browser prüfen** (Dev-Keycloak, Demo-Veranstaltung mit Uni-Kontingent aus Task 7)

Zwei Wege: `/e/<slug>` öffnen, und eine Testseite mit iframe auf `/embed?event=<slug>`. Jeweils „Mit Uni-Login anmelden“ klicken, im Fenster anmelden. Das Fenster schließt sich, das Formular zeigt „Angemeldet als …“, die Anmeldung landet im Uni-Kontingent. Danach im selben Browser erneut: Das Fenster schließt sich ohne Passwort (stilles SSO). Außerdem prüfen, dass das Fenster aus dem iframe mit `Sec-Fetch-Site: same-origin` ankommt (Netzwerk-Tab), also **ohne** die Bestätigungsseite. Erscheint sie doch, bitte im Bericht festhalten und mit Safari und Firefox gegentesten.

- [ ] **Step 6: Commit**

```bash
git add frontend/src/public
git commit -m "feat: Uni-Login im öffentlichen Formular"
```

---

### Task 6: Kontingent-Editor in der Verwaltung

**Files:**
- Modify: `frontend/src/api/types.ts` (`Quota`)
- Modify: `frontend/src/pages/events/EventQuotas.tsx`
- Modify: `frontend/src/lib/loginRules.ts` (ggf. Helfer für Quota-Regel-Label)
- Modify: `backend/accounts/views.py` (`whoami` liefert `groups_claim`) und `frontend/src/session.ts` (Typ)
- Modify: `frontend/src/lib/errors.ts`, `frontend/src/locales/de/translation.json`
- Test: `frontend/src/lib/loginRules.test.ts`, `backend/accounts/tests.py`

**Interfaces:**
- Consumes: Quota-API-Felder aus Task 1, `parseValues`/`ruleLabel` aus `lib/loginRules.ts`.
- Produces: `quotaRuleLabel(q: Pick<Quota, "uni_only" | "uni_all_accounts" | "uni_claim_key" | "uni_claim_values">, groupsClaim: string, t): string | null` (`null` ohne `uni_only`, sonst wie `ruleLabel`).
- Produces: `whoami` → `"groups_claim": basicbar_auth.conf.get("OIDC_GROUPS_CLAIM")`.

- [ ] **Step 1: Tests schreiben**

```ts
it("quotaRuleLabel", () => {
  expect(quotaRuleLabel({ uni_only: false, uni_all_accounts: true, uni_claim_key: "", uni_claim_values: [] }, "groups", t)).toBeNull();
  expect(quotaRuleLabel({ uni_only: true, uni_all_accounts: true, uni_claim_key: "", uni_claim_values: [] }, "groups", t)).toBe("All university accounts");
  expect(quotaRuleLabel({ uni_only: true, uni_all_accounts: false, uni_claim_key: "eduPersonAffiliation", uni_claim_values: ["employee"] }, "groups", t))
    .toBe(ruleLabel({ id: 0, all_accounts: false, claim_key: "eduPersonAffiliation", claim_values: ["employee"] }, "groups", t));
});
```

```python
def test_whoami_groups_claim(self):  # accounts/tests.py → response["groups_claim"] == "groups"
```

- [ ] **Step 2: Tests laufen lassen, sie schlagen fehl**

Run: `docker compose exec frontend npm test -- src/lib/loginRules.test.ts` und `docker compose exec backend python manage.py test accounts`
Expected: FAIL

- [ ] **Step 3: Umsetzen**

Im Formular ersetzt die Checkbox „Invitation code only“ das Auswahlfeld „Access“, gespeichert wird weiter `access` (`code`/`public`). Neu ist die Checkbox „University login only“. Ist sie an, erscheinen zwei Radio-Optionen: „All university accounts“ (Standard) und „Attribute and values“. Bei der zweiten gibt es ein Feld für das Merkmal, vorbelegt mit `groups_claim`, und ein Feld für die Werte, eingelesen mit `parseValues`. Feldfehler gehen an `uni_claim_key`/`uni_claim_values`. Die Liste zeigt neben dem Badge „Code“ ein Badge „Uni“ mit `quotaRuleLabel` als Titel. `EventCodes.tsx` filtert weiter `access === "code"`. Neuer Fehlertext `quota_has_waitlist`: „This quota has people on its waiting list. University login can only be switched on or its rule changed when the waiting list is empty.“ Ein kurzer Hinweis unter der Checkbox erklärt: „Only people who sign in with their university account can book these places.“

- [ ] **Step 4: Prüfen**

Run: `docker compose exec frontend npm test`, `docker compose exec frontend npx tsc -b`, `docker compose exec frontend npm run check:dialogs`, `docker compose exec backend python manage.py test accounts`
Expected: PASS

- [ ] **Step 5: Im Browser prüfen**: Kontingent mit „Nur mit Uni-Login“ und Merkmal anlegen, bearbeiten, Badge sichtbar. Mit Wartenden umschalten: verständliche Fehlermeldung.

- [ ] **Step 6: Commit**

```bash
git add frontend backend/accounts
git commit -m "feat: Uni-Login am Kontingent in der Verwaltung"
```

---

### Task 7: Demo-Daten, Anleitung, Betrieb

**Files:**
- Modify: `backend/events/management/commands/seed_demo.py` (eine Demo-Veranstaltung bekommt ein Uni-Kontingent „Uni-Angehörige“, `uni_all_accounts=True`)
- Modify: `website/anleitung/` (Seite zu Kontingenten: Abschnitt „Nur mit Uni-Login“, Regel, Verhalten bei Wartenden, Begleitpersonen zählen mit)
- Modify: `website/installation.md` (zweite Redirect-URI `<PUBLIC_BASE_URL>/oidc/participant/callback/` beim IdP eintragen; benötigte Claims `email`, ggf. `eduPersonAffiliation`)
- Modify: `CLAUDE.md` (App `participants` in der Projektübersicht; Nachweis-Header `X-Ticketbar-Proof`)
- Modify: `website/datenschutz`-Quelle des öffentlichen Bundles (falls vorhanden): Uni-Login im Formular, Nachweis 30 Minuten, keine Speicherung der Merkmale an der Anmeldung
- Test: `scripts/check-caddy-headers.sh` (`/oidc/*` geht schon an Django; prüfen, dass `/oidc/participant/start/` nicht 404 vom Frontend liefert)

- [ ] **Step 1: Umsetzen** wie oben. `seed_demo` bleibt idempotent.
- [ ] **Step 2: Prüfen**

Run: `docker compose exec backend python manage.py seed_demo` (zweimal), `scripts/check-caddy-headers.sh`, `docker compose exec backend python manage.py test`
Expected: kein Fehler, kein doppeltes Kontingent, Header-Check grün.

- [ ] **Step 3: Commit**

```bash
git add backend website CLAUDE.md scripts
git commit -m "docs: Uni-Plätze in Anleitung, Installation und Demo"
```
