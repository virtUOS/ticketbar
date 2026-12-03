// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)
import { createPreset } from "@basicbar/ui/tailwind-preset";

/**
 * ticketBAR design tokens.
 *
 * Structure and conventions (shade semantics, dark mode, font, motion) come
 * from the shared @basicbar/ui preset; the OKLCH color ramps below are this
 * tool's identity and stay here. The generated ramps start from the Copier
 * answers (neutral hue 220). Brand = Rot der Universität Osnabrück:
 * brand-600 ist exakt #AD1034 (oklch 0.48 0.184 17.7, `--bs-primary` der
 * Uni-Website). WCAG-AA: CTAs brand-600 mit weißer Schrift (≈ 7:1),
 * Hover brand-700, brand-600 ist auch die Fokusfarbe, brand-700 Akzenttext
 * auf Weiß, slate-400 auf Weiß ≥ 4.5:1.
 */

/** @type {import('tailwindcss').Config} */
export default {
  presets: [
    createPreset({
      colors: {
        // Keep the `/ <alpha-value>` placeholder on every token — without it
        // Tailwind's opacity modifier (e.g. `bg-slate-900/90`) renders
        // transparent.
        slate: {
          50: "oklch(0.985 0.002 220 / <alpha-value>)",
          100: "oklch(0.962 0.003 220 / <alpha-value>)",
          200: "oklch(0.922 0.005 220 / <alpha-value>)",
          300: "oklch(0.868 0.007 220 / <alpha-value>)",
          400: "oklch(0.577 0.011 220 / <alpha-value>)",
          500: "oklch(0.498 0.013 220 / <alpha-value>)",
          600: "oklch(0.43 0.014 220 / <alpha-value>)",
          700: "oklch(0.36 0.013 220 / <alpha-value>)",
          800: "oklch(0.28 0.011 220 / <alpha-value>)",
          900: "oklch(0.215 0.011 220 / <alpha-value>)",
          950: "oklch(0.16 0.009 220 / <alpha-value>)",
        },
        brand: {
          50: "oklch(0.975 0.012 17.7 / <alpha-value>)",
          100: "oklch(0.945 0.03 17.7 / <alpha-value>)",
          200: "oklch(0.89 0.06 17.7 / <alpha-value>)",
          300: "oklch(0.81 0.1 17.7 / <alpha-value>)",
          400: "oklch(0.7 0.15 17.7 / <alpha-value>)",
          500: "oklch(0.58 0.18 17.7 / <alpha-value>)",
          600: "oklch(0.48 0.184 17.7 / <alpha-value>)",
          700: "oklch(0.42 0.16 17.7 / <alpha-value>)",
          800: "oklch(0.36 0.13 17.7 / <alpha-value>)",
          900: "oklch(0.3 0.1 17.7 / <alpha-value>)",
          950: "oklch(0.22 0.07 17.7 / <alpha-value>)",
        },
      },
    }),
  ],
  // The @basicbar/ui components carry Tailwind classes of their own — scan
  // the package dist so those classes reach the generated CSS.
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
    "./node_modules/@basicbar/ui/dist/**/*.js",
  ],
  plugins: [],
};
