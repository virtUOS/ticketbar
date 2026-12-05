// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import type { Plan, PlanItem, Suggestion } from "../api/types";

/** The suggested items as they would be placed: copies with `date`, `start_time` and `room`
 *  from the suggestion and `plenary` off. Items not in the suggestion and unknown ids are left out;
 *  the plan itself stays unchanged. */
export function previewItems(plan: Plan, s: Suggestion): PlanItem[] {
  const byId = new Map(plan.items.map((i) => [i.id, i]));
  return s.placements.flatMap((p) => {
    const item = byId.get(p.id);
    return item ? [{ ...item, date: p.date, start_time: p.start_time, room: p.room, plenary: false }] : [];
  });
}
