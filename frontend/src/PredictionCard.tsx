/** Single prediction card: status circle, days left, symbol/horizon, Initial/Updated bubbles, actions. */
import type { DisplayRow } from "./types"

interface PredictionCardProps {
  row: DisplayRow
  onAdvanced: (id: number) => void
  onArchive: (id: number) => void
  onRemove: (id: number) => void
}

export function PredictionCard({ row, onAdvanced, onArchive, onRemove }: PredictionCardProps) {
  const daysRemaining = row["Days remaining"]
  const displayDays = typeof daysRemaining === "number" ? String(daysRemaining) : daysRemaining

  // Status circle (top right): pending −, correct ✓ green, wrong ✗ red
  const result = (row.Result ?? "").trim()
  const status: "pending" | "correct" | "wrong" =
    result === "✓" ? "correct" : result === "✗" ? "wrong" : "pending"

  return (
    <div className="prediction-card">
      <div className={`card-status card-status--${status}`} title={status === "pending" ? "Not completed" : status === "correct" ? "Correct" : "Incorrect"} aria-label={status === "pending" ? "Not completed" : status === "correct" ? "Correct" : "Incorrect"}>
        {status === "pending" ? "−" : status === "correct" ? "✓" : "✗"}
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
        <span className="card-bubble-label">Initial</span>
        <span className="bubble bubble-initial bubble-sm">{row["Initial prediction"]}</span>
      </div>
      <div className="card-updated-wrap">
        <span className="card-bubble-label">Updated</span>
        <span className={`bubble bubble-sm ${row.bubble_type}`} style={row.bubble_type !== "gray" && row.bubble_type !== "white" ? { opacity: 0.35 + 0.65 * row.bubble_intensity } : undefined}>
          {row["Updated prediction"]}
        </span>
      </div>
      {row.Result !== "" && <div className="card-result">{row.Result}</div>}
      <div className="card-actions">
        <button type="button" onClick={() => onAdvanced(row.id)} data-tooltip="Advanced" aria-label="Advanced">📊</button>
        <button type="button" onClick={() => onArchive(row.id)} data-tooltip="Archive" aria-label="Archive">📦</button>
        <button type="button" onClick={() => onRemove(row.id)} data-tooltip="Remove" aria-label="Remove">🗑️</button>
      </div>
    </div>
  )
}
