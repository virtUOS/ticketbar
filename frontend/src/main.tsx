// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import React from "react";
import ReactDOM from "react-dom/client";
import { Navigate, RouterProvider, createBrowserRouter } from "react-router-dom";
import "@fontsource-variable/plus-jakarta-sans";
import "./index.css";
import "./i18n";
import { ThemeProvider } from "@basicbar/ui";
import App, { Home } from "./App";
import { RequireRole } from "./components/RequireRole";
import { ComingSoon, NotFound } from "./pages/ComingSoon";

// Placeholders (ComingSoon) are replaced by the event, setup and admin pages.
// t("Events") t("New event") t("Event") t("Venues") t("Groups") t("Organizer admins")
// t("Organizers") t("Invitation")
const router = createBrowserRouter([
  {
    path: "/",
    element: <App />,
    children: [
      { index: true, element: <Home /> },
      // "login", not "organizer": team members (by invitation) have no creation
      // right but manage their events; the list is simply empty for others.
      { path: "veranstaltungen", element: <RequireRole role="login"><ComingSoon title="Events" /></RequireRole> },
      { path: "veranstaltungen/neu", element: <RequireRole role="organizer"><ComingSoon title="New event" /></RequireRole> },
      { path: "veranstaltungen/:id/*", element: <RequireRole role="login"><ComingSoon title="Event" /></RequireRole> },
      { path: "einrichtung/:org", element: <Navigate to="orte" replace /> },
      { path: "einrichtung/:org/orte", element: <RequireRole role="orgAdmin"><ComingSoon title="Venues" /></RequireRole> },
      { path: "einrichtung/:org/gruppen", element: <RequireRole role="orgAdmin"><ComingSoon title="Groups" /></RequireRole> },
      { path: "einrichtung/:org/admins", element: <RequireRole role="orgAdmin"><ComingSoon title="Organizer admins" /></RequireRole> },
      { path: "admin/veranstalter", element: <RequireRole role="systemAdmin"><ComingSoon title="Organizers" /></RequireRole> },
      // Public: the invitation info needs no login; accepting does (that page asks for it).
      { path: "einladung/:token", element: <ComingSoon title="Invitation" /> },
      { path: "*", element: <NotFound /> },
    ],
  },
]);

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <ThemeProvider>
      <RouterProvider router={router} />
    </ThemeProvider>
  </React.StrictMode>,
);
