/** Shared presentational pieces for PredictionCard and ResolvedPredictionCard. */

export interface CardMetaLine {
  label: string
  value: string
}

export function CardStatus({
  statusClass,
  statusContent,
  title,
  ariaLabel,
}: {
  statusClass: string
  statusContent: string
  title: string
  ariaLabel: string
}) {
  return (
    <div className={`card-status ${statusClass}`} title={title} aria-label={ariaLabel}>
      {statusContent}
    </div>
  )
}

export function CardDaysLeft({
  resolved,
  displayDays,
}: {
  resolved: boolean
  displayDays: string
}) {
  const daysLabel =
    displayDays === "1"
      ? "1 trading day left"
      : `${displayDays} trading days left`
  return (
    <div className="card-days-left">
      {resolved ? "Resolved" : daysLabel}
    </div>
  )
}

export function CardDateRange({ dateRangeShort }: { dateRangeShort: string }) {
  return (
    <div className="card-date-under-days">
      {dateRangeShort.replace(/\s+to\s+/i, " → ")}
    </div>
  )
}

export function CardTitleHeader({
  symbol,
  strikeDisplay,
  direction,
  horizonLabel,
  showHorizon = true,
}: {
  symbol: string
  strikeDisplay: string
  direction: string
  horizonLabel?: string
  showHorizon?: boolean
}) {
  return (
    <div className="card-title-header">
      <span className="card-title-main">{symbol} {strikeDisplay} {direction}</span>
      {showHorizon && horizonLabel != null && (
        <span className="card-title-horizon">{horizonLabel}</span>
      )}
    </div>
  )
}

export function CardMetaBlock({
  lines,
  edges = false,
}: {
  lines: CardMetaLine[]
  edges?: boolean
}) {
  const blockClass = edges ? "card-meta-block card-meta-block--edges" : "card-meta-block"
  return (
    <div className={blockClass}>
      {lines.map(({ label, value }, i) => (
        <div key={i} className="card-meta-line">
          <span className="card-meta-label">{label}</span>
          <span className="card-meta-value">{value}</span>
        </div>
      ))}
    </div>
  )
}

export function CardActionsPredictions({
  id,
  onAdvanced,
  onArchive,
  onRemove,
}: {
  id: number
  onAdvanced: (id: number) => void
  onArchive: (id: number) => void
  onRemove: (id: number) => void
}) {
  return (
    <div className="card-actions">
      <button type="button" onClick={() => onAdvanced(id)} data-tooltip="Advanced" aria-label="Advanced">📊</button>
      <button type="button" onClick={() => onArchive(id)} data-tooltip="Archive" aria-label="Archive">📦</button>
      <button type="button" onClick={() => onRemove(id)} data-tooltip="Remove" aria-label="Remove">🗑️</button>
    </div>
  )
}
