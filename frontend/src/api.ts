/**
 * CENTRAL: All API calls go through apiJson(); add new endpoints here.
 * See docs/CODEBASE-MAINTENANCE.md.
 */
const API = "/api"

/** CENTRAL: Single source for horizon options. Prefer getHorizons() from API; use this when API is unavailable. See docs/CODEBASE-MAINTENANCE.md. 2mo/3mo removed for now. */
export const DEFAULT_HORIZONS: { label: string; value: string }[] = [
  { label: "1 day", value: "1d" },
  { label: "1 week", value: "1w" },
  { label: "2 weeks", value: "2w" },
  { label: "1 month", value: "1mo" },
]

function formatErrorDetail(detail: unknown): string {
  if (typeof detail === "string") return detail
  if (Array.isArray(detail) && detail.length > 0) {
    const parts = (detail as { loc?: unknown[]; msg?: string }[]).map((e) => e.msg ?? JSON.stringify(e))
    return parts.join(". ")
  }
  return typeof detail === "object" && detail !== null ? JSON.stringify(detail) : "Request failed"
}

async function checkOk(res: Response) {
  if (!res.ok) {
    const text = await res.text()
    let message = text
    try {
      const j = JSON.parse(text)
      const detail = j.detail ?? j.message ?? text
      message = formatErrorDetail(detail)
    } catch {
      // use text as-is
    }
    throw new Error(message)
  }
  return res
}

