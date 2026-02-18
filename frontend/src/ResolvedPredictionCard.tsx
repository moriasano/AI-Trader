/** Dedicated card for resolved predictions: Results block (primary line + price chart) instead of Today's Update. */
import { useEffect, useState } from "react"
import type { DisplayRow } from "./types"
import type { PriceRow } from "./types"
import { getPrices } from "./api"
import {
  CardStatus,
  CardDaysLeft,
  CardDateRange,
  CardTitleHeader,
  CardActionsPredictions,
} from "./CardShared"

const INITIAL_FALLBACK_REGEX = /^(.+?)\s+(PUT|CALL)\s+([\d.]+)%$/

function parseInitialFallback(
  s: string
): { strikeDisplay: string; direction: string; confidencePct: string } | null {
  const m = (s ?? "").trim().match(INITIAL_FALLBACK_REGEX)
  if (!m) return null
  const strikePart = m[1].trim()
  const strikeDisplay = strikePart.startsWith("$") ? strikePart : strikePart
  return { strikeDisplay, direction: m[2], confidencePct: `${m[3]}%` }
}

function buildResultsPrimaryLine(row: DisplayRow): { text: string; hit: boolean } {
  const strike = row.suggested_strike
  const endClose = row.end_close
  const rec = (row.recommendation ?? "call").toLowerCase()
  const isCall = rec === "call"

  if (strike == null || strike <= 0 || endClose == null) {
    return { text: "Strike or close not recorded", hit: row.outcome === 1 }
  }

  // Derive hit and message from actual close vs strike (not stored outcome), so display
  // is always correct and we never show a negative dollar amount with "below".
  const aboveAmount = endClose - strike
  const belowAmount = strike - endClose
  const aboveDollar = Math.abs(aboveAmount).toFixed(2)
  const belowDollar = Math.abs(belowAmount).toFixed(2)

  if (isCall) {
    const hit = endClose >= strike
    if (hit) {
      return { text: `Closed $${aboveDollar} above strike`, hit: true }
    }
    return { text: `Closed $${belowDollar} below strike`, hit: false }
  } else {
    const hit = endClose <= strike
    if (hit) {
      return { text: `Closed $${belowDollar} below strike`, hit: true }
    }
    return { text: `Closed $${aboveDollar} above strike`, hit: false }
  }
}

/** Small price chart over the prediction period with strike overlay. No labels. */
function ResultsPriceChart({
  prices,
  strike,
  width = 240,
  height = 48,
}: {
  prices: PriceRow[]
  strike: number
  width?: number
  height?: number
}) {
  const padding = { top: 2, right: 2, bottom: 2, left: 2 }
  const innerWidth = width - padding.left - padding.right
  const innerHeight = height - padding.top - padding.bottom

  const closes = prices
    .map((r) => (r.close != null ? r.close : null))
    .filter((c): c is number => c != null && Number.isFinite(c))
  if (closes.length === 0) return null

  const minP = Math.min(...closes, strike)
  const maxP = Math.max(...closes, strike)
  const range = maxP - minP || 1
  const scaleY = (v: number) =>
    padding.top + innerHeight - ((v - minP) / range) * innerHeight
  const scaleX = (i: number) => padding.left + (i / Math.max(1, closes.length - 1)) * innerWidth

  const pathD = closes
    .map((c, i) => `${i === 0 ? "M" : "L"} ${scaleX(i)} ${scaleY(c)}`)
    .join(" ")
  const strikeY = scaleY(strike)

  return (
    <svg
      className="card-results-chart"
      viewBox={`0 0 ${width} ${height}`}
      preserveAspectRatio="none"
      role="img"
      aria-label="Price over prediction period with strike"
    >
      <path
        d={pathD}
        fill="none"
        stroke="var(--color-primary, #2563eb)"
        strokeWidth="1.5"
        vectorEffect="nonScalingStroke"
      />
      <line
        x1={padding.left}
        y1={strikeY}
        x2={width - padding.right}
        y2={strikeY}
        stroke="var(--color-muted, #6b7280)"
        strokeWidth="1"
        strokeDasharray="3 2"
        vectorEffect="nonScalingStroke"
      />
    </svg>
  )
}

