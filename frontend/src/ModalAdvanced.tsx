/** Advanced (detail) modal: Recharts line charts (price, confidence), OHLC, features at prediction time. Tabs per section. */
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

function FeaturesTable({ featuresJson }: { featuresJson: string }) {
  let features: Record<string, unknown> = {}
  try {
    features = JSON.parse(featuresJson) as Record<string, unknown>
  } catch {
    return <p style={{ fontSize: "0.85em", color: "#6c757d" }}>Could not parse stored features.</p>
  }
  const entries = Object.entries(features)
  if (entries.length === 0) return <p style={{ fontSize: "0.85em", color: "#6c757d" }}>No features recorded.</p>
  return (
    <div style={{ maxHeight: 320, overflow: "auto" }}>
      <table style={{ width: "100%", fontSize: "0.85em", borderCollapse: "collapse" }}>
        <thead>
          <tr style={{ borderBottom: "1px solid #dee2e6" }}>
            <th style={{ textAlign: "left", padding: "4px 8px" }}>Feature</th>
            <th style={{ textAlign: "right", padding: "4px 8px" }}>Value</th>
          </tr>
        </thead>
        <tbody>
          {entries.map(([name, value]) => (
            <tr key={name} style={{ borderBottom: "1px solid #eee" }}>
              <td style={{ padding: "4px 8px" }}>{name}</td>
              <td style={{ padding: "4px 8px", textAlign: "right" }}>{String(value)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

type AdvancedTabId = "price" | "ohlc" | "confidence" | "features"

interface ModalAdvancedProps {
  predictionId: number
  symbol: string
  onClose: () => void
  onNotify: (type: ToastType, text: string) => void
}

const TABS: { id: AdvancedTabId; label: string }[] = [
  { id: "confidence", label: "Confidence" },
  { id: "price", label: "Price" },
  { id: "ohlc", label: "OHLC" },
  { id: "features", label: "Features" },
]

export function ModalAdvanced({ predictionId, symbol, onClose, onNotify }: ModalAdvancedProps) {
  const [pred, setPred] = useState<Prediction | null>(null)
  const [snapshots, setSnapshots] = useState<SnapshotDay[]>([])
  const [prices, setPrices] = useState<PriceRow[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [activeTab, setActiveTab] = useState<AdvancedTabId>("confidence")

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
          const msg = e instanceof Error ? e.message : "Failed to load detail"
          setError(msg)
          onNotify("error", msg)
        }
      })
      .finally(() => !cancelled && setLoading(false))
    return () => { cancelled = true }
  }, [predictionId, symbol])

  const priceChartData =
    prices.length > 0
      ? prices.slice(-120).map((r) => ({
          date: r.date,
          close: r.close != null ? Number(r.close) : null,
        })).filter((d) => d.close != null) as { date: string; close: number }[]
      : []
  const confidenceChartData = snapshots.map((s) => ({
    day: s.day,
    confidence: s.avg_confidence,
  }))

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
              {TABS.map(({ id, label }) => (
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
                      <h3 style={{ marginTop: 0 }}>Price (last 120 days)</h3>
                      <div className="chart-placeholder" style={{ minHeight: 220 }}>
                        <ResponsiveContainer width="100%" height={220}>
                          <RechartsLineChart data={priceChartData} margin={{ top: 8, right: 8, left: 8, bottom: 8 }}>
                            <CartesianGrid strokeDasharray="3 3" stroke="#dee2e6" />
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
                            <Line type="monotone" dataKey="close" stroke="#0d6efd" strokeWidth={2} dot={false} name="Close" />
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
                          {prices.slice(-60).reverse().map((r) => (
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
                      <p style={{ fontSize: "0.9em", color: "#6c757d" }}>Average confidence per day.</p>
                      <div className="chart-placeholder" style={{ minHeight: 220 }}>
                        <ResponsiveContainer width="100%" height={220}>
                          <RechartsLineChart data={confidenceChartData} margin={{ top: 8, right: 8, left: 8, bottom: 8 }}>
                            <CartesianGrid strokeDasharray="3 3" stroke="#dee2e6" />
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
                            <Line type="monotone" dataKey="confidence" stroke="#198754" strokeWidth={2} dot={false} name="Confidence" />
                          </RechartsLineChart>
                        </ResponsiveContainer>
                      </div>
                    </>
                  ) : (
                    <p style={{ fontSize: "0.9em", color: "#6c757d" }}>No history yet. Refresh or load the page to record confidence over time.</p>
                  )}
                </>
              )}
              {activeTab === "features" && pred && (
                <>
                  <h3 style={{ marginTop: 0 }}>Features at prediction time</h3>
                  {pred.features_json ? (
                    <>
                      <p style={{ fontSize: "0.85em", color: "#6c757d", marginBottom: "0.5rem" }}>Feature vector stored when this prediction was created (for logging and backtest).</p>
                      <FeaturesTable featuresJson={pred.features_json} />
                    </>
                  ) : (
                    <p style={{ fontSize: "0.85em", color: "#6c757d" }}>Not recorded (prediction created before this was added).</p>
                  )}
                  {pred.feature_set_version && <p style={{ fontSize: "0.85em", color: "#6c757d", marginTop: "0.5rem" }}>Feature set version: {pred.feature_set_version}</p>}
                </>
              )}
              {activeTab === "features" && !pred && <p style={{ fontSize: "0.9em", color: "#6c757d" }}>No prediction data.</p>}
            </div>
          </>
        )}
      </div>
    </div>
  )
}
