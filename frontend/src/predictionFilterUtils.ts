/** Filter state and apply logic for Predictions. See HANDOFF-CARD-DISPLAY § Sort and filter. */

import type { DisplayRow } from "./types"

export type ResultFilter = "all" | "pending" | "resolved" | "correct" | "wrong"
export type SourceFilter = "all" | "manual" | "best_trade"
export type DirectionFilter = "all" | "call" | "put"

export interface PredictionsFilters {
  result: ResultFilter
  source: SourceFilter
  direction: DirectionFilter
}

export const DEFAULT_PREDICTIONS_FILTERS: PredictionsFilters = {
  result: "all",
  source: "all",
  direction: "all",
}

export function applyPredictionsFilters(
  rows: DisplayRow[],
  filters: PredictionsFilters
): DisplayRow[] {
  return rows.filter((row) => {
    const r = row.Result ?? ""
    if (filters.result === "pending" && r !== "" && r !== "—") return false
    if (filters.result === "resolved" && r !== "✓" && r !== "✗") return false
    if (filters.result === "correct" && r !== "✓") return false
    if (filters.result === "wrong" && r !== "✗") return false

    const s = (row.source ?? "manual").toLowerCase()
    if (filters.source === "manual" && s !== "manual") return false
    if (filters.source === "best_trade" && s !== "best_trade") return false

    const rec = (row.recommendation ?? "").toLowerCase()
    if (filters.direction === "call" && rec !== "call") return false
    if (filters.direction === "put" && rec !== "put") return false

    return true
  })
}
