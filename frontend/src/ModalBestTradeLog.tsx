/** Best Trade full log modal: list of all suggestions (same look/feel as Archive modal). Delete = permanent remove. Sort/filter aligned with Predictions subset: Sort by Ticker, Days left, Timeframe, Confidence; Filter by Ticker (dropdown), Direction. */
import { useCallback, useEffect, useState } from "react"
import { getBestTradeLog, deleteBestTradeLogEntry } from "./api"
import type { BestTradeLogRow } from "./types"
import type { ToastType } from "./Toast"
import { getErrorMessage } from "./utils"

const PAGE_SIZE = 20

type LogSortBy = "ticker" | "days_left" | "timeframe" | "confidence" | "date"
const SORT_LABELS: Record<LogSortBy, string> = {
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

interface ModalBestTradeLogProps {
  onClose: () => void
  onNotify: (type: ToastType, text: string) => void
  onDashboardRefetch: () => void
}

function formatDateRange(created: string | null | undefined, end: string | null | undefined): string {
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

/** Result as icon: ✓ correct, ✗ wrong, — pending (matches Archive modal). */
function resultIcon(row: BestTradeLogRow): string {
  if (row.resolved_at == null || row.outcome == null) return "—"
  return row.outcome === 1 ? "✓" : "✗"
}

export function ModalBestTradeLog({ onClose, onNotify, onDashboardRefetch }: ModalBestTradeLogProps) {
  const [rows, setRows] = useState<BestTradeLogRow[]>([])
  const [total, setTotal] = useState(0)
  const [tickers, setTickers] = useState<string[]>([])
  const [page, setPage] = useState(0)
  const [loading, setLoading] = useState(true)
  const [deleteConfirmId, setDeleteConfirmId] = useState<number | null>(null)
  const [sortBy, setSortBy] = useState<LogSortBy>("ticker")
  const [filterTicker, setFilterTicker] = useState("")
  const [filterDirection, setFilterDirection] = useState<DirectionFilter>("all")

  const fetchPage = useCallback(
    async (offset: number) => {
      setLoading(true)
      try {
        const res = await getBestTradeLog(PAGE_SIZE, offset, true, {
          ticker: filterTicker.trim() || undefined,
          direction: filterDirection === "all" ? undefined : filterDirection,
          sortBy,
          sortDir: "asc",
        })
        setRows(res.rows)
        setTotal(res.total)
        if (res.tickers != null) setTickers(res.tickers)
      } catch (e) {
        onNotify("error", getErrorMessage(e, "Failed to load log"))
      } finally {
        setLoading(false)
      }
    },
    [onNotify, filterTicker, filterDirection, sortBy]
  )

  useEffect(() => {
    fetchPage(page * PAGE_SIZE)
  }, [page, fetchPage])

  useEffect(() => {
    setPage(0)
  }, [filterTicker, filterDirection, sortBy])

  async function handleDelete(id: number) {
    try {
      await deleteBestTradeLogEntry(id)
      setDeleteConfirmId(null)
      await fetchPage(page * PAGE_SIZE)
      onDashboardRefetch()
      onNotify("success", "Entry removed from log.")
    } catch (e) {
      onNotify("error", getErrorMessage(e, "Failed to remove"))
    }
  }

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE))

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()} style={{ minWidth: "600px", maxWidth: "95vw" }}>
        <div className="modal-header">
          <h2 className="modal-title">Best Trade log</h2>
          <button type="button" className="modal-close tooltip-below" onClick={onClose} aria-label="Close" data-tooltip="Close">
            ×
          </button>
        </div>
        <section className="sort-filter-pane best-trade-log-sort-filter" aria-label="Sort and filter log">
          <div className="sort-filter-inner">
            <label htmlFor="log-sort-by" className="sort-filter-label">
              Sort by
            </label>
            <select
              id="log-sort-by"
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value as LogSortBy)}
              aria-label="Sort log by"
              className="sort-filter-select"
            >
              {(Object.keys(SORT_LABELS) as LogSortBy[]).map((key) => (
                <option key={key} value={key}>{SORT_LABELS[key]}</option>
              ))}
            </select>

            <span className="sort-filter-divider" aria-hidden />

            <label htmlFor="log-filter-ticker" className="sort-filter-label">
              Ticker
            </label>
            <select
              id="log-filter-ticker"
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

            <label htmlFor="log-filter-direction" className="sort-filter-label">
              Direction
            </label>
            <select
              id="log-filter-direction"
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
        {!loading && (
          <>
            {total > 0 && (
              <p className="text-muted" style={{ marginBottom: "0.75rem" }}>
                Showing {page * PAGE_SIZE + 1}–{page * PAGE_SIZE + rows.length} of {total} entries.
              </p>
            )}
            {rows.length === 0 ? (
              <p className="text-muted">No log entries yet. Run Get Best to record suggestions.</p>
            ) : (
              <>
                <ul className="best-trade-log-list" aria-label="Best Trade log">
                  {rows.map((row) => (
                    <li key={row.id}>
                      {deleteConfirmId === row.id ? (
                        <>
                          <span className="best-trade-log-sym best-trade-log-confirm-msg">Permanently remove {row.symbol} ({row.horizon}) from the log? This cannot be undone.</span>
                          <span />
                          <span />
                          <span />
                          <div className="best-trade-log-actions">
                            <button
                              type="button"
                              className="danger"
                              onClick={() => handleDelete(row.id)}
                              data-tooltip="Permanently remove this entry from the log"
                            >
                              Confirm remove
                            </button>
                            <button type="button" onClick={() => setDeleteConfirmId(null)} data-tooltip="Cancel">
                              Cancel
                            </button>
                          </div>
                        </>
                      ) : (
                        <>
                          <span className="best-trade-log-sym">{row.symbol}</span>
                          <span className="best-trade-log-horizon">{row.horizon}</span>
                          <span className="best-trade-log-dates">{formatDateRange(row.created_at, row.end_date)}</span>
                          <span>{(row.recommendation || "").toUpperCase()} {row.confidence != null ? `${row.confidence}%` : "—"}</span>
                          <span>{resultIcon(row)}</span>
                          <div className="best-trade-log-actions">
                            <button
                              type="button"
                              className="danger"
                              onClick={() => setDeleteConfirmId(row.id)}
                              data-tooltip="Permanently remove this entry from the log"
                            >
                              Delete
                            </button>
                          </div>
                        </>
                      )}
                    </li>
                  ))}
                </ul>
                <div className="pagination" style={{ marginTop: "0.75rem" }}>
                  <button type="button" disabled={page === 0} onClick={() => setPage((p) => p - 1)} data-tooltip="Previous page">
                    Previous
                  </button>
                  <span>Page {page + 1} of {totalPages}</span>
                  <button type="button" disabled={page >= totalPages - 1} onClick={() => setPage((p) => p + 1)} data-tooltip="Next page">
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
