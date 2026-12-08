// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Shapes of the session and management API (`backend/accounts/views.py`,
 *  `backend/manage/`). Datetimes are ISO strings. */

export interface OrganizerRef {
  slug: string;
  name: string;
}

export interface Whoami {
  authenticated: boolean;
  username?: string;
  first_name?: string;
  last_name?: string;
  email?: string;
  subject?: string;
  is_staff?: boolean;
  language?: string;
  csrf_token: string;
  ai_enabled: boolean;
  /** Default attribute of the university login rules. */
  groups_claim: string;
  content_default_language: string;
  content_translation_enabled: boolean;
  // Management roles (all false/empty for guests).
  can_create_events: boolean;
  is_system_admin: boolean;
  admin_organizers: OrganizerRef[];
  creatable_organizers: OrganizerRef[];
  /** The user's own memberships with their level (no system-admin extras). */
  member_organizers: (OrganizerRef & { role: MemberRole })[];
  /** Limits of the days editor (`backend/events/schedule.py`). */
  schedule: ScheduleLimits;
}

export interface ScheduleLimits {
  start_hour_min: number;
  start_hour_max: number;
  step_minutes: number;
  max_duration_minutes: number;
  max_days: number;
}

// --- Organizers, members, login rules, users --------------------------------------

/** Level within an organizer: admin, editor ("Redaktion"), member. */
export type MemberRole = "admin" | "editor" | "member";

export interface Organizer {
  id: number;
  slug: string;
  name: string;
  contact_email: string;
  consent_label: string;
  retention_days: number;
  is_admin: boolean;
  /** Folder on the public start page; null = top level. Writable by system admins only. */
  folder: number | null;
  /** The user's level (system admins without a membership: "admin"); null e.g. for group-only access. */
  role: MemberRole | null;
}
export type OrganizerInput = Pick<Organizer, "slug" | "name"> &
  Partial<Pick<Organizer, "contact_email" | "consent_label" | "retention_days" | "folder">>;
export type OrganizerPatch = Partial<Pick<Organizer, "name" | "contact_email" | "consent_label" | "retention_days" | "folder">>;

/** Folder of the public start page (sorts organizers; no rights or settings). */
export interface Folder {
  id: number;
  name: string;
  slug: string;
  parent: number | null;
  children_count: number;
  organizers_count: number;
}
export type FolderInput = Pick<Folder, "name" | "slug" | "parent">;
export type FolderPatch = Partial<FolderInput>;

/** Member of an organizer; `name`/`email` are masked for non-admins (except the own entry). */
export interface OrganizerMember {
  user_id: number;
  name: string;
  email: string;
  role: MemberRole;
  added_by: string | null;
  added_at: string;
  is_self: boolean;
}

/** Open invitation to join an organizer (never admin level). */
export interface OrganizerInvitation {
  id: number;
  /** Masked unless `can_manage`. */
  email: string;
  role: Exclude<MemberRole, "admin">;
  invited_by: string | null;
  created_at: string;
  expires_at: string;
  /** Admins and the inviter may withdraw (and renew) it. */
  can_manage: boolean;
}

export interface MembersPage {
  my_role: MemberRole;
  members: OrganizerMember[];
  invitations: OrganizerInvitation[];
}

/** Login rule of an organizer: everyone matching it may create events. Either all
 *  accounts, or the claim `claim_key` contains one of `claim_values`. */
export interface LoginRule {
  id: number;
  all_accounts: boolean;
  claim_key: string;
  claim_values: string[];
}

export interface LoginRuleList {
  /** Name of the groups claim of the login (preset of the attribute). */
  groups_claim: string;
  rules: LoginRule[];
}

export type LoginRuleInput = { all_accounts: true } | { claim_key: string; claim_values: string[] };

/** User search hit; `email` is masked (`a***@domain`) unless the searcher may see it. */
export interface UserHit {
  id: number;
  name: string;
  email: string;
}

// --- Venues ------------------------------------------------------------------

export interface Venue {
  id: number;
  organizer: string;
  name_de: string;
  name_en: string;
  directions_de: string;
  directions_en: string;
  accessibility_de: string;
  accessibility_en: string;
  street: string;
  postal_code: string;
  city: string;
  room: string;
  map_url: string;
  is_active: boolean;
}
export type VenueInput = Partial<Omit<Venue, "id" | "organizer">> & { name_de: string };

