# Konto für Teilnehmende (Stufe B) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Teilnehmende bekommen ein Konto ohne Passwort, erreichbar per Uni-Login oder Mail-Link. Es zeigt die eigenen Anmeldungen, füllt das Formular vor (Name und freiwillig gemerkte Antworten auf Vorlagen-Fragen) und lässt sich löschen.

**Architecture:** Die App `participants` (aus Stufe A) bekommt `Account`, `AccountSession`, `LoginLink` und `RememberedAnswer`, getrennt von `accounts.User`. Die Sitzung ist ein undurchsichtiger Schlüssel. Er steht im `localStorage` von ticketBAR (nie im Embed) und geht als Header `X-Ticketbar-Account` mit, nie als Cookie. Der Uni-Login fürs Konto nutzt den vorhandenen Teilnehmenden-OIDC-Weg mit `purpose=account`. Der Callback legt einen `UniProof` unter einer serverseitig erzeugten Kopplung ab und leitet auf `/konto#login=<kopplung>` um; die Seite tauscht die Kopplung per POST gegen eine Sitzung. Das Vorausfüllen filtert der Server je Veranstaltung (§6.4). Die Kontoseite lädt als eigener Chunk samt eigenem Wörterbuch.

**Tech Stack:** Django 5.2/DRF, mozilla-django-oidc über die Views aus Stufe A, React 18 + Vite, react-router-dom 6.28 (Route-Eigenschaft `lazy`), vitest (ohne DOM), docker compose.

**Spec:** `docs/superpowers/specs/2026-12-07-ticketbar-teilnehmende-konto-design.md` (§3, §4 Bauweise 2, §5.2 letzte zwei Punkte, §6, §8, §11)

## Global Constraints

- SPDX-Header (`Apache-2.0`, `Copyright 2026 Universität Osnabrück (virtUOS)`) in jeder neuen Quelldatei.
- **Ein GET ändert nie Zustand.** Mail-Link einlösen, Kopplung tauschen, Abmelden, Löschen gehen nur per POST/PATCH/DELETE.
- **Ein Konto gibt keinerlei Rechte in der Verwaltung.** Kein Code-Pfad von `Account`/`AccountSession` zu `accounts.User`, `django.contrib.auth.login` oder der Django-Sitzung der Verwaltung. `/api/manage/` und `/api/whoami/` ignorieren `X-Ticketbar-Account`.
- **Platzentscheidungen nur unter `select_for_update()` der Veranstaltung.** Die Regelprüfung einer Uni-Sitzung als Nachweis geschieht wie in Stufe A in `services.register`.
- Öffentliches Bundle: `credentials: "omit"`, Konto-Sitzung nur als Header `X-Ticketbar-Account`. Import-Grenze bleibt. Budget 120 KiB gzip für den Einstieg (`npm run check:bundle`); die Kontoseite und ihr Wörterbuch laden per `lazy` und zählen nicht mit.
- **Im Embed wird `localStorage` nie gelesen oder geschrieben.** Eine Sitzung aus dem Uni-Fenster lebt dort nur im React-State.
- Sitzungsschlüssel, Mail-Link-Schlüssel und Kopplungen werden nur als SHA-256 gespeichert.
- Fristen: Mail-Link 15 Minuten, einmal nutzbar. Sitzung läuft nach 30 Tagen ohne Nutzung ab. Eine Uni-Sitzung gilt 12 Stunden nach dem Uni-Login als Nachweis (§5.2), danach werden ihre Claims gelöscht. Eine Mail-Sitzung ist **nie** ein Nachweis. Inaktivität: 2 Jahre ohne Login führen zur Löschung; die Ankündigung geht 30 Tage vorher.
- Mail-Schlüssel (§8): Login-Link `login:<LoginLink-id>`, Ankündigung `acct-expire:<Account-id>:<Datum letzter Login, ISO>`.
- Gemerkt wird nur bei `QuestionTemplate.rememberable` (Standard aus). Eigene Fragen der Teams werden nie gemerkt.
- Neue öffentliche Fehlercodes: `session_expired` (401), `link_invalid` (400), `account_mismatch` (400). Texte in `frontend/src/public/lib/errors.ts`.
- UI-Texte: Englisch als Key, Deutsch übersetzt. Verwaltung `frontend/src/locales/de/translation.json`. Öffentliches Formular `frontend/src/public/locales/de.json`. Kontoseite `frontend/src/public/locales/account.de.json`/`account.en.json` (neu, lazy). Rückfragen im öffentlichen Bundle mit dessen `components/ConfirmDialog.tsx` (nicht `useConfirm`).
- basicbar-Pakete nie lokal patchen. Keine neue Redirect-URI beim IdP: Der Konto-Login läuft über `/oidc/participant/callback/`.
- Begriffe: „Konto“, „Uni-Login“, „Mail-Link“; Texte geschlechtsneutral, Teilnehmende gesiezt wie im übrigen öffentlichen Bundle.

## Rulings (Spec lässt offen, hier entschieden)

