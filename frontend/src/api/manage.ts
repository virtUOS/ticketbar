// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Typed functions for the management API (`/api/manage/`, backend/manage/urls.py).
 *  Names: resource + verb. All writes are POST/PATCH/DELETE with CSRF. */
import { downloadFile, json, request } from "./client";
import type {
  AcceptResult,
  BulkAction,
  BulkResults,
  CodeSendResult,
  Event,
  EventFilter,
  EventInput,
  EventPatch,
  EventTransition,
  LoginRule,
  LoginRuleInput,
  LoginRuleList,
  InvitationInfo,
  InviteCode,
  InviteCodeInput,
  MemberRole,
  BulkInquiryResult,
  InquiryEntry,
  InquiryInput,
  MessageDetail,
  MessageEntry,
  MessageInput,
  MessageList,
  MembersPage,
  Folder,
  FolderInput,
  FolderPatch,
  Organizer,
  OrganizerInvitation,
  OrganizerMember,
  OrganizerInput,
  OrganizerPatch,
  Page,
  ManagedPage,
  PageInput,
  ItemDecision,
  ItemFilter,
  ItemInput,
  Plan,
  PlacementInput,
  Room,
  RoomInput,
  Suggestion,
  SuggestedPlacement,
  ItemList,
  ManagedItem,
  Track,
  TrackInput,
  Question,
  QuestionInput,
  QuestionTemplate,
  QuestionTemplateInput,
  Quota,
  QuotaInput,
  RegistrationAction,
  RegistrationDetail,
  RegistrationFilter,
  RegistrationListEntry,
  Team,
  TeamInvitation,
  TeamMember,
  TimelineEntry,
  UserHit,
  Venue,
  VenueInput,
} from "./types";

const BASE = "/api/manage";
const enc = encodeURIComponent;

/** `?a=1&b=x` from the defined, non-empty values (or ""). */
function query(params: object): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") search.set(key, String(value));
  }
  const s = search.toString();
  return s ? `?${s}` : "";
}

// --- Folders ----------------------------------------------------------------------

export const listFolders = () => request<Folder[]>(`${BASE}/folders/`);
export const createFolder = (data: FolderInput) => request<Folder>(`${BASE}/folders/`, json("POST", data));
export const patchFolder = (id: number, data: FolderPatch) =>
  request<Folder>(`${BASE}/folders/${id}/`, json("PATCH", data));
export const deleteFolder = (id: number) => request<void>(`${BASE}/folders/${id}/`, json("DELETE"));

// --- Organizers -------------------------------------------------------------------

export const listOrganizers = () => request<Organizer[]>(`${BASE}/organizers/`);
export const getOrganizer = (slug: string) => request<Organizer>(`${BASE}/organizers/${enc(slug)}/`);
export const createOrganizer = (data: OrganizerInput) =>
  request<Organizer>(`${BASE}/organizers/`, json("POST", data));
export const patchOrganizer = (slug: string, data: OrganizerPatch) =>
  request<Organizer>(`${BASE}/organizers/${enc(slug)}/`, json("PATCH", data));
export const deleteOrganizer = (slug: string) =>
  request<void>(`${BASE}/organizers/${enc(slug)}/`, json("DELETE"));

export const getMembers = (slug: string) =>
  request<MembersPage>(`${BASE}/organizers/${enc(slug)}/members/`);
export const addMember = (slug: string, userId: number, role?: MemberRole) =>
  request<OrganizerMember>(`${BASE}/organizers/${enc(slug)}/members/`, json("POST", { user_id: userId, ...(role ? { role } : {}) }));
/** New invitation (201) or the renewed open one for this address (200). */
export const inviteMember = (slug: string, email: string, role?: Exclude<MemberRole, "admin">) =>
  request<OrganizerInvitation>(`${BASE}/organizers/${enc(slug)}/members/`, json("POST", { email, ...(role ? { role } : {}) }));
