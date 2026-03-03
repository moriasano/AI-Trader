/** Analytics modal: metrics, distribution (by symbol/horizon, confidence), accuracy tables. Load errors via onNotify. */
import { useEffect, useMemo, useState } from "react"
import { getAnalytics } from "./api"
import type { Analytics } from "./types"
import type { ToastType } from "./Toast"
import { getErrorMessage } from "./utils"

/** Bucket confidences (0–100) into deciles for display. Returns e.g. [["0–10%", 3], ["10–20%", 1], ...]. */
function bucketConfidences(confidences: number[]): [string, number][] {
  const buckets: number[] = Array(10).fill(0)
  for (const c of confidences) {
    const i = Math.min(9, Math.max(0, Math.floor(c / 10)))
    buckets[i] += 1
  }
  const labels = ["0–10%", "10–20%", "20–30%", "30–40%", "40–50%", "50–60%", "60–70%", "70–80%", "80–90%", "90–100%"]
  return labels.map((label, i) => [label, buckets[i]] as [string, number]).filter(([, n]) => n > 0)
}

interface ModalAnalyticsProps {
  /** When "best_trade", show only Best Trade metrics. When "all", show Best Trade + All predictions (default). */
  scope?: "all" | "best_trade"
  onClose: () => void
  onNotify: (type: ToastType, text: string) => void
}