- **Inaktivitäts-Uhr** ist `Account.last_login_at` (§8-Schlüssel). Jeder Login setzt sie neu und `expiry_notice_sent_at` zurück. Damit hebt ein Login nach der Ankündigung die Löschung auf.
- **Mail-Sitzung und Double-Opt-in:** Eine Anmeldung mit gültiger Konto-Sitzung, gleich welcher Art, gilt als adressgeprüft (`email_verified_at = now`). Die Adresse ist durch den Login nachgewiesen (§6.3).
- **„Konto anlegen und Angaben merken“** legt das Konto an, gibt aber **keine** Sitzung zurück. Die Person meldet sich bei Bedarf auf `/konto` an. Die Antwort der Anmeldung bleibt unverändert.
- **Zwei Identitäten:** Kommen Uni-Nachweis und Konto-Sitzung mit **verschiedenen** Adressen, gilt der Nachweis, und die Konto-Sitzung wird für diese Anmeldung ignoriert (kein Merken, kein Vorausfüllen aus ihr). Das Formular verwirft in diesem Fall die Konto-Sitzung, sobald der Nachweis kommt. Gemerkt wird nie in ein Konto, dessen Adresse von der Anmeldung abweicht.
- **`rememberable` ausschalten** löscht sofort alle gemerkten Antworten dieser Vorlage (Art. 9, §11). Die Verwaltung fragt vorher nach.
- **`Question.template`** wird beim Kopieren einer Veranstaltung mitkopiert.
- **Mail-Link-Drossel je Adresse:** höchstens 3 Links je Adresse in 15 Minuten. Darüber kommt dieselbe Antwort 202, es geht aber keine Mail raus. Je IP gilt `PublicWriteThrottle`.
- **`next`:** Nur relative Pfade nach `^/e/[a-z0-9-]+$` sind erlaubt, alles andere wird verworfen (kein offener Redirect). Beim Mail-Link steht `next` am `LoginLink`, beim Uni-Login im `sessionStorage` des Tabs.
- **Aufbewahrung der Konto-Mails:** `tick` löscht versandte `SentMail` mit Schlüssel `login:` oder `acct-expire:`, die älter als 2 Tage sind. Konto löschen entfernt sofort alle `SentMail` dieser beiden Präfixe an seine Adresse und alle `LoginLink` der Adresse.
- **Abos** (Stufe C) fehlen hier. Der Lösch-Dialog bekommt den Punkt „Abos ebenfalls beenden“ erst in Stufe C.

## Review Focus

0. **Untergeschobener Mail-Link** (jemand schickt einen Link zum eigenen Konto). Erwartet: Die Einlöse-Seite zeigt die Adresse des Kontos vor dem Knopf „Anmelden“ (Task 3 `test_link_info_shows_address`, Task 7 Seite).
1. **Uni-Sitzung älter als 12 Stunden**, Mail-Sitzung mit Uni-Adresse. Erwartet: Beide öffnen keine Uni-Kontingente; ein Uni-Code-Kontingent antwortet `uni_login_required` (Task 1 `test_session_proof_window`, Task 5 `test_mail_session_never_uni_proof`).
2. **Konto-Header auf der Verwaltungs-API.** Erwartet: `/api/whoami/` meldet nicht angemeldet, `/api/manage/events/` 403 (Task 4 `test_account_header_grants_nothing_in_manage`).
3. **Gemerkte Option gestrichen, Mehrfachauswahl teilweise, „Sonstiges“ abgeschaltet, Fragetyp geändert.** Erwartet: §6.4-Filter liefert leer bzw. die gültige Teilmenge, kein 500 (Task 2 `test_prefill_filters`).
4. **Sitzung läuft während des Ausfüllens ab** (30 Tage, Abmelden in anderem Tab). Erwartet: Anmeldung antwortet 401 `session_expired`. Das Formular behält alle Eingaben, vergisst die Sitzung und zeigt einen Hinweis (Task 5 `test_register_expired_session`, Task 8 `sessionAfterError`).
5. **Login nach der Löschankündigung.** Erwartet: Das Konto bleibt, die nächste Ankündigung kommt erst wieder 2 Jahre minus 30 Tage nach diesem Login (Task 6 `test_login_after_notice_cancels_deletion`).

---

### Task 1: Datenmodell und Kern der Konten

**Files:**
- Modify: `backend/participants/models.py`
- Create: `backend/participants/migrations/0002_accounts.py`
- Create: `backend/participants/accounts.py`
- Test: `backend/participants/tests.py`

**Interfaces:**
- Produces Modelle:
  - `Account`:
    - `email` (`EmailField`, unique, klein);
    - `title`, `first_name`, `last_name` (`CharField(70, blank)`);
    - `language` (`de`/`en`);
    - `created_at`, `last_login_at`, `expiry_notice_sent_at` (null).
  - `AccountSession`:
    - `key_hash` (64, unique), `account` (FK CASCADE, `related_name="sessions"`);
    - `kind` (`uni`/`mail`);
    - `uni_login_at` (null), `claims` (JSON, default dict);
    - `created_at`, `last_used_at`.
  - `LoginLink`:
    - `email`, `key_hash` (unique), `next` (`CharField(200, blank)`), `language`;
    - `created_at`, `expires_at`, `used_at` (null).
  - `RememberedAnswer`:
    - `account` (FK CASCADE, `related_name="remembered"`), `template` (FK `events.QuestionTemplate`, CASCADE), `value` (JSON), `updated_at`;
    - unique (`account`, `template`).
