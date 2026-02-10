import { useEffect, useState } from "react"
import { getPrediction, getPredictionSnapshots, getPrices } from "./api"
import type { Prediction, PriceRow, SnapshotDay } from "./types"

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

interface ModalAdvancedProps {
  predictionId: number
  symbol: string
  onClose: () => void
}

export function ModalAdvanced({ predictionId, symbol, onClose }: ModalAdvancedProps) {
  const [pred, setPred] = useState<Prediction | null>(null)
  const [snapshots, setSnapshots] = useState<SnapshotDay[]>([])
  const [prices, setPrices] = useState<PriceRow[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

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
      .catch((e) => !cancelled && setError(e instanceof Error ? e.message : "Failed to load"))
      .finally(() => !cancelled && setLoading(false))
    return () => { cancelled = true }
  }, [predictionId, symbol])

  const chartData = prices.length
    ? prices.slice(-120).map((r) => ({ date: r.date, close: r.close != null ? Number(r.close) : null })).filter((d) => d.close != null)
    : []
  const maxClose = chartData.length ? Math.max(...chartData.map((x) => x.close ?? 0)) : 0

  return (
    <div className="modal-overlay" onClick={onClose} role="dialog" aria-modal="true" style={{ zIndex: 9999 }}>
      <div className="modal" onClick={(e) => e.stopPropagation()} style={{ minWidth: "500px", maxWidth: "90vw", zIndex: 10000 }}>
        <h2 className="modal-title">{symbol}</h2>
        <button type="button" className="modal-close" onClick={onClose}>Close</button>
        {loading && <p>Loading…</p>}
        {error && <p className="error">{error}</p>}
        {!loading && !error && (
          <>
            {prices.length > 0 && (
              <>
                <h3 style={{ marginTop: "1rem" }}>Price (last 120 days)</h3>
                <div className="chart-placeholder">
                  <div style={{ display: "flex", flexWrap: "wrap", gap: "4px", alignItems: "flex-end", height: 160 }}>
                    {chartData.slice(-60).map((d) => (
                      <div
                        key={d.date}
                        title={`${d.date}: ${d.close}`}
                        style={{
                          width: "4px",
                          minHeight: "4px",
                          background: "#0d6efd",
                          height: `${maxClose > 0 && d.close != null ? Math.max(2, (d.close / maxClose) * 120) : 2}px`,
                        }}
                      />
                    ))}
                  </div>
                  <small>Close price (simplified bar chart)</small>
                </div>
                <details>
                  <summary>OHLC data</summary>
                  <table style={{ width: "100%", fontSize: "0.85em", marginTop: "0.5rem" }}>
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
                </details>
              </>
            )}
            {prices.length === 0 && <p className="chart-placeholder">No cached data for this symbol.</p>}
            {snapshots.length > 0 && (
              <>
                <h3 style={{ marginTop: "1rem" }}>Updated prediction over time</h3>
                <p style={{ fontSize: "0.9em", color: "#6c757d" }}>Average confidence per day.</p>
                <div className="chart-placeholder">
                  <div style={{ display: "flex", flexWrap: "wrap", gap: "2px", alignItems: "flex-end", height: 120 }}>
                    {snapshots.map((s) => (
                      <div
                        key={s.day}
                        title={`${s.day}: ${s.avg_confidence.toFixed(1)}%`}
                        style={{
                          width: "6px",
                          minHeight: "2px",
                          background: "#198754",
                          height: `${Math.min(100, s.avg_confidence)}px`,
                        }}
                      />
                    ))}
                  </div>
                </div>
              </>
            )}
            {snapshots.length === 0 && pred && <p style={{ fontSize: "0.9em", color: "#6c757d" }}>No history yet. Refresh or load the page to record confidence over time.</p>}
            {pred && (
              <>
                <h3 style={{ marginTop: "1rem" }}>Features at prediction time</h3>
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
          </>
        )}
      </div>
    </div>
  )
}