export function ModalAnalytics({ scope = "all", onClose, onNotify }: ModalAnalyticsProps) {
  const [data, setData] = useState<Analytics | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    getAnalytics()
      .then(setData)
      .catch((e) => {
        const msg = getErrorMessage(e, "Failed to load analytics")
        setError(msg)
        onNotify("error", msg)
      })
      .finally(() => setLoading(false))
  }, [onNotify])

  const confidenceBuckets = useMemo(
    () => (data?.confidences?.length ? bucketConfidences(data.confidences) : []),
    [data?.confidences]
  )
  const hasPredictions = data && data.active_count + data.archived_count > 0

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()} style={{ minWidth: "400px", maxWidth: "90vw" }}>
        <div className="modal-header">
          <h2 className="modal-title">Analytics</h2>
          <button type="button" className="modal-close tooltip-below" onClick={onClose} aria-label="Close" data-tooltip="Close">×</button>
        </div>
        {loading && <p>Loading…</p>}
        {!loading && data && !error && (
          <>
            {scope === "best_trade" ? (
              /* Best Trade tab: show only Best Trade (all suggestions from log) metrics and breakdown */
              <>
                <h3 className="analytics-subheader">Best Trade (all suggestions)</h3>
                {data.accuracy_best_trade_log ? (
                  <>
                    <div className="analytics-grid" style={{ marginBottom: "1rem" }}>
                      <div className="analytics-metric">
                        <div className="value">
                          {data.accuracy_best_trade_log.total_resolved > 0
                            ? `${data.accuracy_best_trade_log.accuracy_pct}%`
                            : "—"}
                        </div>
                        <div className="label">Accuracy</div>
                        <div className="label text-caption-sm">
                          {data.accuracy_best_trade_log.total_resolved > 0
                            ? `${data.accuracy_best_trade_log.correct}/${data.accuracy_best_trade_log.total_resolved} resolved`
                            : "—"}
                        </div>
                      </div>
                    </div>
                    {data.accuracy_best_trade_log.total_resolved > 0 && (
                      <>
                        {Object.keys(data.accuracy_best_trade_log.by_symbol || {}).length > 0 && (
                          <>
                            <p className="analytics-caption">By symbol</p>
                            <table className="analytics-table">
                              <thead>
                                <tr>
                                  <th>Symbol</th>
                                  <th>Correct</th>
                                  <th>Total</th>
                                  <th>Accuracy %</th>
                                </tr>
                              </thead>
                              <tbody>
                                {Object.entries(data.accuracy_best_trade_log.by_symbol).map(([sym, v]) => (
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
                        {Object.keys(data.accuracy_best_trade_log.by_horizon || {}).length > 0 && (
                          <>
                            <p className="analytics-caption">By horizon</p>
                            <table className="analytics-table">
                              <thead>
                                <tr>
                                  <th>Horizon</th>
                                  <th>Correct</th>
                                  <th>Total</th>
                                  <th>Accuracy %</th>
                                </tr>
                              </thead>
                              <tbody>
                                {Object.entries(data.accuracy_best_trade_log.by_horizon).map(([h, v]) => (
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
                    <p className="text-caption text-muted" style={{ marginTop: "var(--space-sm)" }}>
                      All suggestions from Get Best (whether you tracked them or not). Open Analytics from the Predictions tab to see all predictions.
                    </p>
                  </>
                ) : (
                  <p className="text-muted">No Best Trade accuracy data yet. Click Get Best to record suggestions; resolved ones will appear here.</p>
                )}
              </>
            ) : (
              /* Predictions tab: show Best Trade summary + All predictions */
              <>
                {data.accuracy_best_trade && (
                  <>
                    <h3 className="analytics-subheader">Best Trade only</h3>
                    <div className="analytics-grid" style={{ marginBottom: "1rem" }}>
                      <div className="analytics-metric">
                        <div className="value">
                          {data.accuracy_best_trade.total_resolved > 0
                            ? `${data.accuracy_best_trade.accuracy_pct}%`
                            : "—"}
                        </div>
                        <div className="label">Accuracy (Best Trade)</div>
                        <div className="label text-caption-sm">
                          {data.accuracy_best_trade.total_resolved > 0
                            ? `${data.accuracy_best_trade.correct}/${data.accuracy_best_trade.total_resolved} resolved`
                            : "—"}
                        </div>
                      </div>
                    </div>
                  </>
                )}

                <h3 className="analytics-subheader">All predictions</h3>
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
                    <div className="label text-caption-sm">
                      {data.accuracy.total_resolved > 0
                        ? `${data.accuracy.correct}/${data.accuracy.total_resolved}`
                        : "Resolve past-due to see"}
                    </div>
                  </div>
                  {data.accuracy_strike && (
                    <div className="analytics-metric">
                      <div className="value">
                        {data.accuracy_strike.total_resolved > 0
                          ? `${data.accuracy_strike.accuracy_pct}%`
                          : "—"}
                      </div>
                      <div className="label">Strike hit %</div>
                      <div className="label text-caption-sm">
                        {data.accuracy_strike.total_resolved > 0
                          ? `${data.accuracy_strike.correct}/${data.accuracy_strike.total_resolved} with strike`
                          : "Resolved predictions with strike"}
                      </div>
                    </div>
                  )}
                </div>

                <p className="text-caption text-muted" style={{ marginTop: "var(--space-sm)" }}>
                  Accuracy is used as a model input so suggestions can improve over time (Phase D).
                </p>

                {!hasPredictions && (
                  <p className="text-muted" style={{ marginTop: "var(--space-md)" }}>No predictions yet. Create some to see analytics.</p>
                )}

                {hasPredictions && (
                  <>
                    <h3 className="analytics-subheader">Distribution</h3>
                {Object.keys(data.by_symbol || {}).length > 0 && (
                  <>
                    <p className="analytics-caption">By symbol</p>
                    <table className="analytics-table">
                      <thead>
                        <tr>
                          <th>Symbol</th>
                          <th>Predictions</th>
                        </tr>
                      </thead>
                      <tbody>
                        {Object.entries(data.by_symbol)
                          .sort(([, a], [, b]) => b - a)
                          .map(([sym, count]) => (
                            <tr key={sym}>
                              <td>{sym}</td>
                              <td>{count}</td>
                            </tr>
                          ))}
                      </tbody>
                    </table>
                  </>
                )}
                {Object.keys(data.by_horizon || {}).length > 0 && (
                  <>
                    <p className="analytics-caption">By horizon</p>
                    <table className="analytics-table">
                      <thead>
                        <tr>
                          <th>Horizon</th>
                          <th>Predictions</th>
                        </tr>
                      </thead>
                      <tbody>
                        {Object.entries(data.by_horizon)
                          .sort(([a], [b]) => a.localeCompare(b))
                          .map(([h, count]) => (
                            <tr key={h}>
                              <td>{h}</td>
                              <td>{count}</td>
                            </tr>
                          ))}
                      </tbody>
                    </table>
                  </>
                )}
                {confidenceBuckets.length > 0 && (
                  <>
                    <p className="analytics-caption">Initial confidence %</p>
                    <table className="analytics-table">
                      <thead>
                        <tr>
                          <th>Confidence</th>
                          <th>Count</th>
                        </tr>
                      </thead>
                      <tbody>
                        {confidenceBuckets.map(([label, count]) => (
                          <tr key={label}>
                            <td>{label}</td>
                            <td>{count}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </>
                )}

                <h3 className="analytics-subheader">Accuracy</h3>
                {data.accuracy.total_resolved > 0 ? (
                  <>
                    <p style={{ marginBottom: "0.75rem" }}>
                      Overall: <strong>{data.accuracy.accuracy_pct}%</strong> correct ({data.accuracy.correct} of {data.accuracy.total_resolved} resolved).
                    </p>
                    {Object.keys(data.accuracy.by_symbol || {}).length > 0 && (
                      <>
                        <p className="analytics-caption">By symbol</p>
                        <table className="analytics-table">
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
                        <p className="analytics-caption">By horizon</p>
                        <table className="analytics-table">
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
                ) : (
                  <p className="text-muted">
                    Predictions past their end date are resolved automatically on load or Refresh. Accuracy will appear here once you have resolved predictions.
                  </p>
                )}
              </>
            )}</> )}

            <p className="analytics-footer-note">This data is not yet used by model training.</p>
          </>
        )}
      </div>
    </div>
  )
}
