import { useEffect, useState, useCallback } from "react"
import { getPredictions, archivePrediction, deletePrediction, refresh, backfill } from "./api"
import type { DisplayRow } from "./types"
import { CreatePrediction } from "./CreatePrediction"
import { PredictionCards } from "./PredictionCards"
import { Footer } from "./Footer"
import { ModalAdvanced } from "./ModalAdvanced"
import { ModalAnalytics } from "./ModalAnalytics"
import { ModalLog } from "./ModalLog"
import "./App.css"

export default function App() {
  const [rows, setRows] = useState<DisplayRow[]>([])
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [expandAll, setExpandAll] = useState(true)
  const [modalAdvancedId, setModalAdvancedId] = useState<number | null>(null)
  const [modalAdvancedSymbol, setModalAdvancedSymbol] = useState<string>("")
  const [showAnalytics, setShowAnalytics] = useState(false)
  const [showLog, setShowLog] = useState(false)
  const [refreshing, setRefreshing] = useState(false)
  const [backfilling, setBackfilling] = useState(false)

  const fetchPredictions = useCallback(async () => {
    setLoading(true)
    setLoadError(null)
    try {
      const list = await getPredictions()
      setRows(Array.isArray(list) ? list : [])
    } catch (e) {
      const message = e instanceof Error ? e.message : "Could not load predictions"
      setLoadError(message)
      setRows([])
      console.error(e)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    fetchPredictions()
  }, [fetchPredictions])

  function handleArchive(id: number) {
    const row = rows.find((r) => r.id === id)
    const today = new Date().toISOString().slice(0, 10)
    if (row && row.end_date !== "—" && row.end_date >= today) {
      if (!window.confirm("This prediction has not yet expired. Archive anyway?")) return
    }
    archivePrediction(id)
      .then(fetchPredictions)
      .catch((e) => window.alert(e instanceof Error ? e.message : "Archive failed"))
  }

  function handleRemove(id: number) {
    if (!window.confirm("Remove this prediction and its snapshots? This cannot be undone.")) return
    deletePrediction(id)
      .then(fetchPredictions)
      .catch((e) => window.alert(e instanceof Error ? e.message : "Remove failed"))
  }

  function handleAdvanced(id: number) {
    const row = rows.find((r) => r.id === id)
    if (row) {
      setModalAdvancedId(Number(id))
      setModalAdvancedSymbol(String(row.symbol || ""))
    }
  }

  /** Refresh: re-fetch data + resolve past-due via API, then refetch predictions; state update re-renders cards (no page reload). */
  function handleRefresh() {
    setRefreshing(true)
    refresh()
      .then(() => fetchPredictions())
      .catch((e) => window.alert(e instanceof Error ? e.message : "Refresh failed"))
      .finally(() => setRefreshing(false))
  }

  function handleBackfill() {
    setBackfilling(true)
    backfill()
      .then((r) => {
        fetchPredictions()
        if (r.errors.length > 0) window.alert(`Backfilled ${r.backfilled}. ${r.errors.length} error(s).`)
      })
      .catch((e) => window.alert(e instanceof Error ? e.message : "Backfill failed"))
      .finally(() => setBackfilling(false))
  }

  return (
    <div className="app">
      <header className="header">
        <h1>AI Trader</h1>
      </header>

      <CreatePrediction onCreated={fetchPredictions} />

      {loading && <p>Loading predictions…</p>}
      {!loading && loadError && (
        <div className="empty-state" style={{ borderColor: "#dc3545", background: "#f8d7da" }}>
          <p><strong>Could not load predictions</strong></p>
          <p className="error">{loadError}</p>
          <p>Check that the API is running at <a href="http://localhost:8000/api/predictions" target="_blank" rel="noreferrer">http://localhost:8000/api/predictions</a> and try again.</p>
          <button type="button" className="primary" onClick={fetchPredictions}>Retry</button>
        </div>
      )}
      {!loading && !loadError && rows.length === 0 && (
        <div className="empty-state">
          No predictions yet. Enter a ticker above and click <strong>Get Prediction</strong> to add one.
          <br />
          <small style={{ marginTop: "0.5rem", display: "block" }}>If you added predictions in the Streamlit app, ensure the API is running from the same repo and click <strong>Refresh</strong> below.</small>
        </div>
      )}
      {!loading && rows.length > 0 && (
        <PredictionCards
          rows={rows}
          expandAll={expandAll}
          onExpandAllChange={setExpandAll}
          onAdvanced={handleAdvanced}
          onArchive={handleArchive}
          onRemove={handleRemove}
        />
      )}

      <Footer
        onViewArchived={() => setShowLog(true)}
        onAnalytics={() => setShowAnalytics(true)}
        onRefresh={handleRefresh}
        onBackfill={handleBackfill}
        refreshing={refreshing}
        backfilling={backfilling}
      />

      {modalAdvancedId != null && (
        <ModalAdvanced
          predictionId={modalAdvancedId}
          symbol={modalAdvancedSymbol}
          onClose={() => { setModalAdvancedId(null); setModalAdvancedSymbol("") }}
        />
      )}
      {showAnalytics && <ModalAnalytics onClose={() => setShowAnalytics(false)} />}
      {showLog && <ModalLog onClose={() => setShowLog(false)} onRestored={fetchPredictions} />}
    </div>
  )
}
