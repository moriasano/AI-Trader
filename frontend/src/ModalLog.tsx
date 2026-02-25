/** Log modal: archived predictions, paginated; Restore and Delete. Sort/filter aligned with Best Trade log: Sort by Ticker, Days left, Timeframe, Confidence, Date; Filter by Ticker (dropdown), Direction. */
import { useCallback, useEffect, useState } from "react"
import { getArchived, restoreArchived, deletePrediction, type ArchivedSortBy } from "./api"
import type { ArchivedPage, Prediction } from "./types"
import type { ToastType } from "./Toast"
import { getErrorMessage } from "./utils"

const PAGE_SIZE = 20

const SORT_LABELS: Record<ArchivedSortBy, string> = {
  ticker: "Ticker",
  days_left: "Days left",
  timeframe: "Timeframe",
  confidence: "Confidence",
  date: "Date",
}
type DirectionFilter = "all" | "call" | "put"
const DIRECTION_OPTIONS: { value: DirectionFilter; label: string }[] = [
  { value: "all", label: "All directions" },
  { value: "call", label: "CALL" },
  { value: "put", label: "PUT" },
]

function formatDateRange(created: string, end: string): string {
  if (!created || !end) return "—"
  try {
    const start = created.slice(0, 10)
    const e = end.slice(0, 10)
    const [sy, sm, sd] = start.split("-").map(Number)
    const [ey, em, ed] = e.split("-").map(Number)
    return `${sm}/${sd}/${String(sy).slice(-2)} to ${em}/${ed}/${String(ey).slice(-2)}`
  } catch {
    return `${created} to ${end}`
  }
}

interface ModalLogProps {
  onClose: () => void
  onRestored: () => void
  onNotify: (type: ToastType, text: string) => void
  /** Open Advanced (detail) modal for an archived prediction; typically closes Log and opens Advanced. */
  onOpenAdvanced?: (id: number, symbol: string) => void
}