- Produces in `participants/accounts.py` (Konstanten `SESSION_IDLE = 30 Tage`, `UNI_PROOF_WINDOW = 12 Stunden`, `LINK_LIFETIME = 15 Minuten`):
  - `start_session(account, kind: str, now, claims: dict | None = None) -> str` gibt den Schlüssel zurück und setzt `account.last_login_at = now` sowie `expiry_notice_sent_at = None`.
  - `find_session(key: str, now) -> AccountSession`: `AccountError("session_expired")`, wenn der Schlüssel unbekannt ist oder 30 Tage nicht benutzt wurde. Aktualisiert `last_used_at` höchstens einmal je Stunde.
  - `end_session(session) -> None`.
  - `session_proof(session, now) -> SessionProof | None`: `SessionProof` ist eine Dataclass mit `email: str` und `claims: dict`. Nur `kind == "uni"`, `uni_login_at > now - 12h` und Claims nicht leer.
  - `account_for_email(email: str) -> Account | None`.
  - `get_or_create_account(email, *, first_name="", last_name="", language="de", now) -> Account`.
  - `class AccountError(Exception)` mit `code`.

- [ ] **Step 1: Tests schreiben**

```python
def test_session_roundtrip_hashes_key(self):
    key = start_session(self.account, "mail", self.now)
    self.assertNotIn(key, str(list(AccountSession.objects.values())))
    self.assertEqual(find_session(key, self.now).account, self.account)

def test_session_idle_expiry(self):
    key = start_session(self.account, "mail", self.now)
    with self.assertRaisesMessage(AccountError, "session_expired"):
        find_session(key, self.now + timedelta(days=30, minutes=1))

def test_session_proof_window(self):
    uni = AccountSession.objects.get(key_hash=_hash(start_session(self.account, "uni", self.now, {"groups": ["x"]})))
    self.assertEqual(session_proof(uni, self.now + timedelta(hours=11, minutes=59)).claims, {"groups": ["x"]})
    self.assertIsNone(session_proof(uni, self.now + timedelta(hours=12, minutes=1)))
    mail = AccountSession.objects.get(key_hash=_hash(start_session(self.account, "mail", self.now)))
    self.assertIsNone(session_proof(mail, self.now))

def test_login_resets_expiry_notice(self):
    self.account.expiry_notice_sent_at = self.now
    self.account.save()
    start_session(self.account, "mail", self.now + timedelta(days=1))
    self.account.refresh_from_db()
    self.assertIsNone(self.account.expiry_notice_sent_at)

def test_account_email_lowercase_unique(self):
    a = get_or_create_account("Ada@Uni.de", now=self.now)
    self.assertEqual(get_or_create_account("ada@uni.de", now=self.now), a)
    self.assertEqual(a.email, "ada@uni.de")
```

- [ ] **Step 2: Fehlschlag prüfen:** `docker compose exec backend python manage.py test participants` → FAIL (ImportError).
- [ ] **Step 3: Modelle, Migration (`makemigrations participants`) und `accounts.py` umsetzen.** Hash wie `participants/proofs.py::_hash`, Schlüssel `secrets.token_urlsafe(32)`.
- [ ] **Step 4: Tests grün:** `docker compose exec backend python manage.py test participants`.
- [ ] **Step 5: Commit** `feat: Konten für Teilnehmende – Datenmodell und Sitzungen`.

---

### Task 2: Herkunft der Fragen, merkbare Vorlagen, Vorausfüll-Filter

**Files:**
- Modify: `backend/events/models.py` (`Question.template` FK `QuestionTemplate`, `SET_NULL`, null, `related_name="+"`; `QuestionTemplate.rememberable = BooleanField(default=False)`)
- Create: `backend/events/migrations/00NN_question_template_origin.py`
- Modify: `backend/manage/views/events.py` (Frage aus Vorlage setzt `template`)
- Modify: `backend/registrations/services.py` (`QUESTION_COPY_FIELDS` + `"template"`)
- Modify: `backend/manage/serializers/question_templates.py`, `backend/manage/views/question_templates.py` (Feld `rememberable`; Ausschalten löscht `RememberedAnswer` der Vorlage)
- Create: `backend/participants/remember.py`
- Modify: `frontend/src/api/types.ts`, `frontend/src/pages/admin/QuestionTemplates.tsx`, `frontend/src/locales/de/translation.json`
- Test: `backend/manage/tests/test_question_templates.py`, `backend/participants/tests.py`

