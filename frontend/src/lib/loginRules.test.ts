// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import de from "../locales/de/translation.json";
import type { LoginRule } from "../api/types";
import { parseValues, quotaRuleLabel, ruleLabel } from "./loginRules";

type Opts = Record<string, unknown> | undefined;
const interpolate = (text: string, opts?: Opts) =>
  text.replace(/\{\{(\w+)\}\}/g, (_, k: string) => String(opts?.[k] ?? ""));
const tEn = (key: string, opts?: Opts) => interpolate(key, opts);
const tDe = (key: string, opts?: Opts) => interpolate((de as Record<string, string>)[key] ?? key, opts);

const rule = (over: Partial<LoginRule>): LoginRule =>
  ({ id: 1, all_accounts: false, claim_key: "", claim_values: [], ...over });

describe("ruleLabel", () => {
  it("names the rule for all accounts", () => {
    expect(ruleLabel(rule({ all_accounts: true }), "groups", tEn)).toBe("All university accounts");
  });
  it("calls the groups attribute Groups", () => {
    expect(ruleLabel(rule({ claim_key: "groups", claim_values: ["virtUOS"] }), "groups", tEn))
      .toBe("Groups is virtUOS");
  });
  it("joins several values with or", () => {
    const r = rule({ claim_key: "eduPersonAffiliation", claim_values: ["employee", "faculty"] });
    expect(ruleLabel(r, "groups", tEn)).toBe("eduPersonAffiliation is employee or faculty");
    expect(ruleLabel(r, "groups", tDe)).toBe("eduPersonAffiliation: employee oder faculty");
  });
});

describe("parseValues", () => {
  it("splits at commas and line breaks, trims, drops empty and duplicates", () => {
    expect(parseValues(" a, b\nb ,, c ")).toEqual(["a", "b", "c"]);
  });
  it("is empty for blank text", () => {
    expect(parseValues(" \n, ")).toEqual([]);
  });
});

describe("quotaRuleLabel", () => {
  const q = (over: object) =>
    ({ uni_only: true, uni_all_accounts: true, uni_claim_key: "", uni_claim_values: [] as string[], ...over });
  it("is null without university login", () => {
    expect(quotaRuleLabel(q({ uni_only: false }), "groups", tEn)).toBeNull();
  });
  it("names all accounts", () => {
    expect(quotaRuleLabel(q({}), "groups", tEn)).toBe("All university accounts");
  });
  it("names the attribute rule like a login rule", () => {
    const over = { uni_all_accounts: false, uni_claim_key: "eduPersonAffiliation", uni_claim_values: ["employee"] };
    expect(quotaRuleLabel(q(over), "groups", tEn))
      .toBe(ruleLabel(rule({ claim_key: "eduPersonAffiliation", claim_values: ["employee"] }), "groups", tEn));
  });
});
