/** Advanced (detail) modal: Price (prediction period + 120d), Confidence, OHLC, Features by date. Tabs: Price first; Features has Version dropdown and date as table title. */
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
import { getErrorMessage } from "./utils"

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
      <table className="modal-features-table">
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

type AdvancedTabId = "price" | "ohlc" | "confidence" | "strike" | "features" | "resolution"

interface ModalAdvancedProps {
  predictionId: number
  symbol: string
  onClose: () => void
  onNotify: (type: ToastType, text: string) => void
}

const BASE_TABS: { id: AdvancedTabId; label: string }[] = [
  { id: "price", label: "Price" },
  { id: "confidence", label: "Confidence" },
  { id: "strike", label: "Strike" },
  { id: "ohlc", label: "OHLC" },
  { id: "features", label: "Features" },
]

export function ModalAdvanced({ predictionId, symbol, onClose, onNotify }: ModalAdvancedProps) {
  const [pred, setPred] = useState<Prediction | null>(null)
  const [snapshots, setSnapshots] = useState<SnapshotDay[]>([])
  const [prices, setPrices] = useState<PriceRow[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [activeTab, setActiveTab] = useState<AdvancedTabId>("price")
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
  const priceChartData120 =
    prices.length > 0
      ? prices
          .slice(-120)
          .map((r) => ({
            date: r.date,
            close: r.close != null ? Number(r.close) : null,
          }))
          .filter((d) => d.close != null) as { date: string; close: number }[]
      : []
  const confidenceChartData = snapshots.map((s) => ({
    day: s.day,
    confidence: s.avg_confidence,
  }))

  // Strike over time: days that have suggested_strike from snapshots
  const strikeChartData = snapshots
    .filter((s) => s.suggested_strike != null)
    .map((s) => ({
      day: s.day,
      strike: Number(s.suggested_strike),
      confidence: s.avg_confidence,
    }))

  const tabs =
    pred?.resolved_at != null
      ? [...BASE_TABS, { id: "resolution" as AdvancedTabId, label: "Resolution" }]
      : BASE_TABS

  // Features tab: pages = at prediction + snapshot days that have features (date as key)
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
      <div className="modal" onClick={(e) => e.stopPropagation()} style={{ minWidth: "500px", maxWidth: "90vw", zIndex: 10000 }}>
        <div className="modal-header">
          <div className="modal-header-left">
            <h2 className="modal-title">{symbol}</h2>
            {!loading && !error && pred && (
              <span className={`modal-source-badge modal-source-badge--${(pred.source || "manual") === "best_trade" ? "best-trade" : "manual"}`}>
                {(pred.source || "manual") === "best_trade" ? "Best Trade" : "Manual"}
              </span>
            )}
          </div>
          <button type="button" className="modal-close tooltip-below" onClick={onClose} aria-label="Close" data-tooltip="Close">×</button>
        </div>
        {loading && <p>Loading…</p>}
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
              {activeTab === "price" && (
                <>
                  {prices.length > 0 ? (
                    <>
                      <h3 style={{ marginTop: 0 }}>Price (prediction period)</h3>
                      <p className="modal-section-desc">Daily close price over the prediction window.</p>
                      <div className="chart-placeholder" style={{ minHeight: 220 }}>
                        <ResponsiveContainer width="100%" height={220}>
                          <RechartsLineChart data={priceChartData} margin={{ top: 8, right: 8, left: 8, bottom: 8 }}>
                            <CartesianGrid strokeDasharray="3 3" stroke="#e2e6ea" />
                            <XAxis
                              dataKey="date"
                              tick={{ fontSize: 11 }}
                              tickFormatter={(v) => (v ? String(v).slice(0, 10) : "")}
                            />
                            <YAxis
                              domain={["auto", "auto"]}
                              tick={{ fontSize: 11 }}
                              tickFormatter={(v) => (typeof v === "number" ? v.toFixed(1) : String(v))}
                            />
                            <Tooltip
                              contentStyle={{ fontSize: "12px" }}
                              labelFormatter={(label) => `Date: ${label}`}
                              formatter={(value: number) => [`Close: $${value.toFixed(2)}`, "Close"]}
                            />
                            <Line type="monotone" dataKey="close" stroke="#1e3a5f" strokeWidth={2} dot={false} name="Close" />
                          </RechartsLineChart>
                        </ResponsiveContainer>
                      </div>
                      <h3 style={{ marginTop: "var(--space-lg)" }}>Price (last 120 days)</h3>
                      <p className="modal-section-desc">Daily close for broader context.</p>
                      <div className="chart-placeholder" style={{ minHeight: 220 }}>
                        <ResponsiveContainer width="100%" height={220}>
                          <RechartsLineChart data={priceChartData120} margin={{ top: 8, right: 8, left: 8, bottom: 8 }}>
                            <CartesianGrid strokeDasharray="3 3" stroke="#e2e6ea" />
                            <XAxis
                              dataKey="date"
                              tick={{ fontSize: 11 }}
                              tickFormatter={(v) => (v ? String(v).slice(0, 10) : "")}
                            />
                            <YAxis
                              domain={["auto", "auto"]}
                              tick={{ fontSize: 11 }}
                              tickFormatter={(v) => (typeof v === "number" ? v.toFixed(1) : String(v))}
                            />
                            <Tooltip
                              contentStyle={{ fontSize: "12px" }}
                              labelFormatter={(label) => `Date: ${label}`}
                              formatter={(value: number) => [`Close: $${value.toFixed(2)}`, "Close"]}
                            />
                            <Line type="monotone" dataKey="close" stroke="#1e3a5f" strokeWidth={2} dot={false} name="Close" />
                          </RechartsLineChart>
                        </ResponsiveContainer>
                      </div>
                    </>
                  ) : (
                    <p className="chart-placeholder">No cached data for this symbol.</p>
                  )}
                </>
              )}
              {activeTab === "ohlc" && (
                <>
                  <h3 style={{ marginTop: 0 }}>OHLC data</h3>
                  <p className="modal-section-desc">Open, high, low, close, and volume for each trading day in the prediction period.</p>
                  {prices.length > 0 ? (
                    <div style={{ maxHeight: 360, overflow: "auto" }}>
                      <table style={{ width: "100%", fontSize: "0.85em" }}>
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
                    <p className="chart-placeholder">No cached data for this symbol.</p>
                  )}
                </>
              )}
              {activeTab === "confidence" && (
                <>
                  {snapshots.length > 0 ? (
                    <>
                      <h3 style={{ marginTop: 0 }}>Updated prediction over time</h3>
                      <p className="modal-section-desc">Average confidence per day as the model recalculates.</p>
                      <div className="chart-placeholder" style={{ minHeight: 220 }}>
                        <ResponsiveContainer width="100%" height={220}>
                          <RechartsLineChart data={confidenceChartData} margin={{ top: 8, right: 8, left: 8, bottom: 8 }}>
                            <CartesianGrid strokeDasharray="3 3" stroke="#e2e6ea" />
                            <XAxis dataKey="day" tick={{ fontSize: 11 }} tickFormatter={(v) => (v ? String(v).slice(0, 10) : "")} />
                            <YAxis
                              domain={[0, 100]}
                              tick={{ fontSize: 11 }}
                              tickFormatter={(v) => `${v}%`}
                            />
                            <Tooltip
                              contentStyle={{ fontSize: "12px" }}
                              labelFormatter={(label) => `Day: ${label}`}
                              formatter={(value: number) => [`${value.toFixed(1)}%`, "Confidence"]}
                            />
                            <Line type="monotone" dataKey="confidence" stroke="#2d7a3e" strokeWidth={2} dot={false} name="Confidence" />
                          </RechartsLineChart>
                        </ResponsiveContainer>
                      </div>
                    </>
                  ) : (
                    <p className="text-muted">No history yet. Refresh or load the page to record confidence over time.</p>
                  )}
                </>
              )}
              {activeTab === "strike" && (
                <>
                  {strikeChartData.length > 0 ? (
                    <>
                      <h3 style={{ marginTop: 0 }}>Strike over time</h3>
                      <p className="modal-section-desc">Suggested strike and confidence per day as the model recalculates.</p>
                      <div className="chart-placeholder" style={{ minHeight: 220 }}>
                        <ResponsiveContainer width="100%" height={220}>
                          <RechartsLineChart data={strikeChartData} margin={{ top: 8, right: 8, left: 8, bottom: 8 }}>
                            <CartesianGrid strokeDasharray="3 3" stroke="#e2e6ea" />
                            <XAxis dataKey="day" tick={{ fontSize: 11 }} tickFormatter={(v) => (v ? String(v).slice(0, 10) : "")} />
                            <YAxis
                              yAxisId="strike"
                              domain={["auto", "auto"]}
                              tick={{ fontSize: 11 }}
                              tickFormatter={(v) => (typeof v === "number" ? `$${v.toFixed(1)}` : String(v))}
                            />
                            <YAxis yAxisId="confidence" orientation="right" domain={[0, 100]} tick={{ fontSize: 11 }} tickFormatter={(v) => `${v}%`} />
                            <Tooltip
                              contentStyle={{ fontSize: "12px" }}
                              labelFormatter={(label) => `Day: ${label}`}
                              formatter={(value: number, name: string) =>
                                name === "Strike" ? [`$${value.toFixed(2)}`, "Strike"] : [`${value.toFixed(1)}%`, "Confidence"]
                              }
                            />
                            <Line yAxisId="strike" type="monotone" dataKey="strike" stroke="#1e3a5f" strokeWidth={2} dot={false} name="Strike" />
                            <Line yAxisId="confidence" type="monotone" dataKey="confidence" stroke="#2d7a3e" strokeWidth={2} dot={false} name="Confidence" />
                          </RechartsLineChart>
                        </ResponsiveContainer>
                      </div>
                    </>
                  ) : (
                    <p className="text-muted">No strike history yet. Refresh or load the page to record strike over time.</p>
                  )}
                </>
              )}
              {activeTab === "features" && pred && (
                <>
                  <h3 style={{ marginTop: 0 }}>Features by date</h3>
                  <p className="modal-section-desc">Feature vector at prediction time and on each refresh day (for logging and backtest).</p>
                  {featurePages.length > 0 && currentFeaturePage && (
                    <>
                      {currentFeaturePage.features_json ? (
                        <>
                          <h4 className="modal-features-table-title">
                            {currentFeaturePage.label === "At prediction"
                              ? `At prediction (${currentFeaturePage.date})`
                              : currentFeaturePage.date}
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
                            <option key={p.date} value={p.date}>
                              {i + 1}
                            </option>
                          ))}
                        </select>
                      </div>
                    </>
                  )}
                  {featurePages.length === 0 && (
                    <>
                      {pred.features_json ? (
                        <>
                          <FeaturesTable featuresJson={pred.features_json} />
                          {pred.feature_set_version && <p className="text-caption" style={{ marginTop: "var(--space-sm)" }}>Feature set version: {pred.feature_set_version}</p>}
                        </>
                      ) : (
                        <p className="text-caption">Not recorded (prediction created before this was added).</p>
                      )}
                    </>
                  )}
                </>
              )}
              {activeTab === "features" && !pred && <p className="text-muted">No prediction data.</p>}
              {activeTab === "resolution" && pred && pred.resolved_at != null && (
                <>
                  <h3 style={{ marginTop: 0 }}>Resolution detail</h3>
                  <p className="modal-section-desc">Strike, end close, and outcome for this prediction.</p>
                  <div className="modal-features-wrap">
                    <table className="modal-features-table">
                      <tbody>
                        <tr>
                          <td>Strike</td>
                          <td>{pred.suggested_strike != null ? `$${Number(pred.suggested_strike).toFixed(2)}` : "—"}</td>
                        </tr>
                        <tr>
                          <td>End close</td>
                          <td>{pred.end_close != null ? `$${Number(pred.end_close).toFixed(2)}` : "—"}</td>
                        </tr>
                        <tr>
                          <td>Outcome</td>
                          <td>{pred.outcome === 1 ? "Hit" : "Miss"}</td>
                        </tr>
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