**Interfaces:**
- Produces: `remember.prefill(account, event) -> dict[str, object]`. Gibt `{question_id (str): value}` zurück, nur für Fragen der Veranstaltung mit `in_form`, `template` gesetzt und `template.rememberable`. Gefiltert nach §6.4:
  - `choice`: gemerkter Wert ist eine Option → übernommen. Sonst wird er als „Sonstiges“-Text übernommen, wenn `allow_other`, und ist andernfalls leer.
  - `multi`: übernommen werden die Optionen, die es noch gibt, plus höchstens ein Nicht-Options-Wert, wenn `allow_other`. Bleibt nichts übrig, ist der Wert leer.
  - `bool`: nur `True`/`False`.
  - `text`: nur ein nicht leerer `str`.
  - Passt der Typ des gemerkten Werts nicht zur Frage, ist der Wert leer.
  - Leere Werte fehlen im Ergebnis.
- Produces: `remember.store(account, event, answers: dict, *, title, first_name, last_name) -> None`.
  - Überschreibt nicht leere Antworten auf merkbare Vorlagen-Fragen. Leere Antworten löschen nichts.
  - Setzt Titel, Vor- und Nachname nur, wo der neue Wert nicht leer ist.
- Produces API: `QuestionTemplateSerializer` liest und schreibt `rememberable`.

- [ ] **Step 1: Tests schreiben**

```python
def test_question_from_template_keeps_origin(self):   # POST …/questions/from-template/ → Question.template == template
def test_copy_event_keeps_template(self):
def test_unmark_rememberable_deletes_answers(self):    # PATCH rememberable False → RememberedAnswer.objects.filter(template=t).count() == 0
def test_prefill_filters(self):
    # choice ["a","b"], gemerkt "c", allow_other False → fehlt; allow_other True → "c"
    # multi gemerkt ["a","x","y"], Optionen ["a","b"], allow_other True → ["a","x"]; False → ["a"]
    # bool-Frage, gemerkt "ja" → fehlt; Vorlage nicht rememberable → fehlt; Frage ohne template → fehlt
def test_store_overwrites_but_never_clears(self):
```

- [ ] **Step 2: Fehlschlag prüfen** (`manage.py test participants manage events`).
- [ ] **Step 3: Umsetzen.** Admin-UI: Checkbox „Can be remembered in participant accounts“ mit Hinweis „Do not enable for health, religion or similar sensitive answers (e.g. accessibility, dietary needs for religious reasons) until data protection has approved it.“. Ausschalten fragt per `useConfirm()`: „Stored answers of all participants to this question will be deleted.“
- [ ] **Step 4: Tests grün** (Backend) und `npx tsc -b`.
- [ ] **Step 5: Commit** `feat: Fragen merken ihre Vorlage, Vorlagen sind merkbar`.

---

### Task 3: Anmelden am Konto (Mail-Link, Uni-Login, Abmelden)

**Files:**
- Create: `backend/participants/api.py`, `backend/participants/mails.py`
- Modify: `backend/registrations/urls.py` (Routen unter `account/`), `backend/participants/views.py` (`purpose=account`), `backend/participants/proofs.py` (`store_login` unverändert nutzbar; neu `new_pairing() -> str`)
- Modify: `backend/mailing/compose.py` (`login_link_mail(context)`), `backend/config/settings.py` (`CORS_ALLOW_HEADERS` + `"x-ticketbar-account"`)
- Test: `backend/participants/tests.py`

**Interfaces:**
- API (unter `/api/public/`, `_PublicView`-Muster aus `registrations/api.py`):
  - `POST account/login-link/ {email, language, next?}` antwortet immer 202 `{}`, auch bei ungültiger Adresse oder Drossel. Sonst entsteht ein `LoginLink`, und die Mail geht mit dem Schlüssel `login:<id>` per `send_once`. Der Link lautet `{TICKETBAR_PUBLIC_BASE_URL}/konto/link#<key>`.
  - `POST account/login-link/info/ {key}`:
    - gültig: 200 `{email}`;
    - unbekannt, abgelaufen oder benutzt: 400 `link_invalid`;
    - ändert nichts.
  - `POST account/login-link/redeem/ {key}`:
    - Erfolg: 200 `{session, next}`. Der Link ist danach benutzt; beim ersten Mal entsteht das Konto. Art der Sitzung `mail`.
    - Sonst 400 `link_invalid`.
  - `POST account/uni/ {pairing}`: holt den `UniProof` per `proofs.claim`.
    - Erfolg: 200 `{session}`. Konto per `get_or_create_account(proof.email, Name aus Nachweis)`. Art `uni`, Claims und `uni_login_at = proof.created_at`.
    - 400 `proof_expired`, `proof_no_email` oder `link_invalid` (unbekannte Kopplung).
  - `POST account/logout/` (Header `X-Ticketbar-Account`): 204, auch bei unbekannter Sitzung.
