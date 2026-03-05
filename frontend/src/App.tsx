import { useEffect, useMemo, useRef, useState, useCallback } from "react"
import { getPredictions, getStartupStatus, archivePrediction, deletePrediction, refresh, backfill } from "./api"
import type { DisplayRow } from "./types"
import { getErrorMessage } from "./utils"
import { CreatePrediction } from "./CreatePrediction"
import { PredictionCards, getGroupKeys } from "./PredictionCards"
import { PredictionsSortFilter, type SortByOption } from "./PredictionsSortFilter"
import {
  applyPredictionsFilters,
  DEFAULT_PREDICTIONS_FILTERS,
  type PredictionsFilters,
} from "./predictionFilterUtils"
import { Footer } from "./Footer"
import { BestTradeTab } from "./BestTradeTab"
import { PerformanceWidget } from "./PerformanceWidget"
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
  /** "all" = opened from Predictions (show all + Best Trade); "best_trade" = opened from Best Trade (show Best Trade only). */
  const [analyticsScope, setAnalyticsScope] = useState<"all" | "best_trade" | null>(null)
  const [showLog, setShowLog] = useState(false)
  const [refreshing, setRefreshing] = useState(false)
  const [backfilling, setBackfilling] = useState(false)
  const [sortBy, setSortBy] = useState<SortByOption>(() => {
    try {
      const s = sessionStorage.getItem("predictions_sortBy")
      if (s === "ticker" || s === "days_left" || s === "timeframe" || s === "confidence") return s
    } catch (_) { /* ignore */ }
    return "ticker"
  })
  const setSortByPersisted = useCallback((value: SortByOption) => {
    setSortBy(value)
    try {
      sessionStorage.setItem("predictions_sortBy", value)
    } catch (_) { /* ignore */ }
  }, [])
  const [filters, setFilters] = useState<PredictionsFilters>(() => DEFAULT_PREDICTIONS_FILTERS)
  const [expandedGroups, setExpandedGroups] = useState<Set<string>>(() => new Set())
  const [toasts, setToasts] = useState<ToastItem[]>([])
  const toastIdRef = useRef(0)
  const [activeTab, setActiveTab] = useState<"predictions" | "best_trade">("best_trade")

  /** CENTRAL: Toast notification (messaging standard). Use notify() for all user feedback; no alert() or inline errors. See docs/CODEBASE-MAINTENANCE.md. */
  const notify = useCallback((type: ToastType, text: string) => {
    const id = ++toastIdRef.current
    setToasts((prev) => [...prev, { id, type, text }])
  }, [])
  const dismissToast = useCallback((id: number) => {
    setToasts((prev) => prev.filter((t) => t.id !== id))
  }, [])

  const filteredRows = useMemo(() => applyPredictionsFilters(rows, filters), [rows, filters])
  const groupKeys = useMemo(() => getGroupKeys(filteredRows, sortBy), [filteredRows, sortBy])
  useEffect(() => {
    if (groupKeys.length === 0) return
    setExpandedGroups((prev) => {
      const next = new Set(prev)
      groupKeys.forEach((k) => next.add(k))
      return next
    })
  }, [groupKeys])

  const allExpanded = groupKeys.length > 0 && expandedGroups.size >= groupKeys.length
  function handleExpandCollapseAll() {
    if (allExpanded) setExpandedGroups(new Set())
    else setExpandedGroups(new Set(groupKeys))
  }

  /** @param options.showLoading - If false, refetch in background without showing full-screen loading (used after archive/remove/refresh/backfill/restore). */
  const fetchPredictions = useCallback(async (options?: { showLoading?: boolean }) => {
    const showLoading = options?.showLoading !== false
    if (showLoading) {
      setLoading(true)
      setLoadError(null)
    }
    try {
      const data = await getPredictions()
      const list = data?.rows
      setRows(Array.isArray(list) ? list : [])
      setSymbolNames(typeof data?.symbol_names === "object" ? data.symbol_names : {})
      setLoadError(null)
    } catch (e) {
      const message = getErrorMessage(e, "Could not load predictions")
      setLoadError(message)
      setRows([])
      notify("error", message)
      console.error(e)
    } finally {
      if (showLoading) setLoading(false)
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
        fetchPredictions({ showLoading: false })
        notify("success", "Prediction archived.")
      })
      .catch((e) => notify("error", getErrorMessage(e, "Archive failed")))
  }

  function handleRemove(id: number): void | Promise<void> {
    if (!window.confirm("Remove this prediction and its snapshots? This cannot be undone.")) return
    return deletePrediction(id)
      .then(() => {
        fetchPredictions({ showLoading: false })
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
        fetchPredictions({ showLoading: false })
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
        fetchPredictions({ showLoading: false })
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
          <div className="performance-widget-wrapper">
            <div className="performance-widget-card">
              <h2 className="performance-widget-label">Performance</h2>
              <PerformanceWidget
                scope="all"
                onOpenAnalytics={() => setAnalyticsScope("all")}
                onNotify={notify}
                secondaryButton={{ label: "Archive", onClick: () => setShowLog(true), tooltip: "View archived predictions" }}
              />
            </div>
          </div>
          <div className="predictions-pane">
            <PredictionsSortFilter
              sortBy={sortBy}
              onSortByChange={setSortByPersisted}
              filters={filters}
              onFiltersChange={setFilters}
              disabled={loading}
              expandCollapseLabel={rows.length > 0 ? (allExpanded ? "Collapse all" : "Expand all") : undefined}
              onExpandCollapseAll={rows.length > 0 ? handleExpandCollapseAll : undefined}
              inCard
            />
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
                No predictions yet. Enter a ticker below and click <strong>Predict</strong> to add one.
                <br />
                <small className="text-muted empty-state-hint">If you added predictions in the Streamlit app, ensure the API is running from the same repo and click <strong>Refresh</strong> below.</small>
              </div>
            )}
            {!loading && rows.length > 0 && filteredRows.length === 0 && (
              <div className="empty-state">
                <p>No predictions match the current filters.</p>
                <small className="text-muted empty-state-hint">Try changing Result, Source, or Direction above.</small>
              </div>
            )}
            {!loading && rows.length > 0 && filteredRows.length > 0 && (
              <PredictionCards
                rows={filteredRows}
                symbolNames={symbolNames}
                sortBy={sortBy}
                expandedGroups={expandedGroups}
                onToggleGroup={(key) => {
                  setExpandedGroups((prev) => {
                    const next = new Set(prev)
                    if (next.has(key)) next.delete(key)
                    else next.add(key)
                    return next
                  })
                }}
                onAdvanced={handleAdvanced}
                onArchive={handleArchive}
                onRemove={handleRemove}
              />
            )}
          </div>

          <CreatePrediction onCreated={() => fetchPredictions({ showLoading: false })} onNotify={notify} />

          <Footer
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
          onRefetchPredictions={() => fetchPredictions({ showLoading: false })}
          onNotify={notify}
          onOpenAnalytics={() => setAnalyticsScope("best_trade")}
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
      {analyticsScope != null && (
        <ModalAnalytics
          scope={analyticsScope}
          onClose={() => setAnalyticsScope(null)}
          onNotify={notify}
        />
      )}
      {showLog && (
        <ModalLog
          onClose={() => setShowLog(false)}
          onRestored={() => {
            fetchPredictions({ showLoading: false })
            notify("success", "Prediction restored.")
          }}
          onNotify={notify}
          onOpenAdvanced={(id, symbol) => {
            setShowLog(false)
            setModalAdvancedId(id)
            setModalAdvancedSymbol(symbol)
          }}
        />
      )}
      <ToastBar toasts={toasts} onDismiss={dismissToast} />
    </div>
  )
}