export interface ResolvedPredictionCardProps {
  row: DisplayRow
  onAdvanced?: (id: number) => void
  onArchive?: (id: number) => void
  onRemove?: (id: number) => void
  showDaysLeft?: boolean
  showDateRange?: boolean
  showHorizon?: boolean
}

export function ResolvedPredictionCard({
  row,
  onAdvanced,
  onArchive,
  onRemove,
  showDaysLeft = true,
  showDateRange = true,
  showHorizon = true,
}: ResolvedPredictionCardProps) {
  const primary = buildResultsPrimaryLine(row)
  // Use derived hit (close vs strike) for status so card is correct even if stored outcome was wrong
  const status = primary.hit ? "correct" : "wrong"
  const daysRemaining = row["Days remaining"]
  const displayDays = typeof daysRemaining === "number" ? String(daysRemaining) : daysRemaining

  const initialStr = row["Initial prediction"] ?? ""
  const initialFallback = parseInitialFallback(initialStr)
  const headerStrike =
    (initialFallback ? initialFallback.strikeDisplay : null) ?? (row.strike_display ?? "—")
  const headerDirection =
    initialFallback?.direction ?? (row.recommendation === "put" ? "PUT" : "CALL")
  const initialConfidenceDisplay = initialFallback?.confidencePct ?? "—"
  const entryDisplay = (row.starting_price_display ?? row.strike_display ?? "—").trim() || "—"
  const strike = row.suggested_strike
  const endClose = row.end_close
  const startDate = (row.created_at ?? "").slice(0, 10)
  const endDate = (row.end_date ?? "").slice(0, 10)
  const canShowChart =
    strike != null && strike > 0 && startDate && endDate

  const [periodPrices, setPeriodPrices] = useState<PriceRow[]>([])
  useEffect(() => {
    if (!canShowChart || !row.symbol?.trim()) return
    let cancelled = false
    getPrices(row.symbol.trim())
      .then((rows) => {
        if (cancelled) return
        const filtered = rows.filter(
          (r) => r.date >= startDate && r.date <= endDate && r.close != null
        )
        setPeriodPrices(filtered)
      })
      .catch(() => setPeriodPrices([]))
    return () => { cancelled = true }
  }, [row.symbol, startDate, endDate, canShowChart])

  return (
    <div className="prediction-card prediction-card--resolved">
      <CardStatus
        statusClass={`card-status--${status}`}
        statusContent={primary.hit ? "✓" : "✗"}
        title={status === "correct" ? "Correct" : "Incorrect"}
        ariaLabel={status === "correct" ? "Correct" : "Incorrect"}
      />
      {showDaysLeft && (
        <CardDaysLeft resolved={true} displayDays={displayDays} />
      )}
      {showDateRange && row.date_range_short && (
        <CardDateRange dateRangeShort={row.date_range_short} />
      )}
      <CardTitleHeader
        symbol={row.symbol}
        strikeDisplay={headerStrike}
        direction={headerDirection}
        horizonLabel={row.horizon_label}
        showHorizon={showHorizon}
      />

      <div className="card-results">
        <div className="card-results-label">Results</div>
        <div className="card-results-meta">
          <span className="card-results-meta-line">Entry: {entryDisplay}</span>
          {endClose != null && Number.isFinite(endClose) && (
            <span className="card-results-meta-line">Close: ${endClose.toFixed(2)}</span>
          )}
        </div>
        {canShowChart && strike != null && periodPrices.length > 0 && (
          <div className="card-results-chart-wrap">
            <ResultsPriceChart prices={periodPrices} strike={strike} />
          </div>
        )}
        <div className="card-results-primary-line-wrap">
          <span
            className={`bubble bubble-sm ${primary.hit ? "green" : "red"}`}
          >
            {primary.text}
          </span>
        </div>
      </div>

      {onAdvanced != null && onArchive != null && onRemove != null && (
        <CardActionsPredictions
          id={row.id}
          onAdvanced={onAdvanced}
          onArchive={onArchive}
          onRemove={onRemove}
        />
      )}
    </div>
  )
}
