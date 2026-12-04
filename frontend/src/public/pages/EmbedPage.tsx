// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { Link, useSearchParams } from "react-router-dom";
import { EmbedLayout, useLang, useT } from "../layout";
import { InfoPage } from "./InfoPage";
import { EventPage } from "./EventPage";
import { OrganizerList } from "./OrganizerList";

/** `/embed`: `?event=<slug>` shows the event with its form, `?organizer=<slug>`
 *  the list of upcoming events; without either, a hint for editors. */
export function EmbedPage() {
  const t = useT();
  const lang = useLang();
  const [params] = useSearchParams();
  const event = (params.get("event") ?? "").trim();
  const page = (params.get("page") ?? "").trim();
  const organizer = (params.get("organizer") ?? "").trim();

  if (event) {
    // Came from the organizer's list: offer the way back (within the frame).
    const back = organizer ? (
      <p className="mb-3">
        <Link
          to={`/embed?${new URLSearchParams({ organizer, lang })}`}
          className="text-brand-700 underline underline-offset-2"
        >
          {t("Back to all events")}
        </Link>
      </p>
    ) : undefined;
    if (page) return <InfoPage source={{ kind: "event", slug: event }} page={page} variant="embed" />;
    return <EventPage key={event} slug={event} variant="embed" back={back} />;
  }
  if (organizer) return <OrganizerList slug={organizer} />;
  return (
    <EmbedLayout>
      <h1 className="text-2xl font-semibold">{t("Embedding ticketBAR")}</h1>
      <p className="mt-2">
        {t("This page needs a parameter. You will find the finished embed code in the event editor, on the Overview tab, in the Embed card.")}
      </p>
    </EmbedLayout>
  );
}
