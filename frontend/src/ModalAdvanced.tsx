/**
 * Advanced (detail) modal: Chart (price + strike + confidence overlaid, toggles), Details,
 * Data (OHLC + Features), Resolution (when resolved). Uses design tokens for charts; fixed size; header strip.
 */
import { useEffect, useState } from "react"
import {
  LineChart as RechartsLineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from "recharts"
import { getPrediction, getPredictionSnapshots, getPrices } from "./api"
import type { Prediction, PriceRow, SnapshotDay } from "./types"
import type { ToastType } from "./Toast"
import { getErrorMessage, formatChartDate } from "./utils"

/** Format "Ends in N days" or "Ended N days ago" from end_date (YYYY-MM-DD). */
function formatEndsIn(endDate: string): string {
  const end = new Date(endDate.slice(0, 10))
  const today = new Date()
  today.setHours(0, 0, 0, 0)
  end.setHours(0, 0, 0, 0)
  const diffDays = Math.round((end.getTime() - today.getTime()) / (1000 * 60 * 60 * 24))
  if (diffDays > 0) return `Ends in ${diffDays} day${diffDays === 1 ? "" : "s"}`
  if (diffDays < 0) return `Ended ${Math.abs(diffDays)} day${Math.abs(diffDays) === 1 ? "" : "s"} ago`
  return "Ends today"
}

/** Days elapsed from created_at to today; remaining from today to end_date. */
function formatDaysElapsedRemaining(createdAt: string, endDate: string): { elapsed: number; remaining: number } {
  const start = new Date(createdAt.slice(0, 10))
  const end = new Date(endDate.slice(0, 10))
  const today = new Date()
  today.setHours(0, 0, 0, 0)
  start.setHours(0, 0, 0, 0)
  end.setHours(0, 0, 0, 0)
  const elapsed = Math.max(0, Math.round((today.getTime() - start.getTime()) / (1000 * 60 * 60 * 24)))
  const remaining = Math.max(0, Math.round((end.getTime() - today.getTime()) / (1000 * 60 * 60 * 24)))
  return { elapsed, remaining }
}

function FeaturesTable({ featuresJson }: { featuresJson: string }) {
  let features: Record<string, unknown> = {}
  try {
    features = JSON.parse(featuresJson) as Record<string, unknown>
  } catch {
    return <p className="text-caption">Could not parse stored features.</p>
  }
  const entries = Object.entries(features)
  if (entries.length === 0) return <p className="text-caption">No features recorded.</p>
  return (
    <div className="modal-features-wrap">
      <table className="modal-detail-table">
        <thead>
          <tr>
            <th>Feature</th>
            <th>Value</th>
          </tr>
        </thead>
        <tbody>
          {entries.map(([name, value]) => (
            <tr key={name}>
              <td>{name}</td>
              <td>{String(value)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

type AdvancedTabId = "chart" | "details" | "data" | "resolution"

interface ModalAdvancedProps {
  predictionId: number
  symbol: string
  onClose: () => void
  onNotify: (type: ToastType, text: string) => void
}

const BASE_TABS: { id: AdvancedTabId; label: string }[] = [
  { id: "chart", label: "Chart" },
  { id: "details", label: "Details" },
  { id: "data", label: "Data" },
]

export function ModalAdvanced({ predictionId, symbol, onClose, onNotify }: ModalAdvancedProps) {
  const [pred, setPred] = useState<Prediction | null>(null)
  const [snapshots, setSnapshots] = useState<SnapshotDay[]>([])
  const [prices, setPrices] = useState<PriceRow[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [activeTab, setActiveTab] = useState<AdvancedTabId>("chart")
  const [showPrice, setShowPrice] = useState(true)
  const [showStrike, setShowStrike] = useState(true)
  const [showConfidence, setShowConfidence] = useState(true)
  /** Features tab: which date's features to show (date string as key). */
  const [selectedFeatureDate, setSelectedFeatureDate] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    setError(null)
    const id = Number(predictionId)
    const sym = String(symbol || "").trim() || ""
    Promise.all([
      getPrediction(id),
      getPredictionSnapshots(id),
      sym ? getPrices(sym) : Promise.resolve([]),
    ])
      .then(([p, snap, pr]) => {
        if (!cancelled) {
          setPred(p)
          setSnapshots(snap)
          setPrices(pr)
        }
      })
      .catch((e) => {
        if (!cancelled) {
          const msg = getErrorMessage(e, "Failed to load detail")
          setError(msg)
          onNotify("error", msg)
        }
      })
      .finally(() => !cancelled && setLoading(false))
    return () => { cancelled = true }
  }, [predictionId, symbol])

  // When Features tab data loads, set selected feature date to first page if none or invalid
  const snapshotDaysWithFeaturesKey = snapshots.filter((s) => s.features_json).map((s) => s.day).join(",")
  useEffect(() => {
    if (pred == null) return
    const atPredDate = pred.created_at?.slice(0, 10) ?? ""
    const snapshotDatesWithFeatures = snapshots.filter((s) => s.features_json).map((s) => s.day)
    const allDates = [atPredDate, ...snapshotDatesWithFeatures]
    if (allDates.length === 0) return
    if (selectedFeatureDate == null || !allDates.includes(selectedFeatureDate)) {
      setSelectedFeatureDate(allDates[0])
    }
  }, [pred?.id, pred?.created_at, snapshotDaysWithFeaturesKey, selectedFeatureDate])

  // Price chart: from prediction created_at through end_date (prediction period only; keeps points bounded)
  const predictionStart = pred?.created_at?.slice(0, 10) ?? ""
  const predictionEnd = pred?.end_date?.slice(0, 10) ?? ""
  const priceChartData =
    prices.length > 0 && predictionStart
      ? prices
          .filter((r) => {
            const d = r.date?.slice(0, 10) ?? ""
            return d >= predictionStart && (d <= predictionEnd || !predictionEnd)
          })
          .map((r) => ({
            date: r.date,
            close: r.close != null ? Number(r.close) : null,
          }))
          .filter((d) => d.close != null) as { date: string; close: number }[]
      : []
  // All snapshot days; strike only when present (avoids gaps for confidence when strike is null in DB)
  const strikeChartData = snapshots.map((s) => ({
    day: s.day,
    strike: s.suggested_strike != null ? Number(s.suggested_strike) : undefined,
    confidence: s.avg_confidence,
  }))

  // Merged chart: price (close), strike, confidence by date since prediction start
  const chartData =
    predictionStart && (priceChartData.length > 0 || snapshots.length > 0)
      ? (() => {
          const priceDates = priceChartData.map((r) => r.date)
          const snapshotDates = snapshots.map((s) => s.day)
          const allDates = [...new Set([...priceDates, ...snapshotDates])]
            .filter((d) => d >= predictionStart && (!predictionEnd || d <= predictionEnd))
            .sort()
          return allDates.map((date) => {
            const close = priceChartData.find((r) => r.date === date)?.close ?? undefined
            const snap = snapshots.find((s) => s.day === date)
            return {
              date,
              close: close != null ? close : undefined,
              strike: snap?.suggested_strike != null ? Number(snap.suggested_strike) : undefined,
              confidence: snap?.avg_confidence != null ? snap.avg_confidence : undefined,
            }
          })
        })()
      : []

  const tabs =
    pred?.resolved_at != null
      ? [...BASE_TABS, { id: "resolution" as AdvancedTabId, label: "Resolution" }]
      : BASE_TABS

  // At-a-glance: latest confidence from last snapshot or pred
  const latestConfidence =
    snapshots.length > 0
      ? snapshots[snapshots.length - 1].avg_confidence
      : pred?.confidence != null
        ? pred.confidence
        : null
  const recommendationLabel = pred?.recommendation === "call" ? "CALL" : pred?.recommendation === "put" ? "PUT" : (pred?.recommendation ?? "").toUpperCase()

  // Strike vs last close (for Details): use last close in prediction window or end_close if resolved
  const lastCloseInPeriod =
    pred?.resolved_at != null && pred?.end_close != null
      ? Number(pred.end_close)
      : priceChartData.length > 0
        ? priceChartData[priceChartData.length - 1].close
        : null
  const strikeVal = pred?.suggested_strike != null ? Number(pred.suggested_strike) : null
  const strikeVsCloseText =
    strikeVal != null && lastCloseInPeriod != null
      ? (() => {
          const pct = ((lastCloseInPeriod - strikeVal) / strikeVal) * 100
          const dir = pct >= 0 ? "above" : "below"
          return `Strike $${strikeVal.toFixed(2)} · Last close $${lastCloseInPeriod.toFixed(2)} (${Math.abs(pct).toFixed(1)}% ${dir} strike)`
        })()
      : null

  // Confidence trend: first → last snapshot
  const confidenceTrendText =
    snapshots.length >= 2
      ? (() => {
          const first = snapshots[0].avg_confidence
          const last = snapshots[snapshots.length - 1].avg_confidence
          const dir = last > first ? "up" : last < first ? "down" : "flat"
          return `Confidence: ${first.toFixed(0)}% → ${last.toFixed(0)}% (${dir})`
        })()
      : null

  const { elapsed, remaining } =
    pred?.created_at && pred?.end_date
      ? formatDaysElapsedRemaining(pred.created_at, pred.end_date)
      : { elapsed: 0, remaining: 0 }

  // Features (Data tab): pages = at prediction + snapshot days that have features (date as key)
  const featurePages =
    pred != null
      ? (() => {
          const atPred: { date: string; label: string; features_json: string | null; feature_set_version: string | null } = {
            date: pred.created_at?.slice(0, 10) ?? "",
            label: "At prediction",
            features_json: pred.features_json ?? null,
            feature_set_version: pred.feature_set_version ?? null,
          }
          const fromSnapshots = snapshots
            .filter((s) => s.features_json)
            .map((s) => ({
              date: s.day,
              label: s.day,
              features_json: s.features_json ?? null,
              feature_set_version: s.feature_set_version ?? null,
            }))
          return [atPred, ...fromSnapshots]
        })()
      : []
  const currentFeaturePageIndex = selectedFeatureDate != null
    ? featurePages.findIndex((p) => p.date === selectedFeatureDate)
    : 0
  const effectiveFeatureIndex = currentFeaturePageIndex >= 0 ? currentFeaturePageIndex : 0
  const currentFeaturePage = featurePages[effectiveFeatureIndex] ?? null

  // OHLC: same window as price chart (prediction period)
  const ohlcFiltered =
    prices.length > 0 && predictionStart
      ? prices
          .filter((r) => {
            const d = r.date?.slice(0, 10) ?? ""
            return d >= predictionStart && (d <= predictionEnd || !predictionEnd)
          })
          .slice()
          .reverse()
      : prices.slice(-60).reverse()

  return (
    <div className="modal-overlay" onClick={onClose} role="dialog" aria-modal="true" style={{ zIndex: 9999 }}>
      <div className="modal modal--advanced" onClick={(e) => e.stopPropagation()} style={{ zIndex: 10000 }}>
        <div className="modal-header">
          <div className="modal-header-left">
            <h2 className="modal-title">{symbol}</h2>
            {!loading && !error && pred && (
              <>
                <span className={`modal-source-badge modal-source-badge--${(pred.source || "manual") === "best_trade" ? "best-trade" : "manual"}`}>
                  {(pred.source || "manual") === "best_trade" ? "Best Trade" : "Manual"}
                </span>
                {pred.resolved_at != null && (
                  <span className={`modal-source-badge ${pred.outcome === 1 ? "modal-source-badge--hit" : "modal-source-badge--miss"}`}>
                    {pred.outcome === 1 ? "Hit" : "Miss"}
                  </span>
                )}
              </>
            )}
          </div>
          <button type="button" className="modal-close tooltip-below" onClick={onClose} aria-label="Close" data-tooltip="Close">×</button>
        </div>
        {!loading && !error && pred && (
          <p className="modal-header-strip" aria-hidden="true">
            {strikeVal != null && `$${strikeVal.toFixed(2)}`}
            {recommendationLabel && ` ${recommendationLabel}`}
            {latestConfidence != null && ` · ${latestConfidence.toFixed(0)}%`}
            {pred.end_date && ` · ${formatEndsIn(pred.end_date)}`}
          </p>
        )}
        {loading && <p className="modal-body-loading">Loading…</p>}
        {!loading && !error && (
          <>
            <div className="modal-tabs" role="tablist">
              {tabs.map(({ id, label }) => (
                <button
                  key={id}
                  type="button"
                  role="tab"
                  aria-selected={activeTab === id}
                  className={`modal-tab ${activeTab === id ? "modal-tab--active" : ""}`}
                  onClick={() => setActiveTab(id)}
                >
                  {label}
                </button>
              ))}
            </div>
            <div className="modal-body">
              {activeTab === "chart" && (
                <>
                  <h3 style={{ marginTop: 0 }}>
                    Chart{" "}
                    <span className="text-muted" title="Price, strike, and confidence since prediction start." data-tooltip="Price, strike, and confidence since prediction start.">
                      (price, strike, confidence)
                    </span>
                  </h3>
                  <p className="modal-section-desc">Price (close), suggested strike, and confidence over time. Toggle via legend.</p>
                  {confidenceTrendText && <p className="modal-section-desc" style={{ marginBottom: "var(--space-sm)" }}>{confidenceTrendText}</p>}
                  {chartData.length > 0 ? (
                    <div className="chart-placeholder" style={{ minHeight: 220, display: "flex", flexDirection: "column" }}>
                      <ResponsiveContainer width="100%" height={220}>
                        <RechartsLineChart data={chartData} margin={{ top: 8, right: 8, left: 8, bottom: 8 }}>
                          <CartesianGrid strokeDasharray="3 3" stroke="var(--color-border)" />
                          <XAxis
                            dataKey="date"
                            tick={{ fontSize: 11 }}
                            tickFormatter={(v) => (v ? formatChartDate(String(v)) : "")}
                          />
                          <YAxis
                            yAxisId="price"
                            domain={["auto", "auto"]}
                            tick={{ fontSize: 11 }}
                            tickFormatter={(v) => (typeof v === "number" ? `$${v.toFixed(1)}` : String(v))}
                          />
                          <YAxis
                            yAxisId="confidence"
                            orientation="right"
                            domain={[0, 100]}
                            tick={{ fontSize: 11 }}
                            tickFormatter={(v) => `${v}%`}
                          />
                          <Tooltip
                            contentStyle={{ fontSize: "12px" }}
                            labelFormatter={(label) => `Date: ${label ? formatChartDate(String(label)) : ""}`}
                            formatter={(value: number | undefined, name?: string) => {
                              if (value == null) return ["—", name ?? ""]
                              if (name === "Price" || name === "Strike") return [`$${value.toFixed(2)}`, name]
                              return [`${value.toFixed(1)}%`, name]
                            }}
                          />
                          {showPrice && (
                              <Line
                                yAxisId="price"
                                type="monotone"
                                dataKey="close"
                                stroke="var(--chart-price)"
                                strokeWidth={2}
                                dot={false}
                                connectNulls
                                name="Price"
                              />
                            )}
                            {showStrike && (
                              <Line
                                yAxisId="price"
                                type="monotone"
                                dataKey="strike"
                                stroke="var(--chart-strike)"
                                strokeWidth={2}
                                dot={false}
                                connectNulls
                                name="Strike"
                              />
                            )}
                            {showConfidence && (
                              <Line
                                yAxisId="confidence"
                                type="monotone"
                                dataKey="confidence"
                                stroke="var(--chart-confidence)"
                                strokeWidth={2}
                                dot={false}
                                connectNulls
                                name="Confidence (%)"
                              />
                            )}
                        </RechartsLineChart>
                      </ResponsiveContainer>
                      <div style={{ display: "flex", gap: "var(--space-md)", flexWrap: "wrap", marginTop: "var(--space-sm)", paddingTop: "var(--space-sm)", borderTop: "1px solid var(--color-border)", justifyContent: "center" }}>
                        <label style={{ display: "flex", alignItems: "center", gap: "6px", cursor: "pointer", fontSize: 12, color: "var(--chart-price)" }}>
                          <input
                            type="checkbox"
                            checked={showPrice}
                            onChange={(e) => setShowPrice(e.target.checked)}
                            aria-label="Show price line"
                          />
                          <span style={{ width: 12, height: 2, background: "var(--chart-price)", flexShrink: 0 }} aria-hidden />
                          <span>Price</span>
                        </label>
                        <label style={{ display: "flex", alignItems: "center", gap: "6px", cursor: "pointer", fontSize: 12, color: "var(--chart-strike)" }}>
                          <input
                            type="checkbox"
                            checked={showStrike}
                            onChange={(e) => setShowStrike(e.target.checked)}
                            aria-label="Show strike line"
                          />
                          <span style={{ width: 12, height: 2, background: "var(--chart-strike)", flexShrink: 0 }} aria-hidden />
                          <span>Strike</span>
                        </label>
                        <label style={{ display: "flex", alignItems: "center", gap: "6px", cursor: "pointer", fontSize: 12, color: "var(--chart-confidence)" }}>
                          <input
                            type="checkbox"
                            checked={showConfidence}
                            onChange={(e) => setShowConfidence(e.target.checked)}
                            aria-label="Show confidence line"
                          />
                          <span style={{ width: 12, height: 2, background: "var(--chart-confidence)", flexShrink: 0 }} aria-hidden />
                          <span>Confidence</span>
                        </label>
                      </div>
                    </div>
                  ) : (
                    <p className="chart-placeholder empty-state-hint">
                      No data yet. Refresh or backfill to load prices; refresh to record strike and confidence over time.
                    </p>
                  )}
                </>
              )}
              {activeTab === "details" && pred && (
                <>
                  <h3 style={{ marginTop: 0 }}>Details</h3>
                  <p className="modal-section-desc">Summary matching the prediction card.</p>
                  <div className="modal-features-wrap">
                    <table className="modal-detail-table">
                      <tbody>
                        <tr><td>Symbol</td><td>{pred.symbol}</td></tr>
                        <tr><td>Source</td><td>{(pred.source || "manual") === "best_trade" ? "Best Trade" : "Manual"}</td></tr>
                        <tr><td>Created</td><td>{pred.created_at?.slice(0, 10) ?? "—"}</td></tr>
                        <tr><td>End date</td><td>{pred.end_date?.slice(0, 10) ?? "—"}</td></tr>
                        <tr><td>Horizon</td><td>{pred.horizon ?? "—"}</td></tr>
                        <tr><td>Days</td><td>{elapsed} elapsed · {remaining} remaining</td></tr>
                        <tr>
                          <td>Initial prediction</td>
                          <td>
                            {pred.suggested_strike != null ? `$${Number(pred.suggested_strike).toFixed(2)}` : "—"}{" "}
                            {(pred.recommendation === "call" || pred.recommendation === "put") ? pred.recommendation.toUpperCase() : ""}{" "}
                            {pred.confidence != null ? `${pred.confidence.toFixed(0)}%` : ""}
                          </td>
                        </tr>
                        {strikeVsCloseText && (
                          <tr><td colSpan={2}>{strikeVsCloseText}</td></tr>
                        )}
                      </tbody>
                    </table>
                  </div>
                </>
              )}
              {activeTab === "data" && (
                <>
                  <h3 style={{ marginTop: 0 }}>OHLC</h3>
                  <p className="modal-section-desc">
                    <span title="Open, High, Low, Close, and Volume for each trading day." data-tooltip="Open, High, Low, Close, and Volume for each trading day.">OHLC</span>{" "}
                    data for the prediction period.
                  </p>
                  {prices.length > 0 ? (
                    <div className="modal-features-wrap" style={{ maxHeight: 200 }}>
                      <table className="modal-detail-table">
                        <thead>
                          <tr>
                            <th>Date</th>
                            <th>Open</th>
                            <th>High</th>
                            <th>Low</th>
                            <th>Close</th>
                            <th>Volume</th>
                          </tr>
                        </thead>
                        <tbody>
                          {ohlcFiltered.map((r) => (
                            <tr key={r.date}>
                              <td>{r.date}</td>
                              <td>{r.open ?? "—"}</td>
                              <td>{r.high ?? "—"}</td>
                              <td>{r.low ?? "—"}</td>
                              <td>{r.close ?? "—"}</td>
                              <td>{r.volume ?? "—"}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  ) : (
                    <p className="modal-section-desc empty-state-hint">No OHLC cached for this symbol. Refresh or backfill to load data.</p>
                  )}
                  <h3 style={{ marginTop: "var(--space-lg)" }}>Features by date</h3>
                  <p className="modal-section-desc">Feature vector at prediction time and on each refresh day (for logging and backtest).</p>
                  {pred && featurePages.length > 0 && currentFeaturePage ? (
                    <>
                      {currentFeaturePage.features_json ? (
                        <>
                          <h4 className="modal-features-table-title">
                            {currentFeaturePage.label === "At prediction" ? `At prediction (${currentFeaturePage.date})` : currentFeaturePage.date}
                          </h4>
                          <FeaturesTable featuresJson={currentFeaturePage.features_json} />
                          {currentFeaturePage.feature_set_version && (
                            <p className="text-caption" style={{ marginTop: "var(--space-sm)" }}>Feature set version: {currentFeaturePage.feature_set_version}</p>
                          )}
                        </>
                      ) : (
                        <p className="text-caption">No features recorded for this date.</p>
                      )}
                      <div className="modal-features-version-dropdown">
                        <label htmlFor="modal-features-version-select" className="text-caption" style={{ marginRight: "var(--space-sm)" }}>Version</label>
                        <select
                          id="modal-features-version-select"
                          value={currentFeaturePage.date}
                          onChange={(e) => setSelectedFeatureDate(e.target.value)}
                          aria-label="Select feature set version"
                        >
                          {featurePages.map((p, i) => (
                            <option key={p.date} value={p.date}>{i + 1}</option>
                          ))}
                        </select>
                      </div>
                    </>
                  ) : pred && pred.features_json ? (
                    <>
                      <FeaturesTable featuresJson={pred.features_json} />
                      {pred.feature_set_version && <p className="text-caption" style={{ marginTop: "var(--space-sm)" }}>Feature set version: {pred.feature_set_version}</p>}
                    </>
                  ) : (
                    <p className="modal-section-desc empty-state-hint">No features recorded (prediction created before this was added).</p>
                  )}
                </>
              )}
              {activeTab === "resolution" && pred && pred.resolved_at != null && (
                <>
                  <h3 style={{ marginTop: 0 }}>Resolution detail</h3>
                  <p className="modal-section-desc">Strike, end close, and outcome for this prediction.</p>
                  <div className="modal-features-wrap">
                    <table className="modal-detail-table">
                      <tbody>
                        <tr><td>Strike</td><td>{pred.suggested_strike != null ? `$${Number(pred.suggested_strike).toFixed(2)}` : "—"}</td></tr>
                        <tr><td>End close</td><td>{pred.end_close != null ? `$${Number(pred.end_close).toFixed(2)}` : "—"}</td></tr>
                        <tr><td>Outcome</td><td>{pred.outcome === 1 ? "Hit" : "Miss"}</td></tr>
                      </tbody>
                    </table>
                  </div>
                </>
              )}
            </div>
          </>
        )}
      </div>
    </div>
  )
}