// --- Events, quotas, questions -----------------------------------------------

export type EventStatus = "draft" | "published" | "paused" | "ended" | "cancelled";
export type EventTransition = "publish" | "pause" | "resume" | "end";

export interface QuotaUsage {
  held: number;
  confirmed: number;
  pending: number;
  waitlisted: number;
}

/** Quota as embedded in an event (list/detail). */
export interface QuotaSummary extends QuotaUsage {
  id: number;
  name: string;
  seats: number;
}

/** One day of an event: calendar date and start time (Europe/Berlin), duration in minutes. */
export interface EventDay {
  date: string;
  start_time: string;
  duration_minutes: number;
}

export interface Event {
  id: number;
  uuid: string;
  slug: string;
  organizer: OrganizerRef;
  status: EventStatus;
  locked_by_admin: boolean;
  /** Shown on the start page and in the organizer's list (stays reachable by link either way). */
  listed: boolean;
  ics_sequence: number;
  title_de: string;
  title_en: string;
  summary_de: string;
  summary_en: string;
  description_de: string;
  description_en: string;
  venue: number | null;
  location_text: string;
  online_url: string;
  /** Read-only: first start and last end, derived from `days`. */
  starts_at: string | null;
  ends_at: string | null;
  days: EventDay[];
  registration_opens_at: string | null;
  registration_closes_at: string | null;
  require_email_verification: boolean;
  verification_hours: number;
  max_companions: number;
  promote_until_hours_before: number | null;
  /** 0–3 distinct days (1–60) before the start. */
  reminder_days: number[];
  attendance_enabled: boolean;
  attendance_request_days: number;
  attendance_deadline_days: number;
  contact_email: string;
  submissions_enabled: boolean;
  submissions_open_at: string | null;
  submissions_close_at: string | null;
  /** Allowed durations of a submitted contribution in minutes (5–480). */
  submission_durations: number[];
  /** Null: unlimited. */
  submission_limit: number | null;
  submission_hint_de: string;
  submission_hint_en: string;
  personal_data_deleted_at: string | null;
  quotas: QuotaSummary[];
  /** Placed items of the program per day (`YYYY-MM-DD`). */
  placed_by_date: Record<string, number>;
}
type EventReadOnly = "id" | "uuid" | "slug" | "organizer" | "status" | "locked_by_admin" | "ics_sequence" | "personal_data_deleted_at" | "quotas" | "placed_by_date" | "starts_at" | "ends_at";
export type EventPatch = Partial<Omit<Event, EventReadOnly>>;
export type EventInput = EventPatch & {
  organizer: string;
  title_de: string;
  /** Without days the event is a draft with the date still open. */
  days?: EventDay[];
};

export interface EventFilter {
  status?: EventStatus;
  organizer?: string;
  q?: string;
}

export type QuotaAccess = "public" | "code";
export type QuotaAcceptance = "auto" | "review" | "auto_until";
export type QuotaWhenFull = "waitlist" | "closed";

export interface Quota extends QuotaUsage {
  id: number;
  name: string;
  position: number;
  seats: number;
  access: QuotaAccess;
  opens_at: string | null;
  closes_at: string | null;
  acceptance: QuotaAcceptance;
  auto_limit: number | null;
  when_full: QuotaWhenFull;
  release_to: number | null;
  release_at: string | null;
  released_at: string | null;
  /** Only people with a university login may book; the rule is all accounts or attribute + values. */
  uni_only: boolean;
  uni_all_accounts: boolean;
  uni_claim_key: string;
  uni_claim_values: string[];
}
export type QuotaInput = Partial<Omit<Quota, "id" | "released_at" | keyof QuotaUsage>>;

export type QuestionKind = "choice" | "multi" | "bool" | "text";

export interface Question {
  id: number;
  position: number;
  label_de: string;
  label_en: string;
  hint_de: string;
  hint_en: string;
  kind: QuestionKind;
  options: string[];
  options_en: string[];
  required: boolean;
  /** Asked in the registration form (false: only as a follow-up question). */
  in_form: boolean;
  /** Free text besides the options (kind choice/multi only). */
  allow_other: boolean;
  /** Event questions only: people who answered and who could have (`answer_base`). */
  answered?: number;
  answer_base?: number;
}
export type QuestionInput = Partial<Omit<Question, "id" | "answered" | "answer_base">>;

