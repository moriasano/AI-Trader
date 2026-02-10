/** Shared ticker input with autocomplete (Predictions-style). Used by Create Prediction and Best Trade watchlist. */
import { useState, useEffect, useRef, useCallback } from "react"
import { searchSymbols } from "./api"

const SUGGEST_DEBOUNCE_MS = 200
const HIDE_SUGGESTIONS_DELAY_MS = 200

export interface TickerInputProps {
  value: string
  onChange: (value: string) => void
  disabled?: boolean
  placeholder?: string
  id?: string
  "aria-label"?: string
}

export function TickerInput({
  value,
  onChange,
  disabled = false,
  placeholder = "e.g. AAPL, MSFT",
  id = "ticker-input",
  "aria-label": ariaLabel = "Ticker",
}: TickerInputProps) {
  const [suggestions, setSuggestions] = useState<string[]>([])
  const [showSuggestions, setShowSuggestions] = useState(false)
  const [loadingSuggestions, setLoadingSuggestions] = useState(false)
  const suggestTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null)
  const hideSuggestionsRef = useRef<ReturnType<typeof setTimeout> | null>(null)

  const fetchSuggestions = useCallback((query: string) => {
    setLoadingSuggestions(true)
    searchSymbols(query, 15)
      .then((res) => setSuggestions(res.symbols || []))
      .catch(() => setSuggestions([]))
      .finally(() => setLoadingSuggestions(false))
  }, [])

  useEffect(() => {
    if (suggestTimeoutRef.current) clearTimeout(suggestTimeoutRef.current)
    const q = value.trim()
    if (q.length === 0) {
      setSuggestions([])
      setLoadingSuggestions(false)
      return
    }
    suggestTimeoutRef.current = setTimeout(() => {
      fetchSuggestions(value)
    }, SUGGEST_DEBOUNCE_MS)
    return () => {
      if (suggestTimeoutRef.current) clearTimeout(suggestTimeoutRef.current)
    }
  }, [value, fetchSuggestions])

  const hasQuery = value.trim().length >= 1

  function onFocus() {
    if (hideSuggestionsRef.current) {
      clearTimeout(hideSuggestionsRef.current)
      hideSuggestionsRef.current = null
    }
    setShowSuggestions(true)
  }

  function onBlur() {
    hideSuggestionsRef.current = setTimeout(() => setShowSuggestions(false), HIDE_SUGGESTIONS_DELAY_MS)
  }

  function selectSuggestion(symbol: string) {
    onChange(symbol.toUpperCase())
    setShowSuggestions(false)
  }

  const listboxId = id ? `${id}-suggestions` : "ticker-suggestions"

  return (
    <div className="ticker-autocomplete">
      <input
        type="text"
        placeholder={placeholder}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        onFocus={onFocus}
        onBlur={onBlur}
        disabled={disabled}
        aria-label={ariaLabel}
        aria-autocomplete="list"
        aria-expanded={showSuggestions && hasQuery && (suggestions.length > 0 || loadingSuggestions)}
        aria-controls={listboxId}
        id={id}
        autoComplete="off"
      />
      {showSuggestions && hasQuery && (
        <ul
          id={listboxId}
          className="ticker-suggestions"
          role="listbox"
          aria-labelledby={id}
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
  )
}