- OIDC:
  - `GET /oidc/participant/start/?purpose=account&lang=..` braucht keine `pairing`. Der Server erzeugt `new_pairing()` und merkt es in der Fenster-Sitzung. Die `Sec-Fetch-Site`-Prüfung entfällt für diesen Zweck, weil keine Kopplung von außen kommt.
  - Der Callback leitet bei `purpose=account` nach `{TICKETBAR_PUBLIC_BASE_URL}/konto#login=<pairing>` um. Bei fehlender Adresse lautet das Ziel `#error=proof_no_email`, bei Abbruch `#error=aborted`.
  - Die Redirect-URI bleibt `/oidc/participant/callback/`.
- Produces: `participants.api.account_from_request(request, now) -> AccountSession | None`. Gibt `None` zurück, wenn kein Header da ist; ist der Header ungültig, wirft es `AccountError("session_expired")`.

- [ ] **Step 1: Tests schreiben**

```python
def test_login_link_same_answer_for_unknown_and_throttled(self):  # 4. Anfrage in 15 Min → 202, 3 Mails in outbox
def test_login_link_mail_key_and_url(self):                       # SentMail.key == f"login:{link.id}", URL endet auf "/konto/link#..."
def test_link_info_shows_address(self):
def test_redeem_once_creates_account_and_mail_session(self):      # zweites Redeem → 400 link_invalid
def test_redeem_expired_link(self):                               # +16 Min → link_invalid
def test_next_rejects_foreign_targets(self):                       # "https://evil", "//evil", "/manage" → next == ""
def test_uni_account_login_via_existing_callback(self):            # start purpose=account → callback (fetch_claims gemockt) → 302 auf PUBLIC/konto#login=…; POST account/uni/ → session kind uni
def test_uni_account_login_creates_no_user(self):                   # User.objects.count() unverändert
def test_logout_ends_session(self):
```

- [ ] **Step 2: Fehlschlag prüfen** (`manage.py test participants`).
- [ ] **Step 3: Umsetzen.** Mailtext im Stil von `team_invitation_mail`, in `LoginLink.language`: Betreff „Your ticketBAR sign-in link“ / „Ihr Anmeldelink für ticketBAR“, Gültigkeit 15 Minuten, Hinweis „If you did not request this, ignore this e-mail.“
- [ ] **Step 4: Tests grün.**
- [ ] **Step 5: Commit** `feat: Anmelden am Konto per Mail-Link und Uni-Login`.

---

### Task 4: Konto-API (Daten, Anmeldungen, gemerkte Angaben, Löschen)

**Files:**
- Modify: `backend/participants/api.py`, `backend/registrations/urls.py`
- Test: `backend/participants/tests.py`

**Interfaces:**
- Alle Routen verlangen `X-Ticketbar-Account`; fehlt er oder ist er ungültig, kommt 401 `session_expired`.
  - `GET account/`: liefert
    - `{email, title, first_name, last_name, language, kind, uni_valid_until}`;
    - `registrations`: `[{event_title, starts_at, ends_at, status, token, organizer}]`, alle `Registration` mit `email__iexact=account.email`, neueste Veranstaltung zuerst;
    - `remembered`: `[{template, label, kind, options, option_labels, allow_other, value}]`. Label und Optionen in `?lang=`, nur Vorlagen mit `rememberable`.
  - `PATCH account/ {title?, first_name?, last_name?, language?}` liefert dieselbe Form wie GET.
  - `PUT account/remembered/<template_id>/ {value}`: Der Wert wird wie eine Antwort auf diese Vorlage geprüft, mit `validate_answers`-Logik auf einer ungespeicherten `Question` aus `template.question_fields()`. Ergebnis 200 bzw. 400 `invalid` mit `fields`.
  - `DELETE account/remembered/<template_id>/` → 204.
  - `DELETE account/` → 204. Löscht das Konto (mit Sitzungen und gemerkten Angaben), alle `LoginLink` der Adresse und alle `SentMail` mit Präfix `login:`/`acct-expire:` an die Adresse. Anmeldungen bleiben.

- [ ] **Step 1: Tests schreiben**

```python
def test_account_lists_registrations_by_address(self):   # Anmeldung mit email_verified_at=None erscheint trotzdem; fremde Adresse nicht
def test_purged_registrations_disappear(self):            # retention.run() → Liste leer
def test_remembered_edit_validates(self):                  # choice-Vorlage, PUT "zzz" ohne allow_other → 400
def test_delete_account_keeps_registrations(self):         # Registration bleibt, Account/Session/LoginLink/SentMail(login:) weg
def test_account_header_grants_nothing_in_manage(self):    # GET /api/whoami/ mit Header → nicht angemeldet; GET /api/manage/events/ → 403
def test_invalid_session_401(self):
```

- [ ] **Step 2–4:** Fehlschlag, Umsetzung, grün (`manage.py test participants`).
- [ ] **Step 5: Commit** `feat: Konto-API mit Anmeldungen und gemerkten Angaben`.

---

### Task 5: Anmeldung mit Konto

**Files:**
- Modify: `backend/registrations/api.py` (`RegisterView`, `UniLoginView`, `PublicEventView`), `backend/registrations/services.py` (`register`), `backend/registrations/serializers.py` (`RegistrationInputSerializer.remember`, `public_event` Fragen + `remember: bool`)
- Test: `backend/registrations/tests/test_account_register.py` (neu)

