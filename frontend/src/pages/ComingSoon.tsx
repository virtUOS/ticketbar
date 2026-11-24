// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Placeholder for pages that later tasks build. */
import { useTranslation } from "react-i18next";
import { EmptyState, PageHeader } from "../components/ui";

export function ComingSoon({ title }: { title: string }) {
  const { t } = useTranslation();
  return (
    <>
      <PageHeader title={t(title)} intro={t("This page is being built and will be available soon.")} />
      <EmptyState>{t("Coming soon")}</EmptyState>
    </>
  );
}

export function NotFound() {
  const { t } = useTranslation();
  return <PageHeader title={t("Page not found")} intro={t("Please check the address or use the navigation.")} />;
}
