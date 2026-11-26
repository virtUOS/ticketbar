# ticketBAR – Mitglieder einer Einrichtung

Stand: 2026-11-26, Entwurf zur Freigabe. Grundlage: `2026-11-24-ticketbar-design.md`
(§5 Rollen, §6.8 Datenschutz, §6.9 Themenbereiche, §7 Stufen).

## Warum

Wer Veranstaltungen anlegen darf, hängt heute an Gruppen aus dem Uni-Login
(Keycloak) oder an der Admin-Liste eines Veranstalters. Die Keycloak-Gruppen
sind schlecht gepflegt, nur wenige Personen dürfen sie ändern, und viele
Einrichtungen – das House of Innovation (HOI) etwa – sind Projekte mit Leuten
aus mehreren Bereichen, für die es keine passende Gruppe gibt. Einrichtungen
sollen deshalb in ticketBAR selbst festlegen, wer dazugehört, und Mitglieder
sollen weitere Personen (Kolleginnen, Hiwis) selbst aufnehmen können. Die
Anmeldung bleibt beim Uni-Login (OIDC).

„Einrichtung“ ist im Code und in der Oberfläche der **Veranstalter**
(`organizers.Organizer`).

## Ziele

- Je Veranstalter eine **Mitgliederliste** mit drei Stufen:
  - **Admin** – alles wie heute (Orte, Gruppen, Mitglieder, alle Veranstaltungen
    sperren/löschen, Einstellungen).
  - **Redaktion** – wie Mitglied; zusätzlich (ab Stufe 3) Nachrichten an
    Abonnierende aller Themenbereiche des Veranstalters.
  - **Mitglied** – Veranstaltungen anlegen; weitere Personen als Mitglied
    hinzufügen oder einladen.
- **Direkt hinzufügen**: Personen, die sich schon einmal angemeldet haben, über
  die vorhandene Personensuche.
- **Per Mail einladen**: persönlicher Link, Annahme nach Uni-Login mit Klick
  „Einladung annehmen“; gültig 14 Tage; erneut senden und zurückziehen möglich.
- Nachvollziehbar: „hinzugefügt von …, am …“ je Mitglied; „eingeladen von …“ je
  offener Einladung.

## Nicht-Ziele

- Keine benannten Teilgruppen innerhalb eines Veranstalters.
- Keine eigenen Passwörter oder Konten außerhalb des Uni-Logins.
- Mitteilungen an Teilnehmende (Stufe 2) und Themenbereiche/Abos/Nachrichten
  (Stufe 3) werden **nicht** hier gebaut; die Stufe „Redaktion“ wird nur
  angelegt, damit Stufe 3 daran andocken kann.
- Kein automatisches Annehmen beim Login ohne Klick (Modulierbar-Weg).

## Anti-Ziele

- Mitglieder dürfen **keine Teilnehmerdaten fremder Veranstaltungen** sehen:
  Teilnehmende einer Veranstaltung sieht und kontaktiert nur deren Team
  (§6.8). Mitgliedschaft allein gibt keinen Zugriff auf Veranstaltungen.
- Niemand verliert durch die Umstellung Rechte: bisherige Admins bleiben
  Admins, Keycloak-Gruppenfreigaben gelten weiter.
- Kein Weg, sich selbst oder andere ohne Admin-Recht zur Redaktion oder zum
  Admin zu machen.

## Ansätze (gewählt: A)

- **A – Einladungslink wie bei Veranstaltungsteams (gewählt).** Mail mit
  persönlichem Link, Annahme nach Login per Klick, 14 Tage, erneut senden,
  zurückziehen. Klappt auch, wenn der Uni-Login eine andere Adresse meldet als
  die eingeladene. Baut auf vorhandener Team-Einladung auf.
- B – Automatisch beim Login bei gleicher Mailadresse (Modulierbar): bequem,
  scheitert still bei abweichender Adresse (Alias/Kennung), keine Frist.
- C – Beides: zwei Wege zu testen und zu erklären.

Stufen: gewählt **C – zwei Mitgliedsstufen** (Mitglied, Redaktion) plus Admin;
verworfen „alle Mitglieder schreiben an alle Abonnierenden“ (zu offen) und
„Schreibrecht je Themenbereich“ (mehr Pflege; später als Verfeinerung möglich).

## Entwurf

**Daten**
- `organizers.Membership(organizer FK CASCADE, user FK CASCADE, role ∈
  {admin, editor, member}, added_by FK user SET_NULL null, added_at)`, eindeutig
  je `(organizer, user)`. `editor` = „Redaktion“.
- `organizers.OrganizerInvitation(organizer FK CASCADE, email (normalisiert),
  role ∈ {editor, member}, token (eindeutig, zufällig), invited_by FK SET_NULL,
  created_at, expires_at = +14 Tage, resent_count, accepted_at, accepted_by,
  accepted_email)` – Felder wie `events.TeamInvitation`. Admins werden nicht per
  Mail eingeladen, sondern nach dem Eintritt hochgestuft *(Entscheidung des
  Entwurfs: weniger Fehlerfläche)*.