**Interfaces:**
- Consumes: `account_from_request`, `session_proof`, `remember.store`, `remember.prefill`, `get_or_create_account`.
- `services.register(..., proof=None, verified_email: bool = False)`: Mit `verified_email=True` gilt `email_verified_at = now` (wie beim Nachweis).
- `RegisterView` mit gültiger Konto-Sitzung:
  - Ohne Uni-Nachweis-Header: `email = account.email`, `verified_email=True`, `proof = session_proof(...)` (darf `None` sein).
  - Mit Uni-Nachweis-Header: Weicht die Adresse des Nachweises von der Kontoadresse ab, wird die Sitzung ignoriert (Ruling „Zwei Identitäten“).
  - Body `remember: true`:
    - mit Sitzung gleicher Adresse: `remember.store`;
    - mit Nachweis ohne Konto: `get_or_create_account(proof.email, …)`, dann `remember.store`;
    - sonst ignoriert.
  - Ungültiger Header: 401 `session_expired`.
- `PublicEventView` mit gültigem Header: liefert zusätzlich `account: {email, title, first_name, last_name, kind, prefill}` (`prefill` aus `remember.prefill`). Ohne Header ist die Antwort unverändert. Fragen bekommen `remember: bool` (merkbare Vorlage).
- `UniLoginView`: Gibt es ein Konto zur Adresse des Nachweises, startet eine Uni-Sitzung, und die Antwort enthält zusätzlich `account_session: <key>` (§5.2 letzter Punkt). Die Kopplung wird wie bisher einmal eingelöst.

- [ ] **Step 1: Tests schreiben**

```python
def test_register_with_mail_session_uses_account_email_and_skips_opt_in(self):
def test_mail_session_never_uni_proof(self):            # Uni-Adresse, Mail-Sitzung, Uni-Code-Kontingent → 409 uni_login_required
def test_uni_session_opens_uni_quota_within_12h(self):  # +13h → nur öffentlich
def test_register_expired_session(self):                # 401 session_expired, keine Anmeldung
def test_remember_with_proof_creates_account(self):     # kein Konto vorher → Account(email=proof.email), RememberedAnswer gesetzt, keine Sitzung in Antwort
def test_remember_never_into_other_address(self):       # Sitzung a@x + Nachweis b@uni + remember → Konto a@x unverändert
def test_uni_claim_returns_account_session_if_account_exists(self):
def test_public_event_prefill_only_with_header(self):
```

- [ ] **Step 2–4:** Fehlschlag, Umsetzung, grün (`manage.py test registrations participants`).
- [ ] **Step 5: Commit** `feat: Anmeldung mit Konto – Vorausfüllen und Merken`.

---

### Task 6: Hintergrundlauf und Mustermails

**Files:**
- Modify: `backend/participants/accounts.py` (`purge(now) -> dict`, `expire_inactive(now) -> dict`), `backend/participants/mails.py` (`send_expiry_notice(account)`), `backend/mailing/compose.py` (`account_expiry_mail(context)`)
- Modify: `backend/common/management/commands/tick.py` (Schritte `accounts_purge`, `accounts_expire` vor `retry_pending`)
- Modify: `backend/mailing/management/commands/mail_samples.py` (Login-Link, Ankündigung)
- Test: `backend/participants/tests.py`

**Interfaces:**
- `purge(now)` erledigt Folgendes:
  - löscht Sitzungen, die 30 Tage nicht benutzt wurden;
  - leert die Claims von Uni-Sitzungen mit `uni_login_at <= now - 12h`;
  - löscht `LoginLink`, die älter als 1 Tag sind;
  - löscht versandte `SentMail` `login:`/`acct-expire:`, die älter als 2 Tage sind.
- `expire_inactive(now)` hat zwei Schritte:
  - **Ankündigung:** Konten mit `last_login_at <= now - (730 - 30) Tage` und ohne Ankündigung bekommen eine Mail mit dem Schlüssel `acct-expire:<id>:<last_login_at.date().isoformat()>`. Danach wird `expiry_notice_sent_at = now` gesetzt.
  - **Löschung:** wie `DELETE account/`, für Konten mit `last_login_at <= now - 730 Tage` und `expiry_notice_sent_at <= now - 30 Tage`.

- [ ] **Step 1: Tests schreiben**

```python
def test_notice_then_delete(self):
def test_login_after_notice_cancels_deletion(self):
def test_purge_clears_old_claims_and_login_mails(self):
def test_tick_runs_account_steps(self):  # call_command("tick") ohne Fehler, Schritte im Log
```

- [ ] **Step 2–4:** Fehlschlag, Umsetzung, grün; `docker compose exec backend python manage.py mail_samples` erzeugt beide Muster in Mailpit.
- [ ] **Step 5: Commit** `feat: Konten im Hintergrundlauf – Ablauf, Ankündigung, Aufräumen`.

---

