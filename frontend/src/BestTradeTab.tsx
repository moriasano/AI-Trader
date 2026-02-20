/** Best Trade tab: Performance (tracked only), Today's Predictions (5 rows × 3 cards), Get Best/Refresh, Track button, Watchlist. Persists grid + tracked in sessionStorage. */
import { useCallback, useEffect, useState } from "react"
import {
  getBestPredictionLatest,
  getHorizons,
  getWatchlist,
  postBestPredictionPreview,
  postBestPredictionTrack,
  addWatchlistSymbol,
  removeWatchlistSymbol,
  DEFAULT_HORIZONS,
} from "./api"
import type { BestTradeSuggestionRow, BestTradeTrackPayload } from "./types"
import type { ToastType } from "./Toast"
import { PredictionCard } from "./PredictionCard"
import { TickerInput } from "./TickerInput"
import { ExpandableSection } from "./ExpandableSection"
import { ModalBestTradeLog } from "./ModalBestTradeLog"
import { getErrorMessage } from "./utils"

const SESSION_STORAGE_KEY = "bestTradeSuggestions"

interface GridRow {
  horizon: string
  label: string
  rows: BestTradeSuggestionRow[]
}

function cardKey(horizon: string, symbol: string, rank: number): string {
  return `${horizon}|${symbol}|${rank}`
}

function persistGrid(grid: GridRow[], tracked: Set<string>) {
  try {
    sessionStorage.setItem(
      SESSION_STORAGE_KEY,
      JSON.stringify({
        grid: grid.map((r) => ({ horizon: r.horizon, label: r.label, rows: r.rows })),
        tracked: Array.from(tracked),
      })
    )
  } catch {
    // ignore
  }
}

function loadPersisted(): { grid: GridRow[]; tracked: Set<string> } | null {
  try {
    const raw = sessionStorage.getItem(SESSION_STORAGE_KEY)
    if (!raw) return null
    const data = JSON.parse(raw) as { grid?: GridRow[]; tracked?: string[] }
    if (!Array.isArray(data.grid)) return null
    const tracked = new Set<string>(Array.isArray(data.tracked) ? data.tracked : [])
    return { grid: data.grid, tracked }
  } catch {
    return null
  }
}

interface BestTradeTabProps {
  onRefetchPredictions: () => void
  onNotify: (type: ToastType, text: string) => void
  onAdvanced: (id: number) => void
  onArchive: (id: number) => void
  onRemove: (id: number) => void
}