export function ModalLog({ onClose, onRestored, onNotify, onOpenAdvanced }: ModalLogProps) {
  const [page, setPage] = useState(0)
  const [data, setData] = useState<ArchivedPage | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [deleteConfirmId, setDeleteConfirmId] = useState<number | null>(null)
  const [sortBy, setSortBy] = useState<ArchivedSortBy>("date")
  const [filterTicker, setFilterTicker] = useState("")
  const [filterDirection, setFilterDirection] = useState<DirectionFilter>("all")
  const [tickers, setTickers] = useState<string[]>([])

  const load = useCallback(() => {
    setLoading(true)
    getArchived(page, PAGE_SIZE, {
      ticker: filterTicker.trim() || undefined,
      direction: filterDirection === "all" ? undefined : filterDirection,
      sortBy,
      sortDir: "asc",
    })
      .then((d) => {
        setData(d)
        if (d.tickers != null) setTickers(d.tickers)
      })
      .catch((e) => {
        const msg = getErrorMessage(e, "Failed to load archived")
        setError(msg)
        onNotify("error", msg)
      })
      .finally(() => setLoading(false))
  }, [page, filterTicker, filterDirection, sortBy, onNotify])

  useEffect(() => {
    load()
  }, [load])

  useEffect(() => {
    setPage(0)
  }, [filterTicker, filterDirection, sortBy])

  async function handleRestore(id: number) {
    try {
      await restoreArchived(id)
      onRestored()
      load()
    } catch (e) {
      onNotify("error", getErrorMessage(e, "Restore failed"))
    }
  }

  async function handleDelete(id: number) {
    try {
      await deletePrediction(id)
      setDeleteConfirmId(null)
      onRestored()
      load()
      onNotify("success", "Prediction deleted.")
    } catch (e) {
      onNotify("error", getErrorMessage(e, "Delete failed"))
    }
  }

  const totalPages = data ? Math.max(1, Math.ceil(data.total / PAGE_SIZE)) : 0

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()} style={{ minWidth: "600px" }}>
        <div className="modal-header">
          <h2 className="modal-title">Log — Archived predictions</h2>
          <button type="button" className="modal-close tooltip-below" onClick={onClose} aria-label="Close" data-tooltip="Close">×</button>
        </div>
        <section className="sort-filter-pane best-trade-log-sort-filter" aria-label="Sort and filter archived">
          <div className="sort-filter-inner">
            <label htmlFor="archived-sort-by" className="sort-filter-label">
              Sort by
            </label>
            <select
              id="archived-sort-by"
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value as ArchivedSortBy)}
              aria-label="Sort archived by"
              className="sort-filter-select"
            >
              {(Object.keys(SORT_LABELS) as ArchivedSortBy[]).map((key) => (
                <option key={key} value={key}>{SORT_LABELS[key]}</option>
              ))}
            </select>

            <span className="sort-filter-divider" aria-hidden />

            <label htmlFor="archived-filter-ticker" className="sort-filter-label">
              Ticker
            </label>
            <select
              id="archived-filter-ticker"
              value={filterTicker}
              onChange={(e) => setFilterTicker(e.target.value)}
              aria-label="Filter by ticker"
              className="sort-filter-select"
            >
              <option value="">All tickers</option>
              {tickers.map((sym) => (
                <option key={sym} value={sym}>{sym}</option>
              ))}
            </select>

            <label htmlFor="archived-filter-direction" className="sort-filter-label">
              Direction
            </label>
            <select
              id="archived-filter-direction"
              value={filterDirection}
              onChange={(e) => setFilterDirection(e.target.value as DirectionFilter)}
              aria-label="Filter by direction"
              className="sort-filter-select"
            >
              {DIRECTION_OPTIONS.map((o) => (
                <option key={o.value} value={o.value}>{o.label}</option>
              ))}
            </select>
          </div>
        </section>
        {loading && <p>Loading…</p>}
        {!loading && data && !error && (
          <>
            <p className="text-muted">
              Showing {data.items.length ? page * PAGE_SIZE + 1 : 0}–{page * PAGE_SIZE + data.items.length} of {data.total} archived. Use Restore to move back to the watchlist.
            </p>
            {data.items.length === 0 ? (
              <p>No archived predictions. Use Archive on a prediction to move it here.</p>
            ) : (
              <ul className="archived-list">
                {data.items.map((p: Prediction) => (
                  <li key={p.id}>
                    {deleteConfirmId === p.id ? (
                      <>
                        <span className="sym">Permanently delete {p.symbol}? This cannot be undone.</span>
                        <span />
                        <div className="actions">
                          <button type="button" className="danger" onClick={() => handleDelete(p.id)} data-tooltip="Permanently delete this prediction">Confirm delete</button>
                          <button type="button" onClick={() => setDeleteConfirmId(null)} data-tooltip="Cancel delete">Cancel</button>
                        </div>
                      </>
                    ) : (
                      <>
                        <span className="sym">{p.symbol}</span>
                        <span className="dates">{formatDateRange(p.created_at, p.end_date)}</span>
                        <span>{(p.recommendation || "").toUpperCase()} {p.confidence}%</span>
                        <span>{p.resolved_at != null && p.outcome != null ? (p.outcome === 1 ? "✓" : "✗") : "—"}</span>
                        <div className="actions">
                          {onOpenAdvanced != null && (
                            <button type="button" onClick={() => onOpenAdvanced(p.id, p.symbol ?? "")} data-tooltip="Advanced" aria-label="Advanced">📊</button>
                          )}
                          <button type="button" onClick={() => handleRestore(p.id)} data-tooltip="Restore to watchlist">Restore</button>
                          <button type="button" className="danger" onClick={() => setDeleteConfirmId(p.id)} data-tooltip="Permanently delete this prediction">Delete</button>
                        </div>
                      </>
                    )}
                  </li>
                ))}
              </ul>
            )}
            {totalPages > 1 && (
              <div className="pagination">
                <button type="button" disabled={page === 0} onClick={() => setPage((p) => p - 1)} data-tooltip="Previous page">Previous</button>
                <span>Page {page + 1} of {totalPages}</span>
                <button type="button" disabled={page >= totalPages - 1} onClick={() => setPage((p) => p + 1)} data-tooltip="Next page">Next</button>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  )
}
