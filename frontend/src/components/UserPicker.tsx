// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)
// Kopiert aus kalkulierBAR (frontend/src/components/UserPicker.tsx), Kandidat für @basicbar/ui.
// ticketBAR: one scope (GET /api/manage/users/, 3+ characters), `UserHit` instead of `PickedUser`,
// errors via `errorText`.

import { useEffect, useId, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { Search, X } from "lucide-react";
import { ApiError } from "../api/client";
import { searchUsers } from "../api/manage";
import type { UserHit } from "../api/types";
import { errorText } from "../lib/errors";

const DEBOUNCE_MS = 300;
/** Same minimum as the backend (`manage/views/users.py`, else 400 `query_too_short`). */
export const MIN_QUERY_LENGTH = 3;

/**
 * Searchable single-person picker (WAI-ARIA combobox) over people who have signed
 * in via the university login. While `value` is set the chosen person is shown as a
 * chip with a clear button; otherwise a search field with a result list. Never
 * renders a full user list. E-mail addresses come masked unless the searcher may
 * see them (system admins, or a query containing "@").
 */
export function UserPicker({
  value,
  onChange,
  label,
  placeholder,
  excludeIds = [],
  disabled,
}: {
  value: UserHit | null;
  onChange: (user: UserHit | null) => void;
  label: string;
  placeholder?: string;
  excludeIds?: number[];
  disabled?: boolean;
}) {
  const { t } = useTranslation();
  const baseId = useId();
  const listId = `${baseId}-list`;
  const optionId = (i: number) => `${baseId}-opt-${i}`;
  const inputRef = useRef<HTMLInputElement>(null);
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [users, setUsers] = useState<UserHit[]>([]);
  const [active, setActive] = useState(-1);
  const [focusInput, setFocusInput] = useState(false);
  useEffect(() => {
    if (focusInput && !value) {
      inputRef.current?.focus();
      setFocusInput(false);
    }
  }, [focusInput, value]);

  const term = query.trim();
  const searchable = term.length >= MIN_QUERY_LENGTH;

  useEffect(() => {
    if (!searchable) {
      setUsers([]);
      setLoading(false);
      setError(null);
      return;
    }
    let cancelled = false;
    setLoading(true);
    const timer = window.setTimeout(() => {
      searchUsers(term)
        .then((found) => {
          if (cancelled) return;
          setUsers(found);
          setError(null);
        })
        .catch((err) => {
          if (cancelled) return;
          setUsers([]);
          setError(err instanceof ApiError ? errorText(err.code, t) : t("Search failed."));
        })
        .finally(() => {
          if (!cancelled) setLoading(false);
        });
    }, DEBOUNCE_MS);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [term, searchable, t]);

  const results = users.filter((u) => !excludeIds.includes(u.id)).slice(0, 20);
  const showPanel = open && searchable;
  const expanded = showPanel && !loading && results.length > 0;

  useEffect(() => {
    setActive((a) => (a >= results.length ? results.length - 1 : a));
  }, [results.length]);

  function pick(user: UserHit) {
    onChange(user);
    setQuery("");
    setUsers([]);
    setActive(-1);
    setOpen(false);
  }

  function onKeyDown(e: React.KeyboardEvent<HTMLInputElement>) {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setOpen(true);
      if (results.length) setActive((a) => (a + 1) % results.length);
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setOpen(true);
      if (results.length) setActive((a) => (a <= 0 ? results.length - 1 : a - 1));
    } else if (e.key === "Enter") {
      e.preventDefault(); // never submit a surrounding form
      if (expanded && active >= 0 && results[active]) pick(results[active]);
    } else if (e.key === "Escape" && open) {
      e.preventDefault();
      e.stopPropagation(); // close the list, not a surrounding dialog
      setOpen(false);
      setActive(-1);
    }
  }

  let status = "";
  if (showPanel) {
    if (loading) status = t("Searching…");
    else if (error) status = error;
    else if (results.length === 0) status = t("No matches. People appear here after their first sign-in.");
    else status = t("Matching people: {{n}}", { n: results.length });
  }

  const labelClass = "mb-1 block text-sm font-medium text-slate-700 dark:text-slate-300";
  if (value) {
    return (
      <div className="w-full sm:max-w-sm">
        <span className={labelClass}>{label}</span>
        <span className="flex items-center justify-between gap-2 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900">
          <span className="min-w-0 truncate">
            {value.name}
            {value.email && <span className="ml-2 text-xs text-slate-500">{value.email}</span>}
          </span>
          {!disabled && (
            <button type="button" aria-label={t("Clear selection")} title={t("Clear selection")}
                    onClick={() => { onChange(null); setFocusInput(true); }}
                    className="rounded-full p-1 text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800">
              <X aria-hidden className="h-4 w-4" />
            </button>
          )}
        </span>
      </div>
    );
  }

  return (
    <div className="relative w-full sm:max-w-sm">
      <label htmlFor={`${baseId}-input`} className={labelClass}>{label}</label>
      <div className="relative">
        <Search aria-hidden className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
        <input
          ref={inputRef}
          id={`${baseId}-input`}
          type="text"
          role="combobox"
          autoComplete="off"
          aria-autocomplete="list"
          aria-expanded={expanded}
          aria-controls={listId}
          aria-activedescendant={expanded && active >= 0 ? optionId(active) : undefined}
          disabled={disabled}
          value={query}
          onChange={(e) => { setQuery(e.target.value); setActive(-1); setOpen(true); }}
          onFocus={() => setOpen(true)}
          onBlur={() => { setOpen(false); setActive(-1); }}
          onKeyDown={onKeyDown}
          placeholder={placeholder ?? t("Search by name or username (at least 3 characters)…")}
          className="w-full rounded-lg border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-brand-600 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
        />
      </div>
      <ul id={listId} role="listbox" aria-label={label} hidden={!expanded}
          className="absolute z-30 mt-1 max-h-72 w-full overflow-auto rounded-xl border border-slate-200 bg-white py-1 shadow-lg dark:border-slate-700 dark:bg-slate-900">
        {results.map((u, i) => (
          <li key={u.id} id={optionId(i)} role="option" aria-selected={i === active}
              onMouseDown={(e) => e.preventDefault()}
              onMouseEnter={() => setActive(i)}
              onClick={() => pick(u)}
              className={`flex cursor-pointer flex-col px-4 py-2 text-left ${i === active ? "bg-slate-100 dark:bg-slate-800" : ""}`}>
            <span className="text-sm font-medium text-slate-900 dark:text-slate-100">{u.name}</span>
            {u.email && <span className="text-xs text-slate-600 dark:text-slate-300">{u.email}</span>}
          </li>
        ))}
      </ul>
      {showPanel && !expanded && (
        <p aria-hidden className="absolute z-30 mt-1 w-full rounded-xl border border-slate-200 bg-white px-4 py-3 text-center text-sm text-slate-600 shadow-lg dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300">
          {status}
        </p>
      )}
      <span className="sr-only" role="status" aria-live="polite">{status}</span>
    </div>
  );
}
