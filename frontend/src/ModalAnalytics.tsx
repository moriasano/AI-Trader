import { useEffect, useState } from "react"
import { getAnalytics } from "./api"
import type { Analytics } from "./types"

interface ModalAnalyticsProps {
  onClose: () => void
}

export function ModalAnalytics({ onClose }: ModalAnalyticsProps) {
  const [data, setData] = useState<Analytics | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    getAnalytics()
      .then(setData)
      .catch((e) => setError(e instanceof Error ? e.message : "Failed to load"))
      .finally(() => setLoading(false))
  }, [])

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()} style={{ minWidth: "400px" }}>
        <h2 className="modal-title">Analytics</h2>
        <button type="button" className="modal-close" onClick={onClose}>Close</button>
        {loading && <p>Loading…</p>}
        {error && <p className="error">{error}</p>}
        {!loading && data && (
          <>
            <div className="analytics-grid">
              <div className="analytics-metric">
                <div className="value">{data.active_count}</div>
                <div className="label">Active predictions</div>
              </div>
              <div className="analytics-metric">
                <div className="value">{data.archived_count}</div>
                <div className="label">Archived</div>
              </div>
              <div className="analytics-metric">
                <div className="value">
                  {data.accuracy.total_resolved > 0
                    ? `${data.accuracy.accuracy_pct}%`
                    : "—"}
                </div>
                <div className="label">Accuracy (resolved)</div>
                <div className="label" style={{ fontSize: "0.8em" }}>
                  {data.accuracy.total_resolved > 0
                    ? `${data.accuracy.correct}/${data.accuracy.total_resolved}`
                    : "Resolve past-due to see"}
                </div>
              </div>
            </div>
            {data.accuracy.total_resolved > 0 && (
              <>
                {Object.keys(data.accuracy.by_symbol || {}).length > 0 && (
                  <>
                    <h3 style={{ marginTop: "1rem" }}>By symbol</h3>
                    <table style={{ width: "100%", fontSize: "0.9em" }}>
                      <thead>
                        <tr>
                          <th>Symbol</th>
                          <th>Correct</th>
                          <th>Total</th>
                          <th>Accuracy %</th>
                        </tr>
                      </thead>
                      <tbody>
                        {Object.entries(data.accuracy.by_symbol).map(([sym, v]) => (
                          <tr key={sym}>
                            <td>{sym}</td>
                            <td>{v.correct}</td>
                            <td>{v.total}</td>
                            <td>{v.pct}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </>
                )}
                {Object.keys(data.accuracy.by_horizon || {}).length > 0 && (
                  <>
                    <h3 style={{ marginTop: "1rem" }}>By horizon</h3>
                    <table style={{ width: "100%", fontSize: "0.9em" }}>
                      <thead>
                        <tr>
                          <th>Horizon</th>
                          <th>Correct</th>
                          <th>Total</th>
                          <th>Accuracy %</th>
                        </tr>
                      </thead>
                      <tbody>
                        {Object.entries(data.accuracy.by_horizon).map(([h, v]) => (
                          <tr key={h}>
                            <td>{h}</td>
                            <td>{v.correct}</td>
                            <td>{v.total}</td>
                            <td>{v.pct}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </>
                )}
              </>
            )}
            <p style={{ fontSize: "0.85em", color: "#6c757d", marginTop: "1rem" }}>This data is not yet used by model training.</p>
          </>
        )}
      </div>
    </div>
  )
}
