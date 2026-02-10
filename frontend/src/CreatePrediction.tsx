/** Create Prediction form (outlined section): ticker, timeframe, Get Prediction. Success/error via onNotify (toast). */
import { useState, useEffect } from "react"
import type { HorizonOption } from "./types"
import { createPrediction, getHorizons } from "./api"
import type { ToastType } from "./Toast"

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
    getHorizons().then(setHorizons).catch(() => setHorizons([
      { label: "1 week", value: "1w" },
      { label: "2 weeks", value: "2w" },
      { label: "1 month", value: "1mo" },
      { label: "2 months", value: "2mo" },
      { label: "3 months", value: "3mo" },
    ]))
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
      onNotify("error", e instanceof Error ? e.message : "Failed to create prediction.")
    } finally {
      setLoading(false)
    }
  }

  return (
    <section className="create-section">
      <h2 style={{ width: "100%", textAlign: "center", margin: "0 0 0.5rem 0", fontSize: "1.1em" }}>Create Prediction</h2>
      <form onSubmit={handleSubmit} className="create-inner">
        <div>
          <input
            type="text"
            placeholder="e.g. AAPL, MSFT"
            value={ticker}
            onChange={(e) => setTicker(e.target.value)}
            disabled={loading}
            aria-label="Ticker"
          />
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
