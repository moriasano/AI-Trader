/** Response from GET /api/predictions */
export interface PredictionsResponse {
  rows: DisplayRow[]
  symbol_names: Record<string, string>
}

/** Display row for one prediction (from GET /api/predictions) */
export interface DisplayRow {
  id: number
  symbol: string
  end_date: string
  "Days remaining": number | string
  horizon_label: string
  date_range_short: string
  "Initial prediction": string
  "Updated prediction": string
  Result: string
  bubble_type: "white" | "green" | "red" | "gray"
  bubble_intensity: number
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
}

export interface SnapshotDay {
  day: string
  avg_confidence: number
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
  accuracy_all?: {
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

/** Response from GET /api/best-prediction/latest */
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

export interface ArchivedPage {
  items: Prediction[]
  total: number
  page: number
  page_size: number
}