export const changeMemberRole = (slug: string, userId: number, role: MemberRole) =>
  request<OrganizerMember>(`${BASE}/organizers/${enc(slug)}/members/${userId}/`, json("PATCH", { role }));
export const removeMember = (slug: string, userId: number) =>
  request<void>(`${BASE}/organizers/${enc(slug)}/members/${userId}/`, json("DELETE"));
export const withdrawOrganizerInvitation = (slug: string, id: number) =>
  request<void>(`${BASE}/organizers/${enc(slug)}/invitations/${id}/`, json("DELETE"));
export const resendOrganizerInvitation = (slug: string, id: number) =>
  request<OrganizerInvitation>(`${BASE}/organizers/${enc(slug)}/invitations/${id}/resend/`, json("POST", {}));

export const listLoginRules = (slug: string) =>
  request<LoginRuleList>(`${BASE}/organizers/${enc(slug)}/rules/`);
export const createLoginRule = (slug: string, input: LoginRuleInput) =>
  request<LoginRule>(`${BASE}/organizers/${enc(slug)}/rules/`, json("POST", input));
export const deleteLoginRule = (slug: string, id: number) =>
  request<void>(`${BASE}/organizers/${enc(slug)}/rules/${id}/`, json("DELETE"));

// --- Users ------------------------------------------------------------------------

/** At least 3 characters, else 400 `query_too_short`. */
export const searchUsers = (q: string) => request<UserHit[]>(`${BASE}/users/${query({ q })}`);

// --- Venues -----------------------------------------------------------------------

export const listVenues = (organizer: string) =>
  request<Venue[]>(`${BASE}/venues/${query({ organizer })}`);
export const getVenue = (id: number) => request<Venue>(`${BASE}/venues/${id}/`);
export const createVenue = (organizer: string, data: VenueInput) =>
  request<Venue>(`${BASE}/venues/`, json("POST", { ...data, organizer }));
export const patchVenue = (id: number, data: Partial<VenueInput>) =>
  request<Venue>(`${BASE}/venues/${id}/`, json("PATCH", data));
/** 409 `venue_in_use` when an event uses it (deactivate instead). */
export const deleteVenue = (id: number) => request<void>(`${BASE}/venues/${id}/`, json("DELETE"));

// --- Events -----------------------------------------------------------------------

export const listEvents = (filter: EventFilter = {}) =>
  request<Event[]>(`${BASE}/events/${query(filter)}`);
export const getEvent = (id: number) => request<Event>(`${BASE}/events/${id}/`);
export const createEvent = (data: EventInput) => request<Event>(`${BASE}/events/`, json("POST", data));
export const patchEvent = (id: number, data: EventPatch) =>
  request<Event>(`${BASE}/events/${id}/`, json("PATCH", data));
/** Organizer admins only; `confirmTitle` must repeat the title when the event has registrations. */
export const deleteEvent = (id: number, confirmTitle?: string) =>
  request<void>(
    `${BASE}/events/${id}/`,
    json("DELETE", confirmTitle === undefined ? {} : { confirm_title: confirmTitle }),
  );
export const transitionEvent = (id: number, transition: EventTransition) =>
  request<Event>(`${BASE}/events/${id}/${transition}/`, json("POST", {}));
export const cancelEvent = (id: number) => request<Event>(`${BASE}/events/${id}/cancel/`, json("POST", {}));
export const lockEvent = (id: number) => request<Event>(`${BASE}/events/${id}/lock/`, json("POST", {}));
export const unlockEvent = (id: number) => request<Event>(`${BASE}/events/${id}/unlock/`, json("POST", {}));
export const copyEvent = (id: number) => request<Event>(`${BASE}/events/${id}/copy/`, json("POST", {}));

// --- Quotas -----------------------------------------------------------------------

export const listQuotas = (eventId: number) => request<Quota[]>(`${BASE}/events/${eventId}/quotas/`);
export const createQuota = (eventId: number, data: QuotaInput) =>
  request<Quota>(`${BASE}/events/${eventId}/quotas/`, json("POST", data));
