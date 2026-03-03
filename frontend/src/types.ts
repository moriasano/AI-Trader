/**
 * CENTRAL: API response types and DisplayRow (backend contract).
 * DisplayRow shape must match backend build_prediction_display_rows(). Add new API types here.
 * See docs/HANDOFF-CARD-DISPLAY.md, docs/CODEBASE-MAINTENANCE.md.
 */

/** Response from GET /api/predictions */
export interface PredictionsResponse {
  rows: DisplayRow[]
  symbol_names: Record<string, string>
}

/** Display row for one prediction (from GET /api/predictions). Initial/Updated format: $X PUT/CALL N%. */
export interface DisplayRow {
  id: number
  symbol: string
  end_date: string
  "Days remaining": number | string
  horizon_label: string
  date_range_short: string
  /** Strike for own line on card: "$150" or "—" when missing. See HANDOFF-STRIKE. */
  strike_display: string
  /** Price at time of prediction (Best Trade preview): "$150" or "—". Optional on regular display rows. */
  starting_price_display?: string
  /** Numeric entry price (Best Trade preview) for price delta %; optional. */
  starting_price?: number | null
  /** Numeric suggested strike (Best Trade preview) for price delta %; optional. */
  suggested_strike?: number | null
  "Initial prediction": string
  "Updated prediction": string
  Result: string
  bubble_type: "white" | "green" | "red" | "gray"
  bubble_intensity: number
  /** Present on Best Trade preview rows: "call" | "put" for title CALL/PUT. */
  recommendation?: string
  /** Numeric updated confidence (0–100) for sort/group; null when Updated is "—". See HANDOFF-CARD-DISPLAY § Sort and filter. */
  updated_confidence?: number | null
  /** Raw horizon for grouping (e.g. "1w", "1mo"). */
  horizon?: string
  /** Date string YYYY-MM-DD for future date filter. */
  created_at?: string | null
  /** "manual" | "best_trade" for future source filter. */
  source?: string
  /** Resolved only: close at end_date for Results block. */
  end_close?: number | null
  /** Resolved only: 1 = hit, 0 = miss. */
  outcome?: number | null
}

export interface HorizonOption {
  label: string
  value: string
}

export interface Prediction {
  id: number
  symbol: string
  recommendation: string
  confidence: number
  created_at: string
  end_date: string
  horizon: string
  resolved_at: string | null
  outcome: number | null
  features_json: string | null
  feature_set_version: string | null
  archived?: number
  archived_at?: string | null
  /** "manual" | "best_trade" — how this prediction was added (Manual Prediction vs Best Trade Track). */
  source?: string
  /** Price at creation (for Entry display). */
  starting_price?: number | null
  /** Predicted strike at creation. */
  suggested_strike?: number | null
  /** Close at creation (stored at resolution for ML / Resolution detail). */
  start_close?: number | null
  /** Close at end_date (stored at resolution for ML / Resolution detail). */
  end_close?: number | null
}

export interface SnapshotDay {
  day: string
  avg_confidence: number
  features_json?: string | null
  feature_set_version?: string | null
  /** Strike from first snapshot of the day (for Strike over time chart in Advanced). */
  suggested_strike?: number | null
}

export interface PriceRow {
  date: string
  open: number | null
  high: number | null
  low: number | null
  close: number | null
  volume: number | null
}

export interface Analytics {
  active_count: number
  archived_count: number
  accuracy: {
    total_resolved: number
    correct: number
    accuracy_pct: number
    by_symbol: Record<string, { total: number; correct: number; pct: number }>
    by_horizon: Record<string, { total: number; correct: number; pct: number }>
  }
  accuracy_best_trade?: {
    total_resolved: number
    correct: number
    accuracy_pct: number
    by_symbol: Record<string, { total: number; correct: number; pct: number }>
    by_horizon: Record<string, { total: number; correct: number; pct: number }>
  }
  /** Best Trade log: all suggestions (tracked or not). Used for Best Trade Performance widget. */
  accuracy_best_trade_log?: {
    total_resolved: number
    correct: number
    accuracy_pct: number
    by_symbol: Record<string, { total: number; correct: number; pct: number }>
    by_horizon: Record<string, { total: number; correct: number; pct: number }>
  }
  accuracy_all?: {
    total_resolved: number
    correct: number
    accuracy_pct: number
    by_symbol: Record<string, { total: number; correct: number; pct: number }>
    by_horizon: Record<string, { total: number; correct: number; pct: number }>
  }
  /** Strike hit %: resolved predictions that had suggested_strike set. See HANDOFF-STRIKE. */
  accuracy_strike?: {
    total_resolved: number
    correct: number
    accuracy_pct: number
    by_symbol: Record<string, { total: number; correct: number; pct: number }>
    by_horizon: Record<string, { total: number; correct: number; pct: number }>
  }
  by_symbol: Record<string, number>
  by_horizon: Record<string, number>
  confidences: number[]
}

/** One point in the accuracy-over-time chart (cumulative accuracy as of that date). */
export interface AccuracyOverTimePoint {
  date: string
  accuracy_pct: number
  total_resolved: number
  correct: number
}

/** Response from GET /api/analytics/accuracy-over-time. */
export interface AccuracyOverTimeResponse {
  points: AccuracyOverTimePoint[]
}

/** Response from GET /api/best-prediction/latest (dashboard only; grid from sessionStorage + preview) */
export interface BestTradeLatest {
  rows: DisplayRow[]
  symbol_names: Record<string, string>
  dashboard: {
    total: number
    correct: number
    wrong: number
    pending: number
    accuracy_pct: number
  }
}

/** Payload sent to POST /api/best-prediction/track when user clicks Track on a card */
export interface BestTradeTrackPayload {
  symbol: string
  recommendation: string
  confidence: number
  horizon: string
  features?: Record<string, unknown>
  feature_set_version?: string
}

/** One suggestion row from POST /api/best-prediction/preview: display fields + track payload (id may be 0) */
export interface BestTradeSuggestionRow extends DisplayRow {
  recommendation: string
  horizon: string
  confidence: number
  features?: Record<string, unknown>
  feature_set_version?: string
  tracked?: boolean
}

/** One row from GET /api/best-trade-log (Best Trade full log modal) */
export interface BestTradeLogRow {
  id: number
  symbol: string
  horizon: string
  recommendation: string
  confidence: number
  created_at: string
  end_date: string
  resolved_at: string | null
  outcome: number | null
  start_close: number | null
  end_close: number | null
  excluded_from_training: number
  features_json?: string | null
  feature_set_version?: string | null
  starting_price?: number | null
  suggested_strike?: number | null
}

/** Response from GET /api/best-trade-log */
export interface BestTradeLogResponse {
  rows: BestTradeLogRow[]
  total: number
  /** Distinct symbols in the log (for ticker filter dropdown) */
  tickers?: string[]
}

export interface ArchivedPage {
  items: Prediction[]
  total: number
  page: number
  page_size: number
  /** Distinct symbols in archived (for ticker filter dropdown) */
  tickers?: string[]
}
