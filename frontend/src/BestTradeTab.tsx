/** Best Trade tab: Performance, Get Best, Latest Run, Watchlist (shared TickerInput, bubble sections). */
import { useCallback, useEffect, useState } from "react"
import {
  getBestPredictionLatest,
  getHorizons,
  getWatchlist,
  postBestPrediction,
  addWatchlistSymbol,
  removeWatchlistSymbol,
} from "./api"
import type { DisplayRow, HorizonOption } from "./types"
import type { ToastType } from "./Toast"
import { PredictionCard } from "./PredictionCard"
import { TickerInput } from "./TickerInput"
import { ExpandableSection } from "./ExpandableSection"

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
  const [bestRows, setBestRows] = useState<DisplayRow[]>([])
  const [symbolNames, setSymbolNames] = useState<Record<string, string>>({})
  const [horizons, setHorizons] = useState<HorizonOption[]>([])
  const [horizon, setHorizon] = useState("1mo")
  const [ticker, setTicker] = useState("")
  const [loadingWatchlist, setLoadingWatchlist] = useState(false)
  const [loadingBest, setLoadingBest] = useState(false)
  const [loadingLatest, setLoadingLatest] = useState(true)

  const fetchWatchlist = useCallback(async () => {
    setLoadingWatchlist(true)
    try {
      const res = await getWatchlist()
      setWatchlist(res.symbols || [])
    } catch (e) {
      onNotify("error", e instanceof Error ? e.message : "Failed to load watchlist")
    } finally {
      setLoadingWatchlist(false)
    }
  }, [onNotify])

  const fetchLatest = useCallback(async () => {
    setLoadingLatest(true)
    try {
      const res = await getBestPredictionLatest()
      setBestRows(res.rows || [])
      setSymbolNames(res.symbol_names || {})
      setDashboard(res.dashboard || null)
    } catch (e) {
      onNotify("error", e instanceof Error ? e.message : "Failed to load latest best prediction")
    } finally {
      setLoadingLatest(false)
    }
  }, [onNotify])

  useEffect(() => {
    getHorizons().then(setHorizons).catch(() =>
      setHorizons([
        { label: "1 week", value: "1w" },
        { label: "2 weeks", value: "2w" },
        { label: "1 month", value: "1mo" },
        { label: "2 months", value: "2mo" },
        { label: "3 months", value: "3mo" },
      ])
    )
  }, [])

  useEffect(() => {
    fetchWatchlist()
    fetchLatest()
  }, [fetchWatchlist, fetchLatest])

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
      onNotify("error", err instanceof Error ? err.message : "Failed to add symbol")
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
      onNotify("error", err instanceof Error ? err.message : "Failed to remove symbol")
    }
  }

  async function handleGetBestPrediction(e: React.FormEvent) {
    e.preventDefault()
    setLoadingBest(true)
    try {
      const res = await postBestPrediction(horizon)
      setBestRows(res.rows || [])
      setSymbolNames(res.symbol_names || {})
      onRefetchPredictions()
      await fetchLatest()
      onNotify("success", "Best prediction run complete.")
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Get Best Prediction failed"
      onNotify("error", msg)
    } finally {
      setLoadingBest(false)
    }
  }

  async function handleArchive(id: number) {
    const p = onArchive(id)
    if (p && typeof p.then === "function") await p
    onRefetchPredictions()
    fetchLatest()
  }

  async function handleRemove(id: number) {
    const p = onRemove(id)
    if (p && typeof p.then === "function") await p
    onRefetchPredictions()
    fetchLatest()
  }

  return (
    <div className="best-trade-tab">
      {/* 1. Performance */}
      <section className="best-trade-section best-trade-dashboard">
        <h2 style={{ fontSize: "1em", marginBottom: "0.5rem" }}>Performance</h2>
        {loadingLatest ? (
          <p>Loading…</p>
        ) : dashboard ? (
          <p>
            <strong>{dashboard.total}</strong> suggestions · {(dashboard.correct + dashboard.wrong) > 0 ? `${dashboard.accuracy_pct}%` : "—"} right
            <small style={{ display: "block", fontSize: "0.85em", color: "#6c757d" }}>
              {dashboard.correct} right, {dashboard.wrong} wrong, {dashboard.pending} pending
            </small>
          </p>
        ) : (
          <p style={{ color: "#6c757d" }}>No Best Trade suggestions yet. Run Get Best Prediction below.</p>
        )}
      </section>

      {/* 2. Get Best */}
      <section className="best-trade-section best-trade-predict">
        <h2 style={{ fontSize: "1em", marginBottom: "0.5rem" }}>Get Best</h2>
        <form onSubmit={handleGetBestPrediction} style={{ display: "flex", gap: "0.5rem", alignItems: "center", flexWrap: "wrap" }}>
          <select value={horizon} onChange={(e) => setHorizon(e.target.value)} disabled={loadingBest} aria-label="Timeframe">
            {horizons.map((h) => (
              <option key={h.value} value={h.value}>{h.label}</option>
            ))}
          </select>
          <button type="submit" className="primary" disabled={loadingBest || watchlist.length === 0}>
            {loadingBest ? "…" : "Get Best Prediction"}
          </button>
        </form>
        {watchlist.length === 0 && <p style={{ fontSize: "0.85em", color: "#6c757d", marginTop: "0.25rem" }}>Add symbols to the watchlist first.</p>}
      </section>

      {/* 3. Today's Best Trades */}
      <section className="best-trade-section best-trade-cards">
        <h2 style={{ fontSize: "1em", marginBottom: "0.5rem" }}>Today's Best Trades</h2>
        {bestRows.length === 0 && !loadingLatest && <p style={{ color: "#6c757d" }}>No run yet. Click Get Best Prediction above.</p>}
        {bestRows.length > 0 && (
          <div className="best-trade-cards-inner">
            {bestRows.map((row, index) => (
              <PredictionCard
                key={row.id}
                row={row}
                showUpdated={false}
                showActions={false}
                rank={index + 1}
                initialLabel="Prediction"
              />
            ))}
          </div>
        )}
      </section>

      {/* 4. Watchlist */}
      <section className="best-trade-section best-trade-watchlist">
        <h2 style={{ fontSize: "1em", marginBottom: "0.5rem" }}>Watchlist</h2>
        <form onSubmit={handleAddToWatchlist} style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap", alignItems: "center" }}>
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
          <p style={{ fontSize: "0.9em", color: "#6c757d", marginTop: "0.5rem" }}>No symbols. Add some to run Get Best Prediction.</p>
        )}
      </section>
    </div>
  )
}