- Migration: jeder `OrganizerAdmin` wird `Membership(role=admin)`
  (`added_by` leer); danach entfällt `OrganizerAdmin`. Alle Stellen, die
  Admins prüfen (`accounts/roles.py`, `manage/permissions.py`, Serializer,
  Seeds, Tests), lesen künftig `Membership.role == admin`.
- `GroupGrant` bleibt unverändert als zusätzlicher Weg.

**Rechte**
- `creatable_organizers(user)`: Systemadmin; Mitgliedschaft (jede Stufe);
  OIDC-Gruppenfreigabe wie bisher. Wie bisher gilt das nur für OIDC-Konten
  (mit `subject`) und Systemadmins.
- Mitgliederliste **sehen**: alle Mitglieder des Veranstalters; Mailadressen
  anderer für Nicht-Admins maskiert (wie Teamlisten).
- **Hinzufügen/Einladen**: Admin jede Stufe (Hinzufügen), Einladen als Mitglied
  oder Redaktion; Redaktion und Mitglied nur als **Mitglied**.
- **Stufe ändern**: nur Admins.
- **Entfernen**: nur Admins; jedes Mitglied darf **sich selbst austragen**.
  Der letzte Admin kann weder entfernt werden noch austreten (409 `last_admin`),
  außer durch einen Systemadmin.
- **Einladung zurückziehen/erneut senden**: Admins alle; andere nur ihre eigenen.
- Wer entfernt wird, legt keine neuen Veranstaltungen mehr an, bleibt aber in
  den Teams bestehender Veranstaltungen.
- Mitglieder sehen weiterhin nur Veranstaltungen, in deren Team sie sind
  (Anlegende kommen automatisch ins Team); Admins sehen alle des Veranstalters.

**Einladung annehmen**
- Mail mit Link `<PUBLIC_BASE_URL>/einladung/<token>` – dieselbe Seite wie bei
  Team-Einladungen; Backend-Endpunkte `invitations/<token>/` (Info, GET) und
  `…/accept/` (POST) erkennen beide Arten von Einladungen und melden die Art
  (`team` | `organizer`). GET ändert nichts.
- Annahme: Login erforderlich (nur OIDC-Konten); legt `Membership` mit der
  eingeladenen Stufe an; ist die Person schon Mitglied, bleibt die höhere Stufe
  (keine Herabstufung). Abgelaufen/zurückgezogen/angenommen → klare Meldung.
- Höchstens **eine offene Einladung je Adresse und Veranstalter**: erneutes
  Einladen derselben Adresse sendet die bestehende erneut (Frist neu, 14 Tage).
  Adresse eines bestehenden Mitglieds → 409 `already_member`.
- Mails: idempotent über `send_once`, Schlüssel `org-invite:<pk>` bzw.
  `org-invite:<pk>:<n>` beim erneuten Senden; Text nennt Veranstalter und
  einladende Person.
- Aufräumen: angenommene und abgelaufene Einladungen werden 30 Tage nach
  Annahme/Ablauf im `tick`-Lauf gelöscht (Mails mit). *(Entscheidung des
  Entwurfs, Datensparsamkeit)*

**Oberfläche**
- Einrichtungsbereich: die Seite „Admins“ wird zu **„Mitglieder“** und ist für
  alle Mitglieder erreichbar (übrige Einrichtungsseiten bleiben Admins
  vorbehalten). Einstieg für Mitglieder ohne Admin-Recht: Eintrag im Kontomenü
  bzw. in der Navigation „Meine Einrichtungen“ (eine Zeile je Veranstalter).
  ```
  Mitglieder                              [+ Person hinzufügen] [Per Mail einladen]
   Anna Beispiel  a.beispiel@uni…  Admin      hinzugefügt von R. Rolf, 20.11.
   Ben Muster     b***@uni…        Mitglied   hinzugefügt von A. Beispiel, 25.11.  [Entfernen]
   Offene Einladungen
   hiwi@uni-osnabrueck.de  Mitglied  eingeladen von B. Muster, 26.11.  [Erneut senden] [Zurückziehen]
  ```
- Dialog „Person hinzufügen“: Personensuche (vorhanden), Stufe (nur für Admins
  wählbar). Dialog „Per Mail einladen“: Adresse, Stufe (Admins: Mitglied/
  Redaktion; sonst fest Mitglied), Hinweis auf 14 Tage.
- Stufe ändern (Admins): Auswahl in der Zeile; Rückfragen per `useConfirm()`.
- `intro` am `PageHeader` erklärt die Stufen in einem Satz.
- `whoami` liefert zusätzlich `member_organizers: [{slug, name, role}]`.

## Dem Umsetzenden überlassen

- API-Pfade unter `/api/manage/organizers/<slug>/members/` bzw.
  `…/invitations/` und deren genaue Form.
- Ob die Einladungslogik von Team und Veranstalter einen gemeinsamen Helfer
  bekommt (empfohlen) oder getrennt bleibt.
- Die Platzierung des Einstiegs „Meine Einrichtungen“ im Kontomenü bzw. in der
  Navigation nach der Konvention von `@basicbar/ui`.
