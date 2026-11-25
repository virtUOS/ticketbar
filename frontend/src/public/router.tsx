// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { Outlet, createBrowserRouter } from "react-router-dom";
import { EmbedLayout, LangProvider, PageLayout, useT } from "./layout";
import { EventRoute } from "./pages/EventPage";
import { MyRegistrationRoute } from "./pages/MyRegistration";
import { LegalPage } from "./pages/LegalPage";

function Root() {
  return (
    <LangProvider>
      <Outlet />
    </LangProvider>
  );
}

/** Placeholder until the real pages arrive (event page, "My registration", embed). */
function Placeholder({ title, embed = false }: { title: string; embed?: boolean }) {
  const t = useT();
  const body = (
    <>
      <h1 className="text-2xl font-semibold">{t(title)}</h1>
      <p className="mt-2 text-slate-600 dark:text-slate-300">
        {t("This page is being built and will be available soon.")}
      </p>
    </>
  );
  return embed ? <EmbedLayout>{body}</EmbedLayout> : <PageLayout>{body}</PageLayout>;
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
      { path: "/r/:token", element: <MyRegistrationRoute /> },
      { path: "/embed", element: <Placeholder title="Events by this organizer" embed /> },
      { path: "/datenschutz", element: <LegalPage doc="datenschutz" /> },
      { path: "/barrierefreiheit", element: <LegalPage doc="barrierefreiheit" /> },
      { path: "*", element: <NotFound /> },
    ],
  },
]);