/** Reusable question of the instance (managed by sysadmins, applied to events as a copy). */
export interface QuestionTemplate extends Question {
  is_active: boolean;
  updated_at: string;
  updated_by_name: string;
}
export type QuestionTemplateInput = Partial<Omit<QuestionTemplate, "id" | "updated_at" | "updated_by_name">>;

// --- Invite codes --------------------------------------------------------------

export type InviteKind = "personal" | "shared";

export interface InviteCode {
  id: number;
  quota_id: number;
  code: string;
  kind: InviteKind;
  email: string;
  uses: number;
  max_uses: number;
  expires_at: string | null;
  link: string;
  sent_at: string | null;
}

export interface InviteCodeInput {
  quota_id: number;
  kind: InviteKind;
  count?: number;
  max_uses?: number;
  emails?: string[];
  expires_at?: string | null;
}

export type CodeSendResult = "sent" | "not_found" | "no_email" | "already_sent" | "expired";

// --- Team ----------------------------------------------------------------------

export interface TeamMember {
  user_id: number;
  name: string;
  /** Masked unless the viewer is an organizer admin or it is the viewer's own entry. */
  email: string;
}

export interface TeamInvitation {
  id: number;
  email: string;
  expires_at: string;
}

export interface Team {
  members: TeamMember[];
  invitations: TeamInvitation[];
}

interface InvitationBase {
  expired: boolean;
  accepted: boolean;
}
/** What an invitation is about: a team seat for one event or a membership of an organizer. */
export type InvitationInfo =
  | (InvitationBase & { kind: "team"; event_title: string; organizer: string })
  | (InvitationBase & { kind: "organizer"; organizer: string; role: MemberRole });

/** Result of accepting: the event id (team) or the organizer slug (organizer). */
export type AcceptResult =
  | { kind: "team"; event_id: number }
  | { kind: "organizer"; organizer: string };

// --- Registrations ---------------------------------------------------------------

export type RegistrationStatus = "pending" | "confirmed" | "waitlisted" | "rejected" | "cancelled";
export type RegistrationAction = "accept" | "reject" | "cancel" | "offer" | "confirm_attendance";
export type BulkAction = "accept" | "reject" | "cancel";

/** Result of sending one question as a follow-up to the selected people. */
export interface BulkInquiryResult { sent: number; skipped: number }

export interface RegistrationListEntry {
  id: number;
  name: string;
  email: string;
  status: RegistrationStatus;
  email_unverified: boolean;
  quota: { id: number; name: string };
  companions: number;
  created_at: string;
  waitlist_position: number | null;
  attendance_due_at: string | null;
  attendance_confirmed_at: string | null;
}

export interface TimelineEntry {
  kind: string;
  data: Record<string, unknown>;
  actor_name: string | null;
  created_at: string;
}

export interface RegistrationDetail extends RegistrationListEntry {
  companion_names: string;
  language: string;
  status_changed_at: string | null;
  email_verified_at: string | null;
  answers: { question_id: number; label: string; value: unknown }[];
  timeline: TimelineEntry[];
}

export type AttendanceFilter = "open" | "confirmed";

export interface RegistrationFilter {
  status?: RegistrationStatus;
  attendance?: AttendanceFilter;
  quota?: number;
  q?: string;
  page?: number;
  page_size?: number;
}

export interface Page<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

/** Per-id outcome of a bulk request: "ok", "not_found" or an error code. */
export interface BulkResults<R extends string = string> {
  results: Record<string, R>;
}

// --- Messages to participants ------------------------------------------------------

export type MessageStatus = "confirmed" | "pending" | "waitlisted";
export type MessageCounts = Record<MessageStatus, number>;
export type MessageAudience = "statuses" | "selected";

export interface MessageEntry {
  id: number;
  created_at: string;
  subject_de: string;
  audience: MessageAudience;
  statuses: MessageStatus[];
  recipient_count: number;
  sent_count: number;
  open_count: number;
  author_name: string | null;
}

export interface MessageRecipient {
  registration_id: number;
  name: string;
  status: RegistrationStatus;
  delivery: "mailed" | "pending" | "not_sent";
}

export interface MessageDetail extends MessageEntry {
  subject_en: string;
  body_de: string;
  body_en: string;
  recipients: MessageRecipient[];
}

export interface MessageList {
  counts: MessageCounts;
  messages: MessageEntry[];
}