export const patchQuota = (eventId: number, quotaId: number, data: QuotaInput) =>
  request<Quota>(`${BASE}/events/${eventId}/quotas/${quotaId}/`, json("PATCH", data));
export const deleteQuota = (eventId: number, quotaId: number) =>
  request<void>(`${BASE}/events/${eventId}/quotas/${quotaId}/`, json("DELETE"));

// --- Questions --------------------------------------------------------------------

export const listQuestions = (eventId: number) =>
  request<Question[]>(`${BASE}/events/${eventId}/questions/`);
export const createQuestion = (eventId: number, data: QuestionInput) =>
  request<Question>(`${BASE}/events/${eventId}/questions/`, json("POST", data));
export const patchQuestion = (eventId: number, questionId: number, data: QuestionInput) =>
  request<Question>(`${BASE}/events/${eventId}/questions/${questionId}/`, json("PATCH", data));
export const applyQuestionTemplate = (eventId: number, templateId: number) =>
  request<Question>(`${BASE}/events/${eventId}/questions/`, json("POST", { template: templateId }));
export const deleteQuestion = (eventId: number, questionId: number) =>
  request<void>(`${BASE}/events/${eventId}/questions/${questionId}/`, json("DELETE"));

// --- Invite codes -----------------------------------------------------------------

export const listCodes = (eventId: number, quotaId?: number) =>
  request<InviteCode[]>(`${BASE}/events/${eventId}/codes/${query({ quota: quotaId })}`);
export const createCodes = (eventId: number, data: InviteCodeInput) =>
  request<InviteCode[]>(`${BASE}/events/${eventId}/codes/`, json("POST", data));
export const sendCodes = (eventId: number, ids: number[], resend = false) =>
  request<BulkResults<CodeSendResult>>(`${BASE}/events/${eventId}/codes/send/`, json("POST", { ids, resend }));
/** Unused codes are deleted (`undefined`); used ones only expire and come back. */
export const deleteCode = (eventId: number, codeId: number) =>
  request<InviteCode | undefined>(`${BASE}/events/${eventId}/codes/${codeId}/`, json("DELETE"));

// --- Team -------------------------------------------------------------------------

export const getTeam = (eventId: number) => request<Team>(`${BASE}/events/${eventId}/team/`);
export const addTeamMember = (eventId: number, userId: number) =>
  request<TeamMember>(`${BASE}/events/${eventId}/team/`, json("POST", { user_id: userId }));
/** New invitation (201) or the renewed open one for this address (200). */
export const inviteTeamMember = (eventId: number, email: string) =>
  request<TeamInvitation>(`${BASE}/events/${eventId}/team/`, json("POST", { email }));
export const removeTeamMember = (eventId: number, userId: number) =>
  request<void>(`${BASE}/events/${eventId}/team/${userId}/`, json("DELETE"));
export const deleteTeamInvitation = (eventId: number, invitationId: number) =>
  request<void>(`${BASE}/events/${eventId}/team/invitations/${invitationId}/`, json("DELETE"));

/** Public (no login). */
export const getInvitation = (token: string) =>
  request<InvitationInfo>(`${BASE}/invitations/${enc(token)}/`);
export const acceptInvitation = (token: string) =>
  request<AcceptResult>(`${BASE}/invitations/${enc(token)}/accept/`, json("POST", {}));

// --- Registrations ----------------------------------------------------------------

export const listRegistrations = (eventId: number, filter: RegistrationFilter = {}) =>
  request<Page<RegistrationListEntry>>(`${BASE}/events/${eventId}/registrations/${query(filter)}`);
export const getRegistration = (eventId: number, registrationId: number) =>
  request<RegistrationDetail>(`${BASE}/events/${eventId}/registrations/${registrationId}/`);
export const actOnRegistration = (eventId: number, registrationId: number, action: RegistrationAction) =>
  request<RegistrationDetail>(
    `${BASE}/events/${eventId}/registrations/${registrationId}/${action}/`,
    json("POST", {}),
  );
