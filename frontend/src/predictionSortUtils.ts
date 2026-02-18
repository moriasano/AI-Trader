/** Helpers for grouping and ordering predictions by sort option. See HANDOFF-CARD-DISPLAY § Sort and filter. */

import type { DisplayRow } from "./types"
import type { SortByOption } from "./PredictionsSortFilter"

const DAYS_LEFT_BUCKETS: { max: number; label: string }[] = [
  { max: 7, label: "0–7 days" },
  { max: 14, label: "8–14 days" },
  { max: 30, label: "15–30 days" },
  { max: Infinity, label: "31+ days" },
]

const HORIZON_ORDER = ["1d", "1w", "2w", "1mo"] as const

/** Confidence buckets high-first (90–100, 80–90, …). */
function getConfidenceBucketLabel(conf: number | null | undefined): string {
  if (conf == null || typeof conf !== "number" || conf < 0) return "—"
  const c = Math.min(100, Math.max(0, conf))
  const low = Math.floor(c / 10) * 10
  const high = low + 10
  if (high > 100) return "90–100%"
  return `${low}–${high}%`
}

function getDaysLeftBucketLabel(days: number | string | undefined): string {
  if (typeof days !== "number" || days < 0) return "—"
  for (const { max, label } of DAYS_LEFT_BUCKETS) {
    if (days <= max) return label
  }
  return "31+ days"
}

/** For sorting/grouping: resolved rows (✓/✗) count as 0 days left so they appear first. */
function getEffectiveDaysRemaining(row: DisplayRow): number {
  const result = (row.Result ?? "").trim()
  if (result === "✓" || result === "✗") return 0
  const d = row["Days remaining"]
  if (typeof d === "number" && d >= 0) return d
  return typeof d === "string" && d !== "—" ? Number(d) || 0 : 0
}

/** Return the group key for a row for the given sort option. */
export function getGroupKey(row: DisplayRow, sortBy: SortByOption): string {
  switch (sortBy) {
    case "ticker":
      return (row.symbol || "").trim().toUpperCase() || "—"
    case "days_left":
      return getDaysLeftBucketLabel(getEffectiveDaysRemaining(row))
    case "timeframe":
      return row.horizon_label || row.horizon || "—"
    case "confidence":
      return getConfidenceBucketLabel(row.updated_confidence)
    default:
      return (row.symbol || "").trim().toUpperCase() || "—"
  }
}

/** Ordered list of group keys for the current rows and sort (for expand-all and section order). */
export function getGroupKeys(rows: DisplayRow[], sortBy: SortByOption): string[] {
  const keys = new Set<string>()
  for (const row of rows) keys.add(getGroupKey(row, sortBy))
  const list = Array.from(keys)
  switch (sortBy) {
    case "ticker":
      return list.sort((a, b) => (a === "—" ? 1 : b === "—" ? -1 : a.localeCompare(b)))
    case "days_left": {
      const order = DAYS_LEFT_BUCKETS.map((b) => b.label)
      order.push("—")
      return list.sort((a, b) => order.indexOf(a) - order.indexOf(b))
    }
    case "timeframe": {
      const labelToHorizon: Record<string, string> = {
        "1 d": "1d",
        "1 wk": "1w",
        "2 wk": "2w",
        "1 mo": "1mo",
        "2 mo": "2mo",
        "3 mo": "3mo", // legacy display only
      }
      return list.sort((a, b) => {
        const ha = labelToHorizon[a] || a
        const hb = labelToHorizon[b] || b
        const ia = HORIZON_ORDER.indexOf(ha as (typeof HORIZON_ORDER)[number])
        const ib = HORIZON_ORDER.indexOf(hb as (typeof HORIZON_ORDER)[number])
        if (ia === -1 && ib === -1) return a.localeCompare(b)
        if (ia === -1) return 1
        if (ib === -1) return -1
        return ia - ib
      })
    }
    case "confidence": {
      const buckets = ["90–100%", "80–90%", "70–80%", "60–70%", "50–60%", "40–50%", "30–40%", "20–30%", "10–20%", "0–10%", "—"]
      return list.sort((a, b) => buckets.indexOf(a) - buckets.indexOf(b))
    }
    default:
      return list.sort((a, b) => a.localeCompare(b))
  }
}

/** Compare two rows for within-group order: days left (asc, resolved=0 first) then confidence (desc). */
export function compareWithinGroup(a: DisplayRow, b: DisplayRow): number {
  const da = getEffectiveDaysRemaining(a)
  const db = getEffectiveDaysRemaining(b)
  if (da !== db) return da - db
  const ca = a.updated_confidence ?? 0
  const cb = b.updated_confidence ?? 0
  return cb - ca
}