export function BestTradeTab({
  onRefetchPredictions,
  onNotify,
  onAdvanced,
  onArchive,
  onRemove,
}: BestTradeTabProps) {
  const [dashboard, setDashboard] = useState<{ total: number; correct: number; wrong: number; pending: number; accuracy_pct: number } | null>(null)
  const [watchlist, setWatchlist] = useState<string[]>([])
  const [grid, setGrid] = useState<GridRow[]>([])
  const [trackedKeys, setTrackedKeys] = useState<Set<string>>(new Set())
  const [ticker, setTicker] = useState("")
  const [loadingWatchlist, setLoadingWatchlist] = useState(false)
  const [loadingBest, setLoadingBest] = useState(false)
  const [loadingLatest, setLoadingLatest] = useState(true)
  const [horizonOrder, setHorizonOrder] = useState(DEFAULT_HORIZONS)
  const [logModalOpen, setLogModalOpen] = useState(false)

  useEffect(() => {
    getHorizons().then(setHorizonOrder).catch(() => setHorizonOrder(DEFAULT_HORIZONS))
  }, [])

  const fetchWatchlist = useCallback(async () => {
    setLoadingWatchlist(true)
    try {
      const res = await getWatchlist()
      setWatchlist(res.symbols || [])
    } catch (e) {
      onNotify("error", getErrorMessage(e, "Failed to load watchlist"))
    } finally {
      setLoadingWatchlist(false)
    }
  }, [onNotify])

  const fetchLatest = useCallback(async () => {
    setLoadingLatest(true)
    try {
      const res = await getBestPredictionLatest()
      setDashboard(res.dashboard || null)
    } catch (e) {
      onNotify("error", getErrorMessage(e, "Failed to load latest best prediction"))
    } finally {
      setLoadingLatest(false)
    }
  }, [onNotify])

  useEffect(() => {
    fetchWatchlist()
    fetchLatest()
  }, [fetchWatchlist, fetchLatest])

  useEffect(() => {
    const restored = loadPersisted()
    if (restored && restored.grid.length > 0) {
      setGrid(restored.grid)
      setTrackedKeys(restored.tracked)
    }
  }, [])

  async function handleAddToWatchlist(e: React.FormEvent) {
    e.preventDefault()
    const sym = (ticker || "").trim().toUpperCase()
    if (!sym) {
      onNotify("error", "Enter a symbol.")
      return
    }
    setLoadingWatchlist(true)
    try {
      await addWatchlistSymbol(sym)
      setTicker("")
      await fetchWatchlist()
      onNotify("success", `Added ${sym} to watchlist.`)
    } catch (err) {
      onNotify("error", getErrorMessage(err, "Failed to add symbol"))
    } finally {
      setLoadingWatchlist(false)
    }
  }

  async function handleRemoveFromWatchlist(symbol: string) {
    try {
      await removeWatchlistSymbol(symbol)
      await fetchWatchlist()
      onNotify("success", `Removed ${symbol} from watchlist.`)
    } catch (err) {
      onNotify("error", getErrorMessage(err, "Failed to remove symbol"))
    }
  }

  async function handleGetBest() {
    setLoadingBest(true)
    setGrid([])
    setTrackedKeys(new Set())
    const newGrid: GridRow[] = []
    try {
      for (const { value: horizon, label } of horizonOrder) {
        const res = await postBestPredictionPreview(horizon)
        const rows = (res.rows || []) as BestTradeSuggestionRow[]
        newGrid.push({ horizon, label, rows })
        setGrid([...newGrid])
        persistGrid([...newGrid], new Set())
      }
      onNotify("success", "Suggestions loaded. Click Track on any card to add to Predictions.")
    } catch (err) {
      onNotify("error", getErrorMessage(err, "Get Best failed"))
      setGrid([...newGrid])
    } finally {
      setLoadingBest(false)
    }
  }

  async function handleTrack(payload: BestTradeTrackPayload, key: string) {
    try {
      const res = await postBestPredictionTrack(payload)
      setTrackedKeys((prev) => {
        const next = new Set(prev)
        next.add(key)
        persistGrid(grid, next)
        return next
      })
      onRefetchPredictions()
      fetchLatest()
      onNotify(
        "success",
        res.updated
          ? `Updated existing prediction for ${payload.symbol} (${payload.horizon}).`
          : `Tracking ${payload.symbol} (${payload.horizon}).`
      )
    } catch (err) {
      onNotify("error", getErrorMessage(err, "Track failed"))
    }
  }

  return (
    <div className="best-trade-tab">
      {/* 1. Performance (all suggestions from log, excluding excluded) */}
      <section className="best-trade-section best-trade-dashboard">
        <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", flexWrap: "wrap" }}>
          <h2 className="best-trade-section-title">Performance (all suggestions)</h2>
          <button type="button" className="button-sm" onClick={() => setLogModalOpen(true)}>
            View log
          </button>
        </div>
        {loadingLatest ? (
          <p>Loading…</p>
        ) : dashboard ? (
          <p>
            <strong>{dashboard.total}</strong> suggestions · {(dashboard.correct + dashboard.wrong) > 0 ? `${dashboard.accuracy_pct}%` : "—"} right
            <small className="text-caption" style={{ display: "block" }}>
              {dashboard.correct} right, {dashboard.wrong} wrong, {dashboard.pending} pending
            </small>
          </p>
        ) : (
          <p className="text-muted">No suggestions yet. Click Get Best to record suggestions.</p>
        )}
      </section>
      {logModalOpen && (
        <ModalBestTradeLog
          onClose={() => setLogModalOpen(false)}
          onNotify={onNotify}
          onDashboardRefetch={fetchLatest}
        />
      )}

      {/* 2. Today's Predictions (5 rows × 3 cards; each card has Track); Get Best / Refresh at bottom */}
      <section className="best-trade-section best-trade-cards">
        <h2 className="best-trade-section-title">Today's Predictions</h2>
        {grid.length === 0 && !loadingBest && <p className="text-muted">Click Get Best below to load suggestions.</p>}
        {grid.length > 0 && (
          <div className="best-trade-grid">
            {grid.map(({ horizon, label, rows }) => (
              <div key={horizon} className="best-trade-timeframe-row">
                <div className="best-trade-timeframe-meta">
                  <div className="best-trade-timeframe-label">{label}</div>
                  {rows[0]?.date_range_short && (
                    <div className="best-trade-timeframe-date">{rows[0].date_range_short}</div>
                  )}
                </div>
                <div className="best-trade-cards-inner">
                  {rows.map((row, index) => {
                    const rank = index + 1
                    const key = cardKey(horizon, row.symbol, rank)
                    const tracked = trackedKeys.has(key)
                    const suggestion = row as BestTradeSuggestionRow
                    const payload: BestTradeTrackPayload = {
                      symbol: row.symbol,
                      recommendation: suggestion.recommendation ?? "call",
                      confidence: suggestion.confidence ?? 0,
                      horizon: suggestion.horizon ?? horizon,
                      features: suggestion.features,
                      feature_set_version: suggestion.feature_set_version,
                    }
                    return (
                      <PredictionCard
                        key={key}
                        row={row}
                        showUpdated={false}
                        showActions={false}
                        showDaysLeft={false}
                        showDateRange={false}
                        showHorizon={false}
                        rank={rank}
                        initialLabel="Accuracy"
                        trackPayload={payload}
                        onTrack={() => handleTrack(payload, key)}
                        tracked={tracked}
                      />
                    )
                  })}
                </div>
              </div>
            ))}
          </div>
        )}
        <div className="best-trade-get-best-footer">
          <button type="button" className="primary" onClick={handleGetBest} disabled={loadingBest || watchlist.length === 0}>
            {loadingBest ? "Loading…" : grid.length === 0 ? "Get Best" : "Refresh"}
          </button>
          {watchlist.length === 0 && <p className="text-caption best-trade-footer-hint">Add symbols to the watchlist first.</p>}
        </div>
      </section>

      {/* 3. Watchlist (narrow: ~2 cards width) */}
      <section className="best-trade-section best-trade-watchlist">
        <h2 className="best-trade-section-title">Watchlist</h2>
        <form className="best-trade-watchlist-form" onSubmit={handleAddToWatchlist}>
          <TickerInput
            value={ticker}
            onChange={setTicker}
            disabled={loadingWatchlist}
            placeholder="e.g. AAPL"
            id="best-trade-ticker-input"
            aria-label="Ticker to add to watchlist"
          />
          <button type="submit" className="primary" disabled={loadingWatchlist}>
            Add
          </button>
        </form>
        {watchlist.length > 0 ? (
          <ExpandableSection
            title="Symbols"
            summary={watchlist.length === 1 ? "1 symbol" : `${watchlist.length} symbols`}
            defaultExpanded={false}
          >
            <table className="watchlist-table" aria-label="Watchlist symbols">
              <thead>
                <tr>
                  <th>Symbol</th>
                  <th scope="col"><span className="visually-hidden">Remove</span></th>
                </tr>
              </thead>
              <tbody>
                {watchlist.map((sym) => (
                  <tr key={sym}>
                    <td>{sym}</td>
                    <td>
                      <button type="button" onClick={() => handleRemoveFromWatchlist(sym)} aria-label={`Remove ${sym}`}>
                        ×
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </ExpandableSection>
        ) : (
          <p className="text-muted best-trade-empty-hint">No symbols. Add some to run Get Best.</p>
        )}
      </section>
    </div>
  )
}