export const addRegistrationNote = (eventId: number, registrationId: number, text: string) =>
  request<TimelineEntry>(
    `${BASE}/events/${eventId}/registrations/${registrationId}/notes/`,
    json("POST", { text }),
  );
export const bulkRegistrations = (eventId: number, action: BulkAction, ids: number[]) =>
  request<BulkResults>(`${BASE}/events/${eventId}/registrations/bulk/`, json("POST", { action, ids }));
/** The file and its Content-Disposition header (for the file name). */
export const exportRegistrations = (eventId: number, format: "csv" | "xlsx", lang?: string) =>
  downloadFile(`${BASE}/events/${eventId}/export.${format}${query({ lang })}`);

// --- Messages to participants -----------------------------------------------------

export const listMessages = (eventId: number) =>
  request<MessageList>(`${BASE}/events/${eventId}/messages/`);
export const getMessage = (eventId: number, id: number) =>
  request<MessageDetail>(`${BASE}/events/${eventId}/messages/${id}/`);
export const sendMessage = (eventId: number, input: MessageInput) =>
  request<{ message: MessageEntry; skipped: number }>(`${BASE}/events/${eventId}/messages/`, json("POST", input));

// --- Follow-up questions ("Nachfragen") ---------------------------------------------------

export const listInquiries = (eventId: number, questionId: number) =>
  request<InquiryEntry[]>(`${BASE}/events/${eventId}/questions/${questionId}/inquiries/`);
export const sendInquiry = (eventId: number, questionId: number, input: InquiryInput) =>
  request<{ inquiry: InquiryEntry; skipped: number }>(
    `${BASE}/events/${eventId}/questions/${questionId}/inquiries/`, json("POST", input));
export const bulkInquiry = (eventId: number, questionId: number, ids: number[]) =>
  request<BulkInquiryResult>(`${BASE}/events/${eventId}/registrations/bulk/`,
                             json("POST", { action: "inquiry", question_id: questionId, ids }));

// --- Info pages ("Seiten") --------------------------------------------------------------

export const getPreviewToken = (eventId: number) =>
  request<{ token: string }>(`${BASE}/events/${eventId}/preview-token/`);
export const listPages = (eventId: number) => request<ManagedPage[]>(`${BASE}/events/${eventId}/pages/`);
export const createPage = (eventId: number, data: PageInput) =>
  request<ManagedPage>(`${BASE}/events/${eventId}/pages/`, json("POST", data));
export const patchPage = (eventId: number, id: number, data: PageInput) =>
  request<ManagedPage>(`${BASE}/events/${eventId}/pages/${id}/`, json("PATCH", data));
export const deletePage = (eventId: number, id: number) =>
  request<void>(`${BASE}/events/${eventId}/pages/${id}/`, json("DELETE"));
export const orderPages = (eventId: number, ids: number[]) =>
  request<ManagedPage[]>(`${BASE}/events/${eventId}/pages/order/`, json("POST", { ids }));

// --- Contributions ("Beiträge") and tracks ------------------------------------------------

export const listTracks = (eventId: number) => request<Track[]>(`${BASE}/events/${eventId}/tracks/`);
export const createTrack = (eventId: number, data: TrackInput) =>
  request<Track>(`${BASE}/events/${eventId}/tracks/`, json("POST", data));
export const patchTrack = (eventId: number, id: number, data: TrackInput) =>
  request<Track>(`${BASE}/events/${eventId}/tracks/${id}/`, json("PATCH", data));
export const deleteTrack = (eventId: number, id: number) =>
  request<void>(`${BASE}/events/${eventId}/tracks/${id}/`, json("DELETE"));
export const orderTracks = (eventId: number, ids: number[]) =>
  request<Track[]>(`${BASE}/events/${eventId}/tracks/order/`, json("POST", { ids }));

export const listItems = (eventId: number, filter: ItemFilter = {}) =>
  request<ItemList>(`${BASE}/events/${eventId}/items/${query(filter)}`);
