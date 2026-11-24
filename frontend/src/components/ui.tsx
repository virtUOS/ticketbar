// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)
// Kopiert aus kalkulierBAR (frontend/src/components/ui.tsx), Kandidat für @basicbar/ui.

/** Small UI primitives in the calm-surface idiom of the -bar tools. */
import { forwardRef } from "react";
import type {
  ButtonHTMLAttributes, InputHTMLAttributes, ReactNode, SelectHTMLAttributes,
  TextareaHTMLAttributes,
} from "react";
import { Plus } from "lucide-react";
import { useTranslation } from "react-i18next";
import { errorMessage } from "../lib/errors";

const focus =
  "focus:outline-none focus:ring-2 focus:ring-brand-600 focus:ring-offset-2 focus:ring-offset-white dark:focus:ring-offset-slate-950";
const control =
  "w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100 " +
  focus;

export const Button = forwardRef<HTMLButtonElement, ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "danger" | "destructive" | "ghost";
}>(function Button({ variant = "secondary", className = "", ...props }, ref) {
  const styles = {
    primary: "bg-brand-400 text-slate-900 hover:bg-brand-500 font-semibold",
    secondary:
      "border border-slate-300 dark:border-slate-700 text-slate-700 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-slate-900/60 font-medium",
    danger: "text-red-700 hover:bg-red-50 dark:text-red-400 dark:hover:bg-red-950/40 font-medium",
    destructive: "bg-red-700 text-white hover:bg-red-800 font-semibold dark:bg-red-600 dark:hover:bg-red-500",
    ghost: "text-slate-500 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800",
  }[variant];
  return (
    <button
      ref={ref}
      type="button"
      className={`rounded-lg px-3 py-1.5 text-sm transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-brand-600 disabled:opacity-50 ${styles} ${className}`}
      {...props}
    />
  );
});

export const TextInput = (props: InputHTMLAttributes<HTMLInputElement>) => (
  <input {...props} className={`${control} ${props.className ?? ""}`} />
);

export const TextArea = forwardRef<HTMLTextAreaElement, TextareaHTMLAttributes<HTMLTextAreaElement>>(function TextArea(props, ref) {
  return <textarea ref={ref} rows={3} {...props} className={`${control} ${props.className ?? ""}`} />;
});

export const Select = ({ className = "", ...props }: SelectHTMLAttributes<HTMLSelectElement>) => (
  <select {...props} className={`${control} ${className}`} />
);

export function Field({
  label,
  error,
  hint,
  singleLine = false,
  action,
  children,
}: {
  label: string;
  error?: string;
  hint?: string;
  /** Keep the label on one line (cut off with "…", full text as tooltip), e.g. in filter rows. */
  singleLine?: boolean;
  /** Small controls at the end of the label line (e.g. a change marker and a comment button), outside the
   *  label element so they neither join the input's name nor activate the input; floated, so a long
   *  label wraps around them. */
  action?: ReactNode;
  children: ReactNode;
}) {
  const field = (
    <label className="block">
      <span className={`mb-1 block text-sm font-medium text-slate-700 dark:text-slate-300 ${singleLine ? "truncate" : ""}`}
            title={singleLine ? label : undefined}>
        {label}
      </span>
      {children}
      {hint && !error && <span className="mt-1 block text-xs text-slate-500">{hint}</span>}
      {error && (
        <span role="alert" className="mt-1 block text-xs text-red-700 dark:text-red-400">
          {error}
        </span>
      )}
    </label>
  );
  if (!action) return field;
  return (
    <div>
      <div className="float-right ml-2 flex items-center gap-1">{action}</div>
      {field}
    </div>
  );
}

export const Card = ({ children, className = "" }: { children: ReactNode; className?: string }) => (
  <section
    className={`rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-950 ${className}`}
  >
    {children}
  </section>
);

/** Label with a leading "+" icon for create buttons. */
export const AddLabel = ({ children }: { children: ReactNode }) => (
  <span className="inline-flex items-center gap-1">
    <Plus aria-hidden className="h-4 w-4" />
    {children}
  </span>
);

const introClass = "max-w-3xl text-sm text-slate-600 dark:text-slate-300";

