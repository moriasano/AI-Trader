import { useEffect, useMemo, useRef, useState, useCallback } from "react"
import { getPredictions, getStartupStatus, archivePrediction, deletePrediction, refresh, backfill } from "./api"
import type { DisplayRow } from "./types"
import { getErrorMessage } from "./utils"
import { CreatePrediction } from "./CreatePrediction"
import { PredictionCards } from "./PredictionCards"
import { Footer } from "./Footer"
import { BestTradeTab } from "./BestTradeTab"
import { ModalAdvanced } from "./ModalAdvanced"
import { ModalAnalytics } from "./ModalAnalytics"
import { ModalLog } from "./ModalLog"
import { ToastBar, type ToastItem, type ToastType } from "./Toast"
import "./App.css"

export default function App() {
  const [rows, setRows] = useState<DisplayRow[]>([])
  const [symbolNames, setSymbolNames] = useState<Record<string, string>>({})
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [modalAdvancedId, setModalAdvancedId] = useState<number | null>(null)
  const [modalAdvancedSymbol, setModalAdvancedSymbol] = useState<string>("")
  const [showAnalytics, setShowAnalytics] = useState(false)
  const [showLog, setShowLog] = useState(false)
  const [refreshing, setRefreshing] = useState(false)
  const [backfilling, setBackfilling] = useState(false)
  const [expandedSymbols, setExpandedSymbols] = useState<Set<string>>(() => new Set())
  const [toasts, setToasts] = useState<ToastItem[]>([])
  const toastIdRef = useRef(0)
  const [activeTab, setActiveTab] = useState<"predictions" | "best_trade">("predictions")

  /** CENTRAL: Toast notification (messaging standard). Use notify() for all user feedback; no alert() or inline errors. See docs/CODEBASE-MAINTENANCE.md. */
  const notify = useCallback((type: ToastType, text: string) => {
    const id = ++toastIdRef.current
    setToasts((prev) => [...prev, { id, type, text }])
  }, [])
  const dismissToast = useCallback((id: number) => {
    setToasts((prev) => prev.filter((t) => t.id !== id))
  }, [])

  const symbols = useMemo(
    () => [...new Set(rows.map((r) => (r.symbol || "").trim().toUpperCase()).filter(Boolean))].sort(),
    [rows]
  )
  useEffect(() => {
    if (symbols.length === 0) return
    setExpandedSymbols((prev) => {
      const next = new Set(prev)
      symbols.forEach((s) => next.add(s))
      return next
    })
  }, [symbols])

  const allExpanded = symbols.length > 0 && expandedSymbols.size >= symbols.length
  function handleExpandCollapseAll() {
    if (allExpanded) setExpandedSymbols(new Set())
    else setExpandedSymbols(new Set(symbols))
  }

  const fetchPredictions = useCallback(async () => {
    setLoading(true)
    setLoadError(null)
    try {
      const data = await getPredictions()
      const list = data?.rows
      setRows(Array.isArray(list) ? list : [])
      setSymbolNames(typeof data?.symbol_names === "object" ? data.symbol_names : {})
    } catch (e) {
      const message = getErrorMessage(e, "Could not load predictions")
      setLoadError(message)
      setRows([])
      notify("error", message)
      console.error(e)
    } finally {
      setLoading(false)
    }
  }, [notify])

  useEffect(() => {
    fetchPredictions()
  }, [fetchPredictions])

  // After first load, show warning if startup had unresolvable predictions (insufficient price data)
  useEffect(() => {
    getStartupStatus()
      .then((s) => {
        const n = s.unresolvable ?? 0
        if (n > 0) {
          notify("warning", `${n} prediction(s) could not be resolved (insufficient price data).`)
        }
      })
      .catch(() => { /* ignore; startup-status optional */ })
  }, [notify])

  function handleArchive(id: number): void | Promise<void> {
    const row = rows.find((r) => r.id === id)
    const today = new Date().toISOString().slice(0, 10)
    if (row && row.end_date !== "—" && row.end_date >= today) {
      if (!window.confirm("This prediction has not yet expired. Archive anyway?")) return
    }
    return archivePrediction(id)
      .then(() => {
        fetchPredictions()
        notify("success", "Prediction archived.")
      })
      .catch((e) => notify("error", getErrorMessage(e, "Archive failed")))
  }

  function handleRemove(id: number): void | Promise<void> {
    if (!window.confirm("Remove this prediction and its snapshots? This cannot be undone.")) return
    return deletePrediction(id)
      .then(() => {
        fetchPredictions()
        notify("success", "Prediction removed.")
      })
      .catch((e) => notify("error", getErrorMessage(e, "Remove failed")))
  }

  function handleAdvanced(id: number) {
    const row = rows.find((r) => r.id === id)
    if (row) {
      setModalAdvancedId(Number(id))
      setModalAdvancedSymbol(String(row.symbol || ""))
    }
  }

  /** Refresh: re-fetch data + resolve past-due via API, then refetch predictions; live update, no page reload. */
  function handleRefresh() {
    setRefreshing(true)
    refresh()
      .then((r) => {
        fetchPredictions()
        notify("success", "Data refreshed.")
        const n = r.unresolvable ?? 0
        if (n > 0) {
          notify("warning", `${n} prediction(s) could not be resolved (insufficient price data).`)
        }
      })
      .catch((e) => notify("error", getErrorMessage(e, "Refresh failed")))
      .finally(() => setRefreshing(false))
  }

  function handleBackfill() {
    setBackfilling(true)
    backfill()
      .then((r) => {
        fetchPredictions()
        const strikePart = r.strike_updated > 0 ? `${r.strike_updated} strike(s), ` : ""
        const snapPart = `${r.backfilled} snapshot(s)`
        const errCount = (r.strike_errors?.length ?? 0) + (r.errors?.length ?? 0)
        if (errCount > 0) {
          notify("success", `Backfill: ${strikePart}${snapPart}. ${errCount} error(s).`)
        } else {
          notify("success", r.strike_updated > 0 || r.backfilled > 0 ? `Backfill: ${strikePart}${snapPart}.` : "Nothing to backfill.")
        }
      })
      .catch((e) => notify("error", getErrorMessage(e, "Backfill failed")))
      .finally(() => setBackfilling(false))
  }

  return (
    <div className="app">
      <header className="header">
        <h1>AI Trader</h1>
        <nav className="tab-bar" aria-label="Tabs">
          <button
            type="button"
            className={activeTab === "predictions" ? "tab active" : "tab"}
            onClick={() => setActiveTab("predictions")}
            aria-selected={activeTab === "predictions"}
          >
            Predictions
          </button>
          <button
            type="button"
            className={activeTab === "best_trade" ? "tab active" : "tab"}
            onClick={() => setActiveTab("best_trade")}
            aria-selected={activeTab === "best_trade"}
          >
            Best Trade
          </button>
        </nav>
      </header>

      {activeTab === "predictions" && (
        <>
          <CreatePrediction onCreated={fetchPredictions} onNotify={notify} />

          <div className="predictions-pane">
            {loading && <p>Loading predictions…</p>}
            {!loading && loadError && (
              <div className="empty-state empty-state--error">
                <p><strong>Could not load predictions</strong></p>
                <p>Check that the API is running at <a href="http://localhost:8000/api/predictions" target="_blank" rel="noreferrer">http://localhost:8000/api/predictions</a> and try again.</p>
                <button type="button" className="primary" onClick={fetchPredictions} data-tooltip="Retry loading predictions">Retry</button>
              </div>
            )}
            {!loading && !loadError && rows.length === 0 && (
              <div className="empty-state">
                No predictions yet. Enter a ticker above and click <strong>Get Prediction</strong> to add one.
                <br />
                <small className="text-muted empty-state-hint">If you added predictions in the Streamlit app, ensure the API is running from the same repo and click <strong>Refresh</strong> below.</small>
              </div>
            )}
            {!loading && rows.length > 0 && (
              <PredictionCards
                rows={rows}
                symbolNames={symbolNames}
                expandedSymbols={expandedSymbols}
                onToggleSymbol={(symbol) => {
                  setExpandedSymbols((prev) => {
                    const next = new Set(prev)
                    if (next.has(symbol)) next.delete(symbol)
                    else next.add(symbol)
                    return next
                  })
                }}
                onAdvanced={handleAdvanced}
                onArchive={handleArchive}
                onRemove={handleRemove}
              />
            )}
          </div>

          <Footer
            onViewArchived={() => setShowLog(true)}
            onAnalytics={() => setShowAnalytics(true)}
            onRefresh={handleRefresh}
            onBackfill={handleBackfill}
            refreshing={refreshing}
            backfilling={backfilling}
            expandCollapseLabel={rows.length > 0 ? (allExpanded ? "Collapse all" : "Expand all") : undefined}
            onExpandCollapseAll={rows.length > 0 ? handleExpandCollapseAll : undefined}
          />
        </>
      )}

      {activeTab === "best_trade" && (
        <BestTradeTab
          onRefetchPredictions={fetchPredictions}
          onNotify={notify}
          onAdvanced={handleAdvanced}
          onArchive={handleArchive}
          onRemove={handleRemove}
        />
      )}

      {modalAdvancedId != null && (
        <ModalAdvanced
          predictionId={modalAdvancedId}
          symbol={modalAdvancedSymbol}
          onClose={() => { setModalAdvancedId(null); setModalAdvancedSymbol("") }}
          onNotify={notify}
        />
      )}
      {showAnalytics && <ModalAnalytics onClose={() => setShowAnalytics(false)} onNotify={notify} />}
      {showLog && (
        <ModalLog
          onClose={() => setShowLog(false)}
          onRestored={() => {
            fetchPredictions()
            notify("success", "Prediction restored.")
          }}
          onNotify={notify}
        />
      )}
      <ToastBar toasts={toasts} onDismiss={dismissToast} />
    </div>
  )
}
