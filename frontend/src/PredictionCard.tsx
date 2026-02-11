/** Single prediction card: status/rank circle, days left, symbol/horizon, Initial (optional Updated), optional actions or Track. */
import type { DisplayRow } from "./types"
import type { BestTradeTrackPayload } from "./types"

function rankLabel(rank: number): string {
  if (rank === 1) return "1st"
  if (rank === 2) return "2nd"
  if (rank === 3) return "3rd"
  return String(rank)
}

export interface PredictionCardProps {
  row: DisplayRow
  onAdvanced?: (id: number) => void
  onArchive?: (id: number) => void
  onRemove?: (id: number) => void
  /** Show Updated prediction bubble (default true). Set false for simplified view (e.g. Best Trade). */
  showUpdated?: boolean
  /** Show action buttons Advanced / Archive / Remove (default true). Set false when actions live on another tab. */
  showActions?: boolean
  /** Optional rank (1–3) for Best Trade cards: show "1st", "2nd", "3rd" instead of status circle. */
  rank?: number
  /** Label for the initial prediction bubble (default "Initial"). Use "Prediction" for Best Trade cards. */
  initialLabel?: string
  /** Best Trade: payload for Track API. When set with onTrack, show Track button (or Tracked if tracked=true). */
  trackPayload?: BestTradeTrackPayload
  /** Best Trade: called when user clicks Track. */
  onTrack?: () => void
  /** Best Trade: true after tracking; show "Tracked" and disable button. */
  tracked?: boolean
  /** Show "X days left" (default true). Set false for Best Trade row where it repeats. */
  showDaysLeft?: boolean
  /** Show date range under symbol (default true). Set false for Best Trade; date is shown at row level. */
  showDateRange?: boolean
  /** Show horizon (e.g. "1 wk") next to symbol (default true). Set false for Best Trade; row label has "1 week", etc. */
  showHorizon?: boolean
}

export function PredictionCard({
  row,
  onAdvanced,
  onArchive,
  onRemove,
  showUpdated = true,
  showActions = true,
  rank,
  initialLabel = "Initial",
  trackPayload,
  onTrack,
  tracked = false,
  showDaysLeft = true,
  showDateRange = true,
  showHorizon = true,
}: PredictionCardProps) {
  const daysRemaining = row["Days remaining"]
  const displayDays = typeof daysRemaining === "number" ? String(daysRemaining) : daysRemaining

  // Status circle (top right): rank (1st/2nd/3rd) when rank provided; else pending −, correct ✓, wrong ✗
  const result = (row.Result ?? "").trim()
  const status: "pending" | "correct" | "wrong" =
    result === "✓" ? "correct" : result === "✗" ? "wrong" : "pending"

  const statusContent = rank != null ? rankLabel(rank) : (status === "pending" ? "−" : status === "correct" ? "✓" : "✗")
  const statusTitle = rank != null ? `Rank ${rank}` : (status === "pending" ? "Not completed" : status === "correct" ? "Correct" : "Incorrect")
  const statusAriaLabel = rank != null ? `Rank ${rank}` : (status === "pending" ? "Not completed" : status === "correct" ? "Correct" : "Incorrect")

  const rankClass = rank != null ? `card-status--rank card-status--rank-${rank}` : ""
  const statusClass = rank != null ? rankClass : `card-status--${status}`

  const isBestTradeCard = initialLabel === "Prediction" || initialLabel === "Accuracy"
  const strikeInline = isBestTradeCard
  const directionLabel = row.recommendation === "put" ? "PUT" : "CALL"
  const confidencePct = isBestTradeCard
    ? ((row["Initial prediction"] ?? "").match(/\d+\.?\d*%$/)?.[0] ?? "—")
    : ""
  const initialBubbleText = isBestTradeCard
    ? confidencePct
    : (row["Initial prediction"] ?? "")
  const entryDisplay = (row.starting_price_display ?? row.strike_display ?? "—").trim() || "—"
  const suggestedValue = isBestTradeCard
    ? `${row.strike_display ?? "—"} ${directionLabel}`
    : ""
  return (
    <div className="prediction-card">
      <div className={`card-status ${statusClass}`} title={statusTitle} aria-label={statusAriaLabel}>
        {statusContent}
      </div>
      {showDaysLeft && <div className="card-days-left">{displayDays} days left</div>}
      <div className="card-symbol-horizon">
        {isBestTradeCard && (
          <span className={`card-direction-arrow card-direction-arrow--${row.recommendation === "put" ? "down" : "up"}`} aria-hidden>
            {row.recommendation === "put" ? "↓" : "↑"}
          </span>
        )}
        <span className="card-symbol">{row.symbol}</span>
        {strikeInline && !isBestTradeCard && (
          <>
            <span className="card-strike-inline">{row.strike_display ?? "—"}</span>
            <span className="card-direction-inline">{directionLabel}</span>
          </>
        )}
        {showHorizon && <span className="card-horizon">{row.horizon_label}</span>}
      </div>
      {isBestTradeCard && (
        <div className="card-best-trade-meta">
          <div className="card-suggested-wrap">
            <span className="bubble bubble-initial bubble-sm">{suggestedValue}</span>
          </div>
          <div className="card-meta-row">
            <span className="card-bubble-label">Confidence</span>
            <span className="card-meta-value">{confidencePct}</span>
          </div>
          <div className="card-meta-row">
            <span className="card-bubble-label">Entry</span>
            <span className="card-meta-value">{entryDisplay}</span>
          </div>
        </div>
      )}
      {!isBestTradeCard && (
        <>
          <div className="card-prediction-meta">
            <div className="card-initial-wrap">
              <span className="bubble bubble-initial bubble-initial--lg">{initialBubbleText}</span>
            </div>
          </div>
          <div className="card-entry-date-wrap">
            <div className="card-entry">
              Entry: {entryDisplay}
            </div>
            {showDateRange && row.date_range_short && (
              <div className="card-date-range card-date-range--footer">{row.date_range_short}</div>
            )}
          </div>
          {showUpdated && (
            <div className="card-updated-row">
              <span className="card-bubble-label">Updated</span>
              <span className={`bubble bubble-sm ${row.bubble_type}`} style={row.bubble_type !== "gray" && row.bubble_type !== "white" ? { opacity: 0.35 + 0.65 * row.bubble_intensity } : undefined}>
                {row["Updated prediction"]}
              </span>
            </div>
          )}
        </>
      )}
      {row.Result !== "" && <div className="card-result">{row.Result}</div>}
      {showActions && onAdvanced != null && onArchive != null && onRemove != null && (
        <div className="card-actions">
          <button type="button" onClick={() => onAdvanced(row.id)} data-tooltip="Advanced" aria-label="Advanced">📊</button>
          <button type="button" onClick={() => onArchive(row.id)} data-tooltip="Archive" aria-label="Archive">📦</button>
          <button type="button" onClick={() => onRemove(row.id)} data-tooltip="Remove" aria-label="Remove">🗑️</button>
        </div>
      )}
      {!showActions && trackPayload != null && (
        <div className="card-actions card-actions--track">
          {tracked ? (
            <button type="button" className="card-tracked" disabled aria-label="Tracked">Tracked</button>
          ) : (
            <button type="button" className="card-track-btn" onClick={onTrack} data-tooltip="Add to Predictions" aria-label="Track">Track</button>
          )}
        </div>
      )}
    </div>
  )
}
