/** Best Trade full log modal: paginated list of all suggestions, exclude/include from training. */
import { useCallback, useEffect, useState } from "react"
import { getBestTradeLog, setLogEntryExcluded } from "./api"
import type { BestTradeLogRow } from "./types"
import type { ToastType } from "./Toast"
import { getErrorMessage } from "./utils"

const PAGE_SIZE = 20

interface ModalBestTradeLogProps {
  onClose: () => void
  onNotify: (type: ToastType, text: string) => void
  onDashboardRefetch: () => void
}

function formatDate(s: string | null | undefined): string {
  if (!s) return "—"
  const d = s.slice(0, 10)
  return d || "—"
}

function resolveLabel(row: BestTradeLogRow): string {
  if (row.resolved_at == null || row.outcome == null) return "Pending"
  return row.outcome === 1 ? "Correct" : "Wrong"
}

export function ModalBestTradeLog({ onClose, onNotify, onDashboardRefetch }: ModalBestTradeLogProps) {
  const [rows, setRows] = useState<BestTradeLogRow[]>([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(0)
  const [loading, setLoading] = useState(true)
  const [togglingId, setTogglingId] = useState<number | null>(null)

  const fetchPage = useCallback(
    async (offset: number) => {
      setLoading(true)
      try {
        const res = await getBestTradeLog(PAGE_SIZE, offset, true)
        setRows(res.rows)
        setTotal(res.total)
      } catch (e) {
        onNotify("error", getErrorMessage(e, "Failed to load log"))
      } finally {
        setLoading(false)
      }
    },
    [onNotify]
  )

  useEffect(() => {
    fetchPage(page * PAGE_SIZE)
  }, [page, fetchPage])

  async function handleToggleExcluded(row: BestTradeLogRow) {
    const nextExcluded = row.excluded_from_training !== 1
    setTogglingId(row.id)
    try {
      await setLogEntryExcluded(row.id, nextExcluded)
      await fetchPage(page * PAGE_SIZE)
      onDashboardRefetch()
      onNotify("success", nextExcluded ? "Excluded from training" : "Included in training")
    } catch (e) {
      onNotify("error", getErrorMessage(e, "Failed to update"))
    } finally {
      setTogglingId(null)
    }
  }

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE))
  const hasPrev = page > 0
  const hasNext = page < totalPages - 1

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()} style={{ minWidth: "480px", maxWidth: "95vw" }}>
        <div className="modal-header">
          <h2 className="modal-title">Best Trade log</h2>
          <button type="button" className="modal-close tooltip-below" onClick={onClose} aria-label="Close" data-tooltip="Close">
            ×
          </button>
        </div>
        {loading && <p>Loading…</p>}
        {!loading && (
          <>
            <p className="text-caption" style={{ marginBottom: "0.75rem" }}>
              All suggestions from Get Best. Excluded rows are not used for training or Performance metrics.
            </p>
            {rows.length === 0 ? (
              <p className="text-muted">No log entries yet. Run Get Best to record suggestions.</p>
            ) : (
              <>
                <div className="best-trade-log-table-wrap" style={{ overflowX: "auto", marginBottom: "0.75rem" }}>
                  <table className="best-trade-log-table" aria-label="Best Trade log">
                    <thead>
                      <tr>
                        <th>Symbol</th>
                        <th>Horizon</th>
                        <th>Direction</th>
                        <th>Confidence</th>
                        <th>Created</th>
                        <th>End date</th>
                        <th>Result</th>
                        <th>Training</th>
                        <th scope="col"><span className="visually-hidden">Action</span></th>
                      </tr>
                    </thead>
                    <tbody>
                      {rows.map((row) => (
                        <tr key={row.id}>
                          <td>{row.symbol}</td>
                          <td>{row.horizon}</td>
                          <td>{(row.recommendation || "").toUpperCase()}</td>
                          <td>{row.confidence != null ? `${row.confidence}%` : "—"}</td>
                          <td>{formatDate(row.created_at)}</td>
                          <td>{formatDate(row.end_date)}</td>
                          <td>{resolveLabel(row)}</td>
                          <td>{row.excluded_from_training === 1 ? <span className="badge badge-muted">Excluded</span> : "Included"}</td>
                          <td>
                            <button
                              type="button"
                              className="button-sm"
                              disabled={togglingId === row.id}
                              onClick={() => handleToggleExcluded(row)}
                            >
                              {togglingId === row.id ? "…" : row.excluded_from_training === 1 ? "Include in training" : "Exclude from training"}
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <div className="best-trade-log-pagination" style={{ display: "flex", alignItems: "center", gap: "0.5rem", flexWrap: "wrap" }}>
                  <span className="text-caption">
                    {total} total · page {page + 1} of {totalPages}
                  </span>
                  <button type="button" className="button-sm" disabled={!hasPrev} onClick={() => setPage((p) => p - 1)}>
                    Previous
                  </button>
                  <button type="button" className="button-sm" disabled={!hasNext} onClick={() => setPage((p) => p + 1)}>
                    Next
                  </button>
                </div>
              </>
            )}
          </>
        )}
      </div>
    </div>
  )
}