/** Short explanation of what a page or tab is for; same style under the title and under the proposal tabs. */
export function PageIntro({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <p className={`${introClass} ${className}`.trim()}>{children}</p>;
}

/**
 * Reading width for text and form pages. The page frame is full width so that
 * tables and grids can use the whole screen; prose and forms stay in a
 * comfortable line length through this wrapper (header and body together).
 */
export function Narrow({ children, className = "max-w-4xl" }: { children: ReactNode; className?: string }) {
  return <div className={className}>{children}</div>;
}

export function PageHeader({ title, actions, intro }: { title: string; actions?: ReactNode; intro?: ReactNode }) {
  return (
    <div className="mb-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-bold">{title}</h1>
        {actions && <div className="flex flex-wrap items-center justify-end gap-2">{actions}</div>}
      </div>
      {intro && <PageIntro className="mt-2">{intro}</PageIntro>}
    </div>
  );
}

export function Badge({
  tone = "neutral",
  children,
}: {
  // ticketBAR: + "ok" and "muted" (participant status badges).
  tone?: "neutral" | "brand" | "ok" | "warn" | "danger" | "muted";
  children: ReactNode;
}) {
  const styles = {
    neutral: "bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300",
    ok: "bg-emerald-100 text-emerald-900 dark:bg-emerald-900/40 dark:text-emerald-200",
    muted: "bg-slate-50 text-slate-500 ring-1 ring-inset ring-slate-200 dark:bg-slate-900 dark:text-slate-400 dark:ring-slate-700",
    brand: "bg-brand-100 text-brand-800 dark:bg-brand-900 dark:text-brand-100",
    warn: "bg-amber-100 text-amber-900 dark:bg-amber-900/40 dark:text-amber-200",
    danger: "bg-red-100 text-red-800 dark:bg-red-900/40 dark:text-red-200",
  }[tone];
  return (
    <span className={`inline-block rounded-full px-2 py-0.5 text-xs font-medium ${styles}`}>
      {children}
    </span>
  );
}

/** ticketBAR: error box. API errors appear by their code's text (`lib/errors`); errors of fields that the
 *  form shows next to its inputs (`shownFields`, via `fieldError`) are left out here. */
export function ErrorNote({ error, shownFields }: { error: unknown; shownFields?: readonly string[] }) {
  const { t } = useTranslation();
  if (!error) return null;
  const message = errorMessage(error, t, shownFields);
  return (
    <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-800 dark:bg-red-950/40 dark:text-red-200">
      {message}
    </p>
  );
}

export const EmptyState = ({ children }: { children: ReactNode }) => (
  <p className="rounded-xl border border-dashed border-slate-300 p-6 text-center text-sm text-slate-500 dark:border-slate-700">
    {children}
  </p>
);

export function Table({ head, children }: { head: ReactNode[]; children: ReactNode }) {
  return (
    <div className="relative overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead className="border-b border-slate-200 text-xs uppercase tracking-wide text-slate-500 dark:border-slate-800">
          <tr>
            {head.map((h, i) => (
              <th key={i} className="px-3 py-2 font-medium">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100 dark:divide-slate-900">{children}</tbody>
      </table>
    </div>
  );
}

/** Two or more mutually exclusive buttons (pressed = chosen). */
export function Segmented<T extends string>({ label, value, options, onChange }: {
  label: string; value: T; options: { value: T; label: string }[]; onChange: (value: T) => void;
}) {
  return (
    <div role="group" aria-label={label} className="inline-flex rounded-lg border border-slate-300 p-0.5 dark:border-slate-700">
      {options.map((o) => (
        <button key={o.value} type="button" aria-pressed={value === o.value} onClick={() => onChange(o.value)}
                className={`rounded-md px-3 py-1 text-sm focus-visible:outline focus-visible:outline-2 focus-visible:outline-brand-600 ${value === o.value
                  ? "bg-brand-100 font-semibold text-brand-900 dark:bg-brand-900 dark:text-brand-100"
                  : "text-slate-600 hover:bg-slate-50 dark:text-slate-300 dark:hover:bg-slate-900/60"}`}>
          {o.label}
        </button>
      ))}
    </div>
  );
}
