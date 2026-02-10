/** Single prediction card: status/rank circle, days left, symbol/horizon, Initial (optional Updated), optional actions. */
import type { DisplayRow } from "./types"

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

  return (
    <div className="prediction-card">
      <div className={`card-status card-status--${rank != null ? "rank" : status}`} title={statusTitle} aria-label={statusAriaLabel}>
        {statusContent}
      </div>
      <div className="card-days-left">{displayDays} days left</div>
      <div className="card-symbol-horizon">
        <span className="card-symbol">{row.symbol}</span>
        <span className="card-horizon">{row.horizon_label}</span>
      </div>
      {row.date_range_short && (
        <div className="card-date-range">{row.date_range_short}</div>
      )}
      <div className="card-initial-wrap">
        <span className="card-bubble-label">{initialLabel}</span>
        <span className="bubble bubble-initial bubble-sm">{row["Initial prediction"]}</span>
      </div>
      {showUpdated && (
        <div className="card-updated-wrap">
          <span className="card-bubble-label">Updated</span>
          <span className={`bubble bubble-sm ${row.bubble_type}`} style={row.bubble_type !== "gray" && row.bubble_type !== "white" ? { opacity: 0.35 + 0.65 * row.bubble_intensity } : undefined}>
            {row["Updated prediction"]}
          </span>
        </div>
      )}
      {row.Result !== "" && <div className="card-result">{row.Result}</div>}
      {showActions && onAdvanced != null && onArchive != null && onRemove != null && (
        <div className="card-actions">
          <button type="button" onClick={() => onAdvanced(row.id)} data-tooltip="Advanced" aria-label="Advanced">📊</button>
          <button type="button" onClick={() => onArchive(row.id)} data-tooltip="Archive" aria-label="Archive">📦</button>
          <button type="button" onClick={() => onRemove(row.id)} data-tooltip="Remove" aria-label="Remove">🗑️</button>
        </div>
      )}
    </div>
  )
}