### Task 7: Kontoseite `/konto` (öffentliches Bundle, lazy)

**Files:**
- Create: `frontend/src/public/pages/AccountPage.tsx` (Routen `/konto` und `/konto/link`), `frontend/src/public/lib/account.ts`, `frontend/src/public/lib/account.test.ts`, `frontend/src/public/locales/account.de.json`, `frontend/src/public/locales/account.en.json`
- Modify: `frontend/src/public/router.tsx` (beide Routen mit `lazy`), `frontend/src/public/i18n.ts` (`addDictionary(lang: Lang, dict: Record<string, string>): void`), `frontend/src/public/api.ts` (Konto-Aufrufe), `frontend/src/public/lib/errors.ts` (+ `session_expired`, `link_invalid`, `account_mismatch`), `frontend/src/public/locales.test.ts` (Konto-Wörterbücher gleiche Keys)
- Test: `frontend/src/public/lib/account.test.ts`

**Interfaces:**
- `lib/account.ts`:
  - `STORAGE_KEY = "ticketbar.account"`.
  - `loadSession(): string | null`, `saveSession(key: string): void`, `clearSession(): void`. Alle in `try/catch`, damit gesperrter Speicher nicht zum Absturz führt.
  - `safeNext(value: string | null): string`: gibt `""` zurück, wenn `value` nicht auf `^/e/[a-z0-9-]+$` passt.
  - `fragmentLogin(hash: string): { pairing?: string; error?: string }`.
- `api.ts`:
  - `requestLoginLink(email, lang, next)`, `linkInfo(key)`, `redeemLink(key)`, `exchangeUniLogin(pairing)`;
  - `getAccount(session, lang)`, `patchAccount(session, body)`, `putRemembered(session, templateId, value)`, `deleteRemembered(session, templateId)`, `deleteAccount(session)`, `logoutAccount(session)`.
  - Alle schicken `X-Ticketbar-Account`, alle mit `credentials: "omit"`.
- Seite `/konto`:
  - **ohne Sitzung:** Knopf „Mit Uni-Login“ (Navigation auf `startUrl` mit `purpose=account`) und Formular „Link per E-Mail“. Danach gleiche Bestätigung: „If the address is correct, we have sent you a link.“ `next` wird vorher im `sessionStorage` gemerkt.
  - **beim Laden:** `#login=` → POST `exchangeUniLogin`, Fragment entfernen (`history.replaceState`), `saveSession`, dann zu `next` oder Kontoansicht. `#error=` zeigt `publicErrorText`.
  - **mit Sitzung:**
    - Kopfzeile „Signed in as {{email}}“ mit „Sign out“;
    - Abschnitte „My registrations“ (kommend/vergangen, Link `/r/<token>`), „Name“ (bearbeitbar), „Remembered answers“ (Feld je Antwort mit `QuestionField`, Speichern/Löschen);
    - „Delete account“ mit `ConfirmDialog`: „Your account, its sessions and remembered answers will be deleted. Your registrations stay with their events.“
  - `PageLayout` mit `intro`.
- Seite `/konto/link`:
  - liest den Schlüssel aus dem Fragment und ruft `linkInfo` auf;
  - zeigt „Sign in as {{email}}?“ mit Knopf „Sign in“, der `redeemLink` aufruft, dann `saveSession`, dann weiter zu `next` oder `/konto`;
  - bei `link_invalid` erscheint ein Hinweis und ein Link zu `/konto`.

- [ ] **Step 1: Tests schreiben** (`account.test.ts`): `safeNext` (`"/e/abc"` ok; `"//evil"`, `"https://x"`, `"/manage"` → `""`), `fragmentLogin`, Storage-Funktionen bei werfendem `localStorage` → `null` ohne Ausnahme. `router` enthält `/konto` mit `lazy` (in `folderRoutes.test.ts`-Stil).
- [ ] **Step 2–4:** Fehlschlag, Umsetzung, grün (`npm test`, `npx tsc -b`). `npm run check:bundle`: Die Kontoseite erscheint nicht in der Liste des Einstiegs, das Budget hält.
- [ ] **Step 5: Commit** `feat: Kontoseite für Teilnehmende`.

---

### Task 8: Formular mit Konto

**Files:**
- Modify: `frontend/src/public/pages/EventPage.tsx`, `frontend/src/public/components/RegistrationForm.tsx`, `frontend/src/public/components/UniLogin.tsx` (`onProof` liefert optional `account_session`), `frontend/src/public/lib/form.ts`, `frontend/src/public/lib/uniLogin.ts` (`UniProof.account_session?: string`), `frontend/src/public/api.ts` (`getEvent` und `register` mit optionaler Sitzung), `frontend/src/public/locales/de.json`
- Test: `frontend/src/public/lib/form.test.ts`, `frontend/src/public/lib/account.test.ts`

