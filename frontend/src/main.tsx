// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import React from "react";
import ReactDOM from "react-dom/client";
import { Navigate, RouterProvider, createBrowserRouter } from "react-router-dom";
import "@fontsource-variable/plus-jakarta-sans";
import "./index.css";
import "./i18n";
import { ThemeProvider, TranslationFormProvider } from "@basicbar/ui";
import { translateContent } from "./translation";
import App, { Home } from "./App";
import { RequireRole } from "./components/RequireRole";
import { AcceptInvitation } from "./pages/AcceptInvitation";
import { NotFound } from "./pages/ComingSoon";
import { Folders } from "./pages/admin/Folders";
import { Organizers } from "./pages/admin/Organizers";
import { QuestionTemplates } from "./pages/admin/QuestionTemplates";
import { Groups } from "./pages/setup/Groups";
import { Members } from "./pages/setup/Members";
import { OrgLanding } from "./pages/setup/OrgLanding";
import { SetupHome } from "./pages/setup/SetupHome";
import { Venues } from "./pages/setup/Venues";
import { EventEditor, EventOverview } from "./pages/events/EventEditor";
import { EventMessages, MessageDetailPage } from "./pages/events/EventMessages";
import { EventParticipants } from "./pages/events/EventParticipants";
import { EventList } from "./pages/events/EventList";
import { EventNew } from "./pages/events/EventNew";
import { EventContributions } from "./pages/events/EventContributions";
import { EventProgram } from "./pages/events/EventProgram";
import { EventPages } from "./pages/events/EventPages";
import { EventQuestions } from "./pages/events/EventQuestions";
import { EventQuotas } from "./pages/events/EventQuotas";
import { EventSettings } from "./pages/events/EventSettings";
import { EventTeam } from "./pages/events/EventTeam";
import { ParticipantDetail } from "./pages/events/ParticipantDetail";

const router = createBrowserRouter([
  {
    path: "/",
    element: <App />,
    children: [
      { index: true, element: <Home /> },
      // "login", not "organizer": team members (by invitation) have no creation
      // right but manage their events; the list is simply empty for others.
      { path: "veranstaltungen", element: <RequireRole role="login"><EventList /></RequireRole> },
      { path: "veranstaltungen/neu", element: <RequireRole role="organizer"><EventNew /></RequireRole> },
      {
        path: "veranstaltungen/:id",
        element: <RequireRole role="login"><EventEditor /></RequireRole>,
        children: [
          { index: true, element: <EventOverview /> },
          { path: "teilnehmende", element: <EventParticipants /> },
          { path: "teilnehmende/:rid", element: <ParticipantDetail /> },
          { path: "mitteilungen", element: <EventMessages /> },
          { path: "mitteilungen/:mid", element: <MessageDetailPage /> },
          { path: "kontingente", element: <EventQuotas /> },
          { path: "fragen", element: <EventQuestions /> },
          { path: "seiten", element: <EventPages /> },
          { path: "beitraege", element: <EventContributions /> },
          { path: "programm", element: <EventProgram /> },
          { path: "team", element: <EventTeam /> },
          { path: "einstellungen", element: <EventSettings /> },
          { path: "*", element: <NotFound /> },
        ],
      },
      { path: "einrichtung", element: <RequireRole role="orgMember"><SetupHome /></RequireRole> },
      { path: "einrichtung/:org", element: <RequireRole role="orgMember"><OrgLanding /></RequireRole> },
      { path: "einrichtung/:org/orte", element: <RequireRole role="orgAdmin"><Venues /></RequireRole> },
      { path: "einrichtung/:org/gruppen", element: <RequireRole role="orgAdmin"><Groups /></RequireRole> },
      { path: "einrichtung/:org/mitglieder", element: <RequireRole role="orgMember"><Members /></RequireRole> },
      { path: "einrichtung/:org/admins", element: <Navigate to="../mitglieder" relative="path" replace /> },
      { path: "admin/ordner", element: <RequireRole role="systemAdmin"><Folders /></RequireRole> },
      { path: "admin/veranstalter", element: <RequireRole role="systemAdmin"><Organizers /></RequireRole> },
      { path: "admin/fragenvorlagen", element: <RequireRole role="systemAdmin"><QuestionTemplates /></RequireRole> },
      // Public: the invitation info needs no login; accepting does (that page asks for it).
      { path: "einladung/:token", element: <AcceptInvitation /> },
      { path: "*", element: <NotFound /> },
    ],
  },
]);

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <ThemeProvider>
      <TranslationFormProvider translate={translateContent}>
        <RouterProvider router={router} />
      </TranslationFormProvider>
    </ThemeProvider>
  </React.StrictMode>,
);
