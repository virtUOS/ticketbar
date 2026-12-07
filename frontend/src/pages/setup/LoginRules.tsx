// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Members page → "Per login rule": rules of the university login that let everyone
 *  they match create events for this organizer (without making them members). */
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { createLoginRule, deleteLoginRule, listLoginRules } from "../../api/manage";
import type { LoginRule } from "../../api/types";
import { useConfirm } from "../../components/ConfirmProvider";
import { Dialog } from "../../components/Dialog";
import { RowActions } from "../../components/RowActions";
import {
  AddLabel, Badge, Button, Card, EmptyState, ErrorNote, Field, Table, TextArea, TextInput,
} from "../../components/ui";
import { errorFields, fieldError } from "../../lib/errors";
import { parseValues, ruleLabel } from "../../lib/loginRules";
import { useApi } from "../../lib/useApi";

export function LoginRules({ org, isAdmin }: { org: string; isAdmin: boolean }) {
  const { t } = useTranslation();
  const confirm = useConfirm();
  const { data, error, loading, reload } = useApi(() => listLoginRules(org), [org]);
  const [adding, setAdding] = useState(false);
  const [actionError, setActionError] = useState<unknown>(null);

  async function remove(rule: LoginRule) {
    const ok = await confirm({
      title: t("Remove this rule?"),
      body: t("People who match only this rule can no longer create new events for this organizer. Existing events and teams stay unchanged."),
      confirmLabel: t("Remove"),
      destructive: true,
    });
    if (!ok) return;
    try {
      await deleteLoginRule(org, rule.id);
      setActionError(null);
      reload();
    } catch (err) {
      setActionError(err);
    }
  }

  return (
    <section className="space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-base font-semibold">{t("Per login rule")}</h2>
        {isAdmin && (
          <Button variant="primary" onClick={() => { setActionError(null); setAdding(true); }}>
            <AddLabel>{t("Add rule")}</AddLabel>
          </Button>
        )}
      </div>
      <p className="text-sm text-slate-600 dark:text-slate-300">
        {t("Everyone whose university login matches one of these rules may create events for this organizer. A rule does not make anyone a member.")}
      </p>
      <ErrorNote error={error ?? actionError} />
      {data && data.rules.length === 0 && (
        <EmptyState>{t("No rule yet. Only the people listed above may create events.")}</EmptyState>
      )}
      {data && data.rules.length > 0 && (
        <Card>
          <Table head={[t("Rule"), <span key="a" className="sr-only">{t("Actions")}</span>]}>
            {data.rules.map((r) => (
              <tr key={r.id}>
                <td className="px-3 py-2">
                  {r.all_accounts ? (
                    <Badge tone="warn">{ruleLabel(r, data.groups_claim, t)}</Badge>
                  ) : ruleLabel(r, data.groups_claim, t)}
                </td>
                <td className="px-3 py-2">
                  {isAdmin && <RowActions onDelete={() => void remove(r)} deleteLabel={t("Remove")} />}
                </td>
              </tr>
            ))}
          </Table>
        </Card>
      )}
      {loading && !data && <p className="text-sm text-slate-500">{t("Loading…")}</p>}
      {adding && data && (
        <RuleDialog org={org} groupsClaim={data.groups_claim} onClose={() => setAdding(false)}
                    onSaved={() => { setAdding(false); reload(); }} />
      )}
    </section>
  );
}

function RuleDialog({ org, groupsClaim, onClose, onSaved }: {
  org: string; groupsClaim: string; onClose: () => void; onSaved: () => void;
}) {
  const { t } = useTranslation();
  const confirm = useConfirm();
  const [all, setAll] = useState(false);
  const [claimKey, setClaimKey] = useState(groupsClaim);
  const [values, setValues] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [saving, setSaving] = useState(false);
  const fields = errorFields(error);

  async function save(e: React.FormEvent) {
    e.preventDefault();
    if (all) {
      const ok = await confirm({
        title: t("Allow all university accounts?"),
        body: t("Every account of the university login may then create events for this organizer."),
        confirmLabel: t("Allow all accounts"),
      });
      if (!ok) return;
    }
    setSaving(true);
    try {
      await createLoginRule(org, all
        ? { all_accounts: true }
        : { claim_key: claimKey.trim(), claim_values: parseValues(values) });
      onSaved();
    } catch (err) {
      setError(err);
    } finally {
      setSaving(false);
    }
  }

  return (
    <Dialog title={t("Add rule")} onClose={onClose}>
      <form className="space-y-4" onSubmit={save} noValidate>
        <ErrorNote error={error} shownFields={["claim_key", "claim_values", "all_accounts"]} />
        <fieldset className="space-y-1">
          <legend className="sr-only">{t("Kind of rule")}</legend>
          <label className="flex items-center gap-2 text-sm">
            <input type="radio" name="rule-kind" checked={!all} onChange={() => { setAll(false); setError(null); }} />
            {t("Login attribute")}
          </label>
          <label className="flex items-center gap-2 text-sm">
            <input type="radio" name="rule-kind" checked={all} onChange={() => { setAll(true); setError(null); }} />
            {t("All university accounts")}
          </label>
        </fieldset>
        {all ? (
          fieldError(fields, "all_accounts", t) && (
            <p role="alert" className="text-xs text-red-700 dark:text-red-400">
              {fieldError(fields, "all_accounts", t)}
            </p>
          )
        ) : (
          <>
            <Field label={t("Attribute")} error={fieldError(fields, "claim_key", t)}
                   hint={t("Name of the attribute as the university login sends it, e.g. “eduPersonAffiliation”. Preset: the groups.")}>
              <TextInput required maxLength={255} value={claimKey} className="font-mono" autoFocus
                         onChange={(e) => setClaimKey(e.target.value)} />
            </Field>
            <Field label={t("Values")} error={fieldError(fields, "claim_values", t)}
                   hint={t("One or more values, separated by commas or line breaks. The rule applies if the attribute contains one of them.")}>
              <TextArea rows={3} value={values} className="font-mono"
                        onChange={(e) => setValues(e.target.value)} />
            </Field>
          </>
        )}
        <div className="flex justify-end gap-2">
          <Button onClick={onClose}>{t("Cancel")}</Button>
          <Button type="submit" variant="primary" disabled={saving}>{t("Add")}</Button>
        </div>
      </form>
    </Dialog>
  );
}