**Interfaces:**
- `form.ts`:
  - `prefillFromAccount(values: FormValues, account: PublicAccount): FormValues`. Setzt E-Mail fest, füllt Titel/Vor-/Nachname, wo leer, und füllt `account.prefill` nur in leere Antworten (eine Vorauswahl per `?a=` bleibt).
  - `rememberOffer(account: PublicAccount | null, proof: UniProof | null): "remember" | "create" | null`:
    - Sitzung vorhanden und gleiche Adresse wie ein vorhandener Nachweis (oder kein Nachweis) → `"remember"`;
    - Nachweis ohne Konto-Sitzung → `"create"`;
    - sonst `null`.
  - `sessionAfterError(code: string, session: string | null): string | null` verwirft die Sitzung bei `session_expired`.
- `buildBody` schickt `remember: boolean`.
- `EventPage`:
  - **Sitzung:** nicht im Embed aus `loadSession()`, sonst nur aus `account_session` des Uni-Fensters (React-State).
  - **Neuer Nachweis:** Hat er eine andere Adresse als das Konto, wird die Sitzung verworfen. Auf der eigenen Seite gilt das auch für den Speicher.
  - **Kopfzeile:** „Signed in as {{email}} (account)“ mit „Sign out“; Abmelden ruft `logoutAccount` und `clearSession` auf.
  - **Ohne Sitzung auf ticketBAR:** Link „Sign in to your account“ auf `/konto` mit `next` = aktuelle Veranstaltung.
  - **Im Embed:** Link „Open account on ticketBAR“ (`/konto`, neuer Tab).
  - **Häkchen:** „Remember these details in my account“ bzw. „Create an account and remember these details“, vorbelegt aus.
- Kein neuer Speicherzugriff im Embed (Test über eine reine Funktion `sessionSource(embed: boolean): "storage" | "memory"`).

- [ ] **Step 1: Tests schreiben:**
  - `prefillFromAccount`: E-Mail fest, `?a=`-Vorauswahl bleibt, nur leere Felder werden gefüllt.
  - `rememberOffer`: alle vier Fälle, auch verschiedene Adressen → `null`.
  - `sessionAfterError`: verwirft die Sitzung bei `session_expired`.
  - `sessionSource(true) === "memory"`.
- [ ] **Step 2–4:** Fehlschlag, Umsetzung, grün (`npm test`, `npx tsc -b`, `npm run check:dialogs`, **`npm run check:bundle` ≤ 120 KiB**).
- [ ] **Step 5: Commit** `feat: Formular füllt aus dem Konto vor und merkt Angaben`.

---

### Task 9: Doku, Datenschutz, Demo, Browserprüfung

**Files:**
- Create: `website/anleitung/konto.md` (+ Eintrag in `website/mkdocs.yml`)
- Modify:
  - `website/anleitung/fragen.md` und `website/anleitung/systemverwaltung.md` (merkbare Vorlagen);
  - `website/anleitung/anmelden.md` (Konto im Formular);
  - `frontend/src/legal/content/datenschutz.de.md`, `frontend/src/legal/content/datenschutz.en.md`;
  - `CLAUDE.md`;
  - `backend/events/management/commands/seed_demo.py` (Vorlage „Ernährung“ bleibt nicht merkbar, eine harmlose Vorlage wie „Fachbereich“ wird merkbar).

**Inhalt:**
- **Anleitung:** Konto für Teilnehmende (beide Wege, was es zeigt, Merken, Löschen, Inaktivität 2 Jahre) sowie die Systemverwaltung „merkbar“ mit dem Art.-9-Hinweis.
- **Datenschutz:**
  - Konto (Adresse, Name, Sprache, gemerkte Angaben);
  - Sitzungsschlüssel im `localStorage` von ticketBAR, nicht im Embed;
  - Uni-Merkmale höchstens 12 Stunden;
  - Mail-Link 15 Minuten;
  - Löschung nach 2 Jahren ohne Login mit Ankündigung;
  - Löschen jederzeit im Konto.
- **CLAUDE.md:**
  - App `participants` um Konto ergänzen;
  - Header `X-Ticketbar-Account`, Seite `/konto`;
  - Mail-Schlüssel außerhalb von `tl:` (`login:`, `acct-expire:`).

- [ ] **Step 1:** Texte schreiben.
- [ ] **Step 2: Gesamtprüfung:**
  - Backend: alle Tests, ruff, `makemigrations --check`.
  - Frontend: `tsc -b`, `npm test`, `check:dialogs`, `check:bundle`.
- [ ] **Step 3: Im Browser gegen den Dev-Keycloak:**
  - Mail-Link anfordern → Mailpit → Einlöse-Seite zeigt die Adresse → Konto.
  - Uni-Login auf `/konto` → Konto.
  - Veranstaltungsseite: vorausgefüllt, Häkchen merken, zweite Veranstaltung füllt die Antwort vor.
  - Embed: Uni-Fenster mit vorhandenem Konto füllt vor; `localStorage` bleibt leer.
  - Konto löschen: Anmeldungen bleiben in der Verwaltung sichtbar.
- [ ] **Step 4: Commit** `docs: Konto für Teilnehmende in Anleitung, Datenschutz, CLAUDE.md`.