export const createItem = (eventId: number, data: ItemInput) =>
  request<ManagedItem>(`${BASE}/events/${eventId}/items/`, json("POST", data));
export const patchItem = (eventId: number, id: number, data: ItemInput) =>
  request<ManagedItem>(`${BASE}/events/${eventId}/items/${id}/`, json("PATCH", data));
export const deleteItem = (eventId: number, id: number) =>
  request<void>(`${BASE}/events/${eventId}/items/${id}/`, json("DELETE"));
export const decideItem = (eventId: number, id: number, decision: ItemDecision) =>
  request<ManagedItem>(`${BASE}/events/${eventId}/items/${id}/decide/`, json("POST", { decision }));
export const notifyDecisions = (eventId: number, note_de: string, note_en: string) =>
  request<{ sent: number }>(`${BASE}/events/${eventId}/items/notify/`, json("POST", { note_de, note_en }));
/** The file and its Content-Disposition header (for the file name). */
export const exportItems = (eventId: number, lang?: string) =>
  downloadFile(`${BASE}/events/${eventId}/items/export.csv${query({ lang })}`);

// --- Program planner ---------------------------------------------------------------------

export const getPlan = (eventId: number) => request<Plan>(`${BASE}/events/${eventId}/program/`);
export const patchPlan = (eventId: number, data: { snap_minutes: number }) =>
  request<Plan>(`${BASE}/events/${eventId}/program/`, json("PATCH", data));
export const placeItem = (eventId: number, id: number, data: PlacementInput) =>
  request<Plan>(`${BASE}/events/${eventId}/items/${id}/placement/`, json("PATCH", data));
export const listRooms = (eventId: number) => request<Room[]>(`${BASE}/events/${eventId}/rooms/`);
export const createRoom = (eventId: number, data: RoomInput) =>
  request<Room>(`${BASE}/events/${eventId}/rooms/`, json("POST", data));
export const patchRoom = (eventId: number, id: number, data: RoomInput) =>
  request<Room>(`${BASE}/events/${eventId}/rooms/${id}/`, json("PATCH", data));
/** `unplaced`: how many items were taken out of the plan with the room. */
export const deleteRoom = (eventId: number, id: number) =>
  request<{ unplaced: number }>(`${BASE}/events/${eventId}/rooms/${id}/`, json("DELETE"));
export const orderRooms = (eventId: number, ids: number[]) =>
  request<Room[]>(`${BASE}/events/${eventId}/rooms/order/`, json("POST", { ids }));
export const getSuggestion = (eventId: number) =>
  request<Suggestion>(`${BASE}/events/${eventId}/program/suggestion/`);
export const applySuggestion = (eventId: number, placements: SuggestedPlacement[]) =>
  request<Plan>(`${BASE}/events/${eventId}/program/apply/`, json("POST", { placements }));
export const publishProgram = (eventId: number, published: boolean) =>
  request<Plan>(`${BASE}/events/${eventId}/program/publish/`, json("POST", { published }));
export const notifySchedule = (eventId: number) =>
  request<{ sent: number }>(`${BASE}/events/${eventId}/program/notify-schedule/`, json("POST"));

// --- Question templates -------------------------------------------------------------

export const listQuestionTemplates = () => request<QuestionTemplate[]>(`${BASE}/question-templates/`);
export const createQuestionTemplate = (data: QuestionTemplateInput) =>
  request<QuestionTemplate>(`${BASE}/question-templates/`, json("POST", data));
export const patchQuestionTemplate = (id: number, data: QuestionTemplateInput) =>
  request<QuestionTemplate>(`${BASE}/question-templates/${id}/`, json("PATCH", data));
export const deleteQuestionTemplate = (id: number) =>
  request<void>(`${BASE}/question-templates/${id}/`, json("DELETE"));

// --- Machine translation (POST /api/translate/, outside /api/manage/) -----------------

export const translateText = (text: string, source: string, target: string, format: "text" | "html" = "text") =>
  request<{ translated: string }>("/api/translate/", json("POST", { text, source, target, format }));
