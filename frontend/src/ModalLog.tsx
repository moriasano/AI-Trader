import { useEffect, useState } from "react"
import { getArchived, restoreArchived, deletePrediction } from "./api"
import type { ArchivedPage, Prediction } from "./types"

const PAGE_SIZE = 20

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
}

export function ModalLog({ onClose, onRestored }: ModalLogProps) {
  const [page, setPage] = useState(0)
  const [data, setData] = useState<ArchivedPage | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [deleteConfirmId, setDeleteConfirmId] = useState<number | null>(null)

  function load() {
    setLoading(true)
    getArchived(page, PAGE_SIZE)
      .then(setData)
      .catch((e) => setError(e instanceof Error ? e.message : "Failed to load"))
      .finally(() => setLoading(false))
  }

  useEffect(() => {
    load()
  }, [page])

  async function handleRestore(id: number) {
    try {
      await restoreArchived(id)
      onRestored()
      load()
    } catch (e) {
      setError(e instanceof Error ? e.message : "Restore failed")
    }
  }

  async function handleDelete(id: number) {
    try {
      await deletePrediction(id)
      setDeleteConfirmId(null)
      onRestored()
      load()
    } catch (e) {
      setError(e instanceof Error ? e.message : "Delete failed")
    }
  }

  const totalPages = data ? Math.max(1, Math.ceil(data.total / PAGE_SIZE)) : 0

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()} style={{ minWidth: "600px" }}>
        <h2 className="modal-title">Log — Archived predictions</h2>
        <button type="button" className="modal-close" onClick={onClose}>Close</button>
        {loading && <p>Loading…</p>}
        {error && <p className="error">{error}</p>}
        {!loading && data && (
          <>
            <p style={{ fontSize: "0.9em", color: "#6c757d" }}>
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
                          <button type="button" className="danger" onClick={() => handleDelete(p.id)}>Confirm delete</button>
                          <button type="button" onClick={() => setDeleteConfirmId(null)}>Cancel</button>
                        </div>
                      </>
                    ) : (
                      <>
                        <span className="sym">{p.symbol}</span>
                        <span className="dates">{formatDateRange(p.created_at, p.end_date)}</span>
                        <span>{(p.recommendation || "").toUpperCase()} {p.confidence}%</span>
                        <span>{p.resolved_at != null && p.outcome != null ? (p.outcome === 1 ? "✓" : "✗") : "—"}</span>
                        <div className="actions">
                          <button type="button" onClick={() => handleRestore(p.id)}>Restore</button>
                          <button type="button" className="danger" onClick={() => setDeleteConfirmId(p.id)}>Delete</button>
                        </div>
                      </>
                    )}
                  </li>
                ))}
              </ul>
            )}
            {totalPages > 1 && (
              <div className="pagination">
                <button type="button" disabled={page === 0} onClick={() => setPage((p) => p - 1)}>Previous</button>
                <span>Page {page + 1} of {totalPages}</span>
                <button type="button" disabled={page >= totalPages - 1} onClick={() => setPage((p) => p + 1)}>Next</button>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  )
}
