/** Manual Prediction form (narrow floating section): ticker, timeframe, Predict. Success/error via onNotify (toast). */
import { useState, useEffect } from "react"
import type { HorizonOption } from "./types"
import { createPrediction, getHorizons, DEFAULT_HORIZONS } from "./api"
import type { ToastType } from "./Toast"
import { TickerInput } from "./TickerInput"
import { getErrorMessage } from "./utils"

interface CreatePredictionProps {
  onCreated: () => void
  onNotify: (type: ToastType, text: string) => void
}

export function CreatePrediction({ onCreated, onNotify }: CreatePredictionProps) {
  const [ticker, setTicker] = useState("")
  const [horizon, setHorizon] = useState("1mo")
  const [horizons, setHorizons] = useState<HorizonOption[]>([])
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    getHorizons().then(setHorizons).catch(() => setHorizons(DEFAULT_HORIZONS))
  }, [])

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
      onNotify("error", getErrorMessage(e, "Failed to create prediction."))
    } finally {
      setLoading(false)
    }
  }

  return (
    <section className="create-section" aria-labelledby="create-section-heading">
      <h2 id="create-section-heading" className="create-section-title">Manual Prediction</h2>
      <form onSubmit={handleSubmit} className="create-inner">
        <TickerInput
          value={ticker}
          onChange={setTicker}
          disabled={loading}
          id="ticker-input"
        />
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
        <button type="submit" className="primary" disabled={loading} data-tooltip="Predict for entered ticker and timeframe">
          {loading ? "…" : "Predict"}
        </button>
      </form>
    </section>
  )
}
