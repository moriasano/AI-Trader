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
      <div className="card-header">
        <span>{row.horizon_label}</span>
        <span>{row.date_range_short}</span>
      </div>
      <div className="days-remaining">Days left: {displayDays}</div>
      <div><strong>Initial:</strong> {row["Initial prediction"]}</div>
      <div>
        <strong>Updated:</strong>{" "}
        <span className={`bubble ${row.bubble_type}`} style={row.bubble_type !== "gray" && row.bubble_type !== "white" ? { opacity: 0.35 + 0.65 * row.bubble_intensity } : undefined}>
          {row["Updated prediction"]}
        </span>
      </div>
      {row.Result !== "" && <div className="result">Result: {row.Result}</div>}
      <div className="card-actions">
        <button type="button" onClick={() => onAdvanced(row.id)} title="Advanced" aria-label="Advanced">📊</button>
        <button type="button" onClick={() => onArchive(row.id)} title="Archive" aria-label="Archive">📦</button>
        <button type="button" onClick={() => onRemove(row.id)} className="danger" title="Remove" aria-label="Remove">🗑️</button>
      </div>
    </div>
  )
}
