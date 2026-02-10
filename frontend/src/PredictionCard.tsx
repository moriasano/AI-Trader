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

  return (
    <div className="prediction-card">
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
        <button type="button" onClick={() => onAdvanced(row.id)} title="Advanced" aria-label="Advanced">📊</button>
        <button type="button" onClick={() => onArchive(row.id)} title="Archive" aria-label="Archive">📦</button>
        <button type="button" onClick={() => onRemove(row.id)} title="Remove" aria-label="Remove">🗑️</button>
      </div>
    </div>
  )
}
