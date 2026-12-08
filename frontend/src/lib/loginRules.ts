// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Pure helpers of the login rules of an organizer (the backend validates again). */
import type { LoginRule, Quota } from "../api/types";
import type { Translate } from "./errors";

/** One-line description of a rule, e.g. "Groups is virtUOS". */
export function ruleLabel(rule: LoginRule, groupsClaim: string, t: Translate): string {
  if (rule.all_accounts) return t("All university accounts");
  const claim = rule.claim_key === groupsClaim ? t("Groups") : rule.claim_key;
  return t("{{claim}} is {{values}}", { claim, values: rule.claim_values.join(t(" or ")) });
}

/** Rule of a university-login quota as one line; null if the quota does not need the login. */
export function quotaRuleLabel(
  q: Pick<Quota, "uni_only" | "uni_all_accounts" | "uni_claim_key" | "uni_claim_values">,
  groupsClaim: string,
  t: Translate,
): string | null {
  if (!q.uni_only) return null;
  return ruleLabel(
    { id: 0, all_accounts: q.uni_all_accounts, claim_key: q.uni_claim_key, claim_values: q.uni_claim_values },
    groupsClaim, t,
  );
}

/** Values from free text: split at commas and line breaks, trimmed, without empty
 *  entries and duplicates, in the order of first mention. */
export function parseValues(text: string): string[] {
  const seen = new Set<string>();
  for (const part of text.split(/[,\n]/)) {
    const value = part.trim();
    if (value) seen.add(value);
  }
  return [...seen];
}
