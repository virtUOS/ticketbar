// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { Outlet, type RouteObject } from "react-router-dom";
import { LangProvider, PageLayout, useT } from "./layout";
import { EventRoute, PreviewRoute } from "./pages/EventPage";
import { MyRegistrationRoute } from "./pages/MyRegistration";
import { InfoRoute, ParticipantInfoRoute } from "./pages/InfoPage";
import { LegalPage } from "./pages/LegalPage";
import { EmbedPage } from "./pages/EmbedPage";
import { ProgramRoute } from "./pages/ProgramPage";
import { FolderRoute } from "./pages/FolderPage";
import { OrganizerRoute } from "./pages/OrganizerList";

function Root() {
  return (
    <LangProvider>
      <Outlet />
    </LangProvider>
  );
}

function NotFound() {
  const t = useT();
  return (
    <PageLayout>
      <h1 className="text-2xl font-semibold">{t("Page not found")}</h1>
      <p className="mt-2 text-slate-600 dark:text-slate-300">{t("The page you are looking for does not exist.")}</p>
    </PageLayout>
  );
}

/** Route list; `main.tsx` builds the browser router from it (tests match against it). */
export const routes: RouteObject[] = [
  {
    element: <Root />,
    children: [
      { path: "/vorschau/:token", element: <PreviewRoute /> },
      { path: "/e/:slug", element: <EventRoute /> },
      { path: "/e/:slug/program", element: <ProgramRoute /> },
      { path: "/e/:slug/:page", element: <InfoRoute /> },
      { path: "/r/:token", element: <MyRegistrationRoute /> },
      { path: "/r/:token/:page", element: <ParticipantInfoRoute /> },
      { path: "/f/:slug", element: <FolderRoute /> },
      { path: "/o/:slug", element: <OrganizerRoute /> },
      { path: "/embed", element: <EmbedPage /> },
      { path: "/datenschutz", element: <LegalPage doc="datenschutz" /> },
      { path: "/barrierefreiheit", element: <LegalPage doc="barrierefreiheit" /> },
      { path: "*", element: <NotFound /> },
    ],
  },
];