export interface MessageInput {
  subject_de: string;
  body_de: string;
  subject_en?: string;
  body_en?: string;
  audience: MessageAudience;
  statuses?: MessageStatus[];
  ids?: number[];
}

// --- Follow-up questions ("Nachfragen") -------------------------------------------------

export interface InquiryEntry {
  id: number;
  created_at: string;
  author_name: string;
  audience: MessageAudience;
  statuses: MessageStatus[];
  recipient_count: number;
  sent_count: number;
}

export interface InquiryInput {
  audience: MessageAudience;
  statuses?: MessageStatus[];
  ids?: number[];
}

// --- Info pages ("Seiten") ---------------------------------------------------------------

export type PageVisibility = "public" | "registered";

export interface ManagedPage {
  id: number;
  slug: string;
  title_de: string;
  title_en: string;
  /** Sanitized HTML (the server cleans it). */
  body_de: string;
  body_en: string;
  position: number;
  visibility: PageVisibility;
  is_published: boolean;
  updated_at: string;
}
export type PageInput = Partial<Omit<ManagedPage, "id" | "position" | "updated_at">>;

// --- Contributions ("Beiträge") and tracks -------------------------------------------------

export type ItemStatus = "submitted" | "accepted" | "rejected" | "withdrawn";
export type ItemKind = "session" | "break";

export interface Track {
  id: number;
  name_de: string;
  name_en: string;
  color: string;
  position: number;
}
export type TrackInput = Partial<Pick<Track, "name_de" | "name_en" | "color">>;

export interface ItemContributor {
  id: number;
  name: string;
  affiliation: string;
  registration: number | null;
}

export interface ManagedItem {
  id: number;
  kind: ItemKind;
  status: ItemStatus;
  title_de: string;
  title_en: string;
  abstract_de: string;
  abstract_en: string;
  duration_minutes: number;
  track: number | null;
  internal_note: string;
  contributors: ItemContributor[];
  /** Null for sessions and breaks created by the team. */
  submitted_by: { id: number; name: string; email: string; status: RegistrationStatus } | null;
  consent_at: string | null;
  decided_at: string | null;
  decision_notified_at: string | null;
  created_at: string;
  version: number;
  date: string | null;
  start_time: string | null;
  room: number | null;
  plenary: boolean;
}

export interface ItemList {
  items: ManagedItem[];
  pending_notifications: number;
}

export interface ItemFilter {
  status?: ItemStatus;
  track?: number;
  kind?: ItemKind;
}

export type ItemDecision = "accepted" | "rejected" | "submitted";

export interface ContributorInput {
  name: string;
  affiliation: string;
  registration?: number | null;
}

export interface ItemInput {
  kind?: ItemKind;
  title_de?: string;
  title_en?: string;
  abstract_de?: string;
  abstract_en?: string;
  /** Text only for an invalid entry on an edit, so the API reports the field. */
  duration_minutes?: number | string;
  track?: number | null;
  internal_note?: string;
  /** `registration` keeps the link of an existing contributor to a registration (the server keeps it only for ones already on the item). */
  contributors?: ContributorInput[];
}

// --- Program planner ---------------------------------------------------------------------

export interface PlanDay {
  date: string;
  start: string;
  end: string;
}

export interface Room {
  id: number;
  name_de: string;
  name_en: string;
  position: number;
}

export interface PlanItem {
  id: number;
  kind: ItemKind;
  title_de: string;
  title_en: string;
  duration_minutes: number;
  track: number | null;
  date: string | null;
  start_time: string | null;
  room: number | null;
  plenary: boolean;
  version: number;
  changed_at: string | null;
  contributors: { name: string; affiliation: string }[];
}

export interface PlanWarning {
  code: string;
  items: number[];
  person?: string;
}

export interface Plan {
  days: PlanDay[];
  rooms: Room[];
  tracks: Track[];
  items: PlanItem[];
  warnings: PlanWarning[];
  snap_minutes: number;
  published: boolean;
  pending_schedule_notifications: number;
}

export interface PlacementInput {
  version: number;
  date: string | null;
  start_time: string | null;
  room: number | null;
  plenary: boolean;
}

export interface SuggestedPlacement {
  id: number;
  version: number;
  date: string;
  start_time: string;
  room: number;
}

export interface Suggestion {
  placements: SuggestedPlacement[];
  unplaced: number[];
}

export type RoomInput = Partial<Pick<Room, "name_de" | "name_en">>;
