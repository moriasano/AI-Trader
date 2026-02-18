/** Single prediction card: status/rank circle, days left, symbol/horizon, Initial (optional Updated), optional actions or Track. */
import type { DisplayRow } from "./types"
import type { BestTradeTrackPayload } from "./types"
import {
  CardStatus,
  CardDaysLeft,
  CardDateRange,
  CardTitleHeader,
  CardMetaBlock,
  CardActionsPredictions,
} from "./CardShared"

const PREDICTION_REGEX = /^\$([\d.]+)\s+(PUT|CALL)\s+([\d.]+)%$/
/** Matches "— PUT 77.2%" or "$276 PUT 77.2%" so we can show direction and confidence when strike is missing. */
const INITIAL_FALLBACK_REGEX = /^(.+?)\s+(PUT|CALL)\s+([\d.]+)%$/

function parsePrediction(s: string): { strike: number; direction: string; confidence: number } | null {
  const m = (s ?? "").trim().match(PREDICTION_REGEX)
  if (!m) return null
  return { strike: Number(m[1]), direction: m[2], confidence: Number(m[3]) }
}

/** When Initial is "— PUT 77.2%", extract direction and confidence for display. */
function parseInitialFallback(
  s: string
): { strikeDisplay: string; direction: string; confidencePct: string } | null {
  const m = (s ?? "").trim().match(INITIAL_FALLBACK_REGEX)
  if (!m) return null
  const strikePart = m[1].trim()
  const strikeDisplay = strikePart.startsWith("$") ? strikePart : strikePart // "—" or "$276"
  return { strikeDisplay, direction: m[2], confidencePct: `${m[3]}%` }
}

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
  // Best Trade: price delta % = (strike - entry) / entry (model's expected move to strike)
  const entryNum = row.starting_price != null ? Number(row.starting_price) : NaN
  const strikeNum = row.suggested_strike != null ? Number(row.suggested_strike) : NaN
  const priceDeltaPct =
    isBestTradeCard && Number.isFinite(entryNum) && entryNum > 0 && Number.isFinite(strikeNum)
      ? ((strikeNum - entryNum) / entryNum) * 100
      : null
  const priceDeltaPctDisplay =
    priceDeltaPct !== null
      ? `${priceDeltaPct >= 0 ? "+" : ""}${priceDeltaPct.toFixed(1)}%`
      : "—"

  // Parse Initial/Updated for regular cards: header + deltas
  const initialStr = row["Initial prediction"] ?? ""
  const initialParsed = parsePrediction(initialStr)
  const initialFallback = parseInitialFallback(initialStr)
  const updatedParsed = parsePrediction(row["Updated prediction"] ?? "")
  // Show Initial confidence and strike/direction even when strike is "—" (e.g. "— PUT 77.2%")
  const initialConfidenceDisplay = initialParsed
    ? `${initialParsed.confidence}%`
    : initialFallback
      ? initialFallback.confidencePct
      : "—"
  const priceDelta =
    initialParsed && updatedParsed
      ? Math.round(updatedParsed.strike) - Math.round(initialParsed.strike)
      : null
  const confidenceDelta =
    initialParsed && updatedParsed
      ? updatedParsed.confidence - initialParsed.confidence
      : null
  const priceDeltaDisplay =
    priceDelta !== null
      ? `${priceDelta >= 0 ? "+" : "-"}$${Math.abs(priceDelta).toFixed(0)}`
      : "—"
  const confidenceDeltaDisplay =
    confidenceDelta !== null
      ? `${confidenceDelta >= 0 ? "+" : ""}${confidenceDelta.toFixed(1)}%`
      : "—"
  const headerStrike =
    initialParsed
      ? `$${initialParsed.strike.toFixed(0)}`
      : (initialFallback ? initialFallback.strikeDisplay : null) ?? (row.strike_display ?? "—")
  const headerDirection =
    initialParsed
      ? initialParsed.direction
      : initialFallback
        ? initialFallback.direction
        : (row.recommendation === "put" ? "PUT" : "CALL")

  const cardClassName = [
    "prediction-card",
    isBestTradeCard && "prediction-card--best-trade",
    isBestTradeCard && rank != null && `prediction-card--rank-${rank}`,
  ]
    .filter(Boolean)
    .join(" ")
  return (
    <div className={cardClassName}>
      <CardStatus
        statusClass={statusClass}
        statusContent={statusContent}
        title={statusTitle}
        ariaLabel={statusAriaLabel}
      />
      {showDaysLeft && (
        <CardDaysLeft
          resolved={result === "✓" || result === "✗"}
          displayDays={displayDays}
        />
      )}
      {isBestTradeCard && (
        <>
          <CardTitleHeader
            symbol={row.symbol}
            strikeDisplay={row.strike_display ?? "—"}
            direction={directionLabel}
            horizonLabel={row.horizon_label}
            showHorizon={showHorizon}
          />
          {showDateRange && row.date_range_short && (
            <CardDateRange dateRangeShort={row.date_range_short} />
          )}
          <CardMetaBlock
            lines={[
              { label: "Entry", value: entryDisplay },
              { label: "Price Δ", value: priceDeltaPctDisplay },
              { label: "Confidence", value: confidencePct },
            ]}
            edges
          />
        </>
      )}
      {!isBestTradeCard && (
        <>
          <CardTitleHeader
            symbol={row.symbol}
            strikeDisplay={headerStrike}
            direction={headerDirection}
            horizonLabel={row.horizon_label}
            showHorizon={showHorizon}
          />
          {showDateRange && row.date_range_short && (
            <CardDateRange dateRangeShort={row.date_range_short} />
          )}
          <CardMetaBlock
            lines={[
              { label: "Entry", value: entryDisplay },
              { label: "Confidence", value: initialConfidenceDisplay },
            ]}
          />
          {showUpdated && (
            <div className="card-changes">
              <div className="card-changes-label">Today's Update</div>
              <div className="card-changes-pill-wrap">
                <span className={`bubble bubble-sm ${row.bubble_type}`} style={row.bubble_type !== "gray" && row.bubble_type !== "white" ? { opacity: 0.35 + 0.65 * row.bubble_intensity } : undefined}>
                  {row["Updated prediction"]}
                </span>
              </div>
              <div className="card-changes-row">
                <span className="card-changes-item-label">Price Target Δ</span>
                <span className="card-changes-item-value">{priceDeltaDisplay}</span>
              </div>
              <div className="card-changes-row">
                <span className="card-changes-item-label">Confidence Δ</span>
                <span className="card-changes-item-value">{confidenceDeltaDisplay}</span>
              </div>
            </div>
          )}
          {!showUpdated && initialBubbleText && (
            <div className="card-initial-row">
              <span className="card-bubble-label">{initialLabel}</span>
              <span className="bubble bubble-initial bubble-sm">{initialBubbleText}</span>
            </div>
          )}
        </>
      )}
      {showActions && onAdvanced != null && onArchive != null && onRemove != null && (
        <CardActionsPredictions
          id={row.id}
          onAdvanced={onAdvanced}
          onArchive={onArchive}
          onRemove={onRemove}
        />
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
