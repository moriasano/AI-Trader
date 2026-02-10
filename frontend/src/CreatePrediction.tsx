/** Create Prediction form (outlined section): ticker, timeframe, Get Prediction. Success/error via onNotify (toast). */
import { useState, useEffect, useRef, useCallback } from "react"
import type { HorizonOption } from "./types"
import { createPrediction, getHorizons, searchSymbols } from "./api"
import type { ToastType } from "./Toast"

const SUGGEST_DEBOUNCE_MS = 200
const HIDE_SUGGESTIONS_DELAY_MS = 200

interface CreatePredictionProps {
  onCreated: () => void
  onNotify: (type: ToastType, text: string) => void
}

export function CreatePrediction({ onCreated, onNotify }: CreatePredictionProps) {
  const [ticker, setTicker] = useState("")
  const [horizon, setHorizon] = useState("1mo")
  const [horizons, setHorizons] = useState<HorizonOption[]>([])
  const [loading, setLoading] = useState(false)
  const [suggestions, setSuggestions] = useState<string[]>([])
  const [showSuggestions, setShowSuggestions] = useState(false)
  const [loadingSuggestions, setLoadingSuggestions] = useState(false)
  const suggestTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null)
  const hideSuggestionsRef = useRef<ReturnType<typeof setTimeout> | null>(null)

  useEffect(() => {
    getHorizons().then(setHorizons).catch(() => setHorizons([
      { label: "1 week", value: "1w" },
      { label: "2 weeks", value: "2w" },
      { label: "1 month", value: "1mo" },
      { label: "2 months", value: "2mo" },
      { label: "3 months", value: "3mo" },
    ]))
  }, [])

  const fetchSuggestions = useCallback((query: string) => {
    setLoadingSuggestions(true)
    searchSymbols(query, 15)
      .then((res) => setSuggestions(res.symbols))
      .catch(() => setSuggestions([]))
      .finally(() => setLoadingSuggestions(false))
  }, [])

  useEffect(() => {
    if (suggestTimeoutRef.current) clearTimeout(suggestTimeoutRef.current)
    const q = ticker.trim()
    if (q.length === 0) {
      setSuggestions([])
      setLoadingSuggestions(false)
      return
    }
    suggestTimeoutRef.current = setTimeout(() => {
      fetchSuggestions(ticker)
    }, SUGGEST_DEBOUNCE_MS)
    return () => {
      if (suggestTimeoutRef.current) clearTimeout(suggestTimeoutRef.current)
    }
  }, [ticker, fetchSuggestions])

  const hasQuery = ticker.trim().length >= 1

  function onTickerFocus() {
    if (hideSuggestionsRef.current) {
      clearTimeout(hideSuggestionsRef.current)
      hideSuggestionsRef.current = null
    }
    setShowSuggestions(true)
  }

  function onTickerBlur() {
    hideSuggestionsRef.current = setTimeout(() => setShowSuggestions(false), HIDE_SUGGESTIONS_DELAY_MS)
  }

  function selectSuggestion(symbol: string) {
    setTicker(symbol.toUpperCase())
    setShowSuggestions(false)
  }

  function validate(): string | null {
    const s = (ticker || "").trim().toUpperCase()
    if (!s) return "Please enter a ticker symbol."
    if (s.length > 15) return "Ticker symbol is too long."
    if (!/^[A-Z0-9.-]+$/i.test(s)) return "Please enter a valid ticker symbol (e.g. AAPL, MSFT)."
    return null
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    const err = validate()
    if (err) {
      onNotify("error", err)
      return
    }
    setLoading(true)
    try {
      const result = await createPrediction((ticker || "").trim().toUpperCase(), horizon)
      setTicker("")
      onCreated()
      onNotify("success", result.message)
    } catch (e) {
      onNotify("error", e instanceof Error ? e.message : "Failed to create prediction.")
    } finally {
      setLoading(false)
    }
  }

  return (
    <section className="create-section">
      <h2 style={{ width: "100%", textAlign: "center", margin: "0 0 0.5rem 0", fontSize: "1.1em" }}>Create Prediction</h2>
      <form onSubmit={handleSubmit} className="create-inner">
        <div className="ticker-autocomplete">
          <input
            type="text"
            placeholder="e.g. AAPL, MSFT"
            value={ticker}
            onChange={(e) => setTicker(e.target.value)}
            onFocus={onTickerFocus}
            onBlur={onTickerBlur}
            disabled={loading}
            aria-label="Ticker"
            aria-autocomplete="list"
            aria-expanded={showSuggestions && hasQuery && (suggestions.length > 0 || loadingSuggestions)}
            aria-controls="ticker-suggestions"
            id="ticker-input"
          />
          {showSuggestions && hasQuery && (
            <ul
              id="ticker-suggestions"
              className="ticker-suggestions"
              role="listbox"
              aria-labelledby="ticker-input"
            >
              {loadingSuggestions ? (
                <li className="ticker-suggestion ticker-suggestion--loading" role="option">Loading…</li>
              ) : suggestions.length === 0 ? (
                <li className="ticker-suggestion ticker-suggestion--empty" role="option">No symbols found</li>
              ) : (
                suggestions.map((sym) => (
                  <li
                    key={sym}
                    className="ticker-suggestion"
                    role="option"
                    onMouseDown={(e) => {
                      e.preventDefault()
                      selectSuggestion(sym)
                    }}
                  >
                    {sym}
                  </li>
                ))
              )}
            </ul>
          )}
        </div>
        <div>
          <select
            value={horizon}
            onChange={(e) => setHorizon(e.target.value)}
            disabled={loading}
            aria-label="Timeframe"
          >
            {horizons.map((h) => (
              <option key={h.value} value={h.value}>{h.label}</option>
            ))}
          </select>
        </div>
        <button type="submit" className="primary" disabled={loading} data-tooltip="Get prediction for the entered ticker and timeframe">
          {loading ? "…" : "Get Prediction"}
        </button>
      </form>
    </section>
  )
}
