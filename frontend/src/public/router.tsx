// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { Outlet, createBrowserRouter } from "react-router-dom";
import { LangProvider, PageLayout, useT } from "./layout";
import { EventRoute } from "./pages/EventPage";
import { MyRegistrationRoute } from "./pages/MyRegistration";
import { InfoRoute, ParticipantInfoRoute } from "./pages/InfoPage";
import { LegalPage } from "./pages/LegalPage";
import { EmbedPage } from "./pages/EmbedPage";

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

export const router = createBrowserRouter([
  {
    element: <Root />,
    children: [
      { path: "/e/:slug", element: <EventRoute /> },
      { path: "/e/:slug/:page", element: <InfoRoute /> },
      { path: "/r/:token", element: <MyRegistrationRoute /> },
      { path: "/r/:token/:page", element: <ParticipantInfoRoute /> },
      { path: "/embed", element: <EmbedPage /> },
      { path: "/datenschutz", element: <LegalPage doc="datenschutz" /> },
      { path: "/barrierefreiheit", element: <LegalPage doc="barrierefreiheit" /> },
      { path: "*", element: <NotFound /> },
    ],
  },
]);