/** Fetch API path, throw on !ok, return parsed JSON. */
async function apiJson<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API}${path}`, options)
  await checkOk(res)
  return res.json()
}

export async function getHorizons(): Promise<{ label: string; value: string }[]> {
  return apiJson("/horizons")
}

export async function searchSymbols(query: string, limit = 15): Promise<{ symbols: string[] }> {
  const params = new URLSearchParams()
  if (query) params.set("q", query)
  params.set("limit", String(limit))
  return apiJson(`/symbols/search?${params}`)
}

export async function getStartupStatus(): Promise<{ db_path: string; resolved?: number; unresolvable?: number; message?: string }> {
  return apiJson("/startup-status")
}

export async function getPredictions(): Promise<import("./types").PredictionsResponse> {
  return apiJson("/predictions")
}

export async function createPrediction(symbol: string, horizon: string): Promise<{ success: boolean; message: string }> {
  return apiJson("/predictions", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ symbol: symbol.trim().toUpperCase(), horizon }),
  })
}

export async function getPrediction(id: number): Promise<import("./types").Prediction> {
  return apiJson(`/predictions/${id}`)
}

export async function getPredictionSnapshots(id: number): Promise<import("./types").SnapshotDay[]> {
  return apiJson(`/predictions/${id}/snapshots`)
}

export async function getPrices(symbol: string): Promise<import("./types").PriceRow[]> {
  return apiJson(`/prices/${encodeURIComponent(symbol)}`)
}

export async function archivePrediction(id: number): Promise<void> {
  await apiJson<{ ok?: boolean }>(`/predictions/${id}/archive`, { method: "POST" })
}

export async function deletePrediction(id: number): Promise<void> {
  await apiJson<{ ok?: boolean }>(`/predictions/${id}`, { method: "DELETE" })
}

export type ArchivedSortBy = "ticker" | "days_left" | "timeframe" | "confidence" | "date"

export interface ArchivedParams {
  ticker?: string
  direction?: string
  sortBy?: ArchivedSortBy
  sortDir?: "asc" | "desc"
}

export async function getArchived(
  page = 0,
  pageSize = 20,
  opts?: ArchivedParams
): Promise<import("./types").ArchivedPage> {
  const params = new URLSearchParams({ page: String(page), page_size: String(pageSize) })
  if (opts?.ticker?.trim()) params.set("ticker", opts.ticker.trim())
  if (opts?.direction?.trim()) params.set("direction", opts.direction.trim())
  if (opts?.sortBy) params.set("sort_by", opts.sortBy)
  if (opts?.sortDir) params.set("sort_dir", opts.sortDir)
  return apiJson(`/archived?${params}`)
}

export async function restoreArchived(id: number): Promise<void> {
  await apiJson<{ ok?: boolean }>(`/archived/${id}/restore`, { method: "POST" })
}

export async function getAnalytics(): Promise<import("./types").Analytics> {
  return apiJson("/analytics")
}

export async function getAccuracyOverTime(params?: {
  days?: number
  source?: "all" | "best_trade" | "best_trade_log"
}): Promise<import("./types").AccuracyOverTimeResponse> {
  const search = new URLSearchParams()
  if (params?.days != null) search.set("days", String(params.days))
  if (params?.source != null) search.set("source", params.source)
  const q = search.toString()
  return apiJson(`/analytics/accuracy-over-time${q ? `?${q}` : ""}`)
}

export async function refresh(): Promise<{ ok: boolean; resolved: number; unresolvable: number }> {
  return apiJson("/refresh", { method: "POST" })
}

export async function backfill(): Promise<{
  ok: boolean
  strike_updated: number
  strike_errors: [number, string, string][]
  backfilled: number
  errors: [number, string, string][]
}> {
  return apiJson("/backfill", { method: "POST" })
}

// ---------------------------------------------------------------------------
// Best Trade (watchlist + best prediction)
// ---------------------------------------------------------------------------

export async function getWatchlist(): Promise<{ symbols: string[] }> {
  return apiJson("/watchlist")
}

export async function addWatchlistSymbol(symbol: string): Promise<{ ok: boolean; symbol: string }> {
  return apiJson("/watchlist", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ symbol: symbol.trim().toUpperCase() }),
  })
}

export async function removeWatchlistSymbol(symbol: string): Promise<void> {
  await apiJson<{ ok?: boolean }>(`/watchlist/${encodeURIComponent(symbol)}`, { method: "DELETE" })
}

export async function getBestPredictionLatest(): Promise<import("./types").BestTradeLatest> {
  return apiJson("/best-prediction/latest")
}

export async function postBestPredictionPreview(horizon: string): Promise<{
  rows: import("./types").BestTradeSuggestionRow[]
  symbol_names: Record<string, string>
}> {
  return apiJson("/best-prediction/preview", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ horizon }),
  })
}

export async function postBestPredictionTrack(payload: import("./types").BestTradeTrackPayload): Promise<{
  id: number
  row: import("./types").DisplayRow | null
  updated?: boolean
}> {
  return apiJson("/best-prediction/track", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  })
}

export interface BestTradeLogParams {
  limit?: number
  offset?: number
  includeExcluded?: boolean
  ticker?: string
  direction?: string
  sortBy?: "ticker" | "days_left" | "timeframe" | "confidence" | "date"
  sortDir?: "asc" | "desc"
}

export async function getBestTradeLog(
  limit: number = 20,
  offset: number = 0,
  includeExcluded: boolean = true,
  opts?: BestTradeLogParams
): Promise<import("./types").BestTradeLogResponse> {
  const params = new URLSearchParams({
    limit: String(limit),
    offset: String(offset),
    include_excluded: String(includeExcluded),
  })
  if (opts?.ticker?.trim()) params.set("ticker", opts.ticker.trim())
  if (opts?.direction?.trim()) params.set("direction", opts.direction.trim())
  if (opts?.sortBy) params.set("sort_by", opts.sortBy)
  if (opts?.sortDir) params.set("sort_dir", opts.sortDir)
  return apiJson(`/best-trade-log?${params}`)
}

export async function setLogEntryExcluded(id: number, excluded: boolean): Promise<{ ok: boolean }> {
  return apiJson("/best-trade-log/exclude", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ id, excluded }),
  })
}

export async function deleteBestTradeLogEntry(logId: number): Promise<void> {
  await apiJson(`/best-trade-log/${logId}`, { method: "DELETE" })
}
