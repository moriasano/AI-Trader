/** Predictions grouped by symbol; one scrollable row of cards per symbol. Expand/collapse per row (▶/▼). */
import { useMemo } from "react"
import type { DisplayRow } from "./types"
import { PredictionCard } from "./PredictionCard"

interface PredictionCardsProps {
  rows: DisplayRow[]
  symbolNames: Record<string, string>
  expandedSymbols: Set<string>
  onToggleSymbol: (symbol: string) => void
  onAdvanced: (id: number) => void
  onArchive: (id: number) => void
  onRemove: (id: number) => void
}

export function PredictionCards({ rows, symbolNames, expandedSymbols, onToggleSymbol, onAdvanced, onArchive, onRemove }: PredictionCardsProps) {
  // Group rows by symbol; sort cards within each row by days remaining (sooner first)
  const bySymbol = useMemo(() => {
    const map = new Map<string, DisplayRow[]>()
    for (const row of rows) {
      const sym = row.symbol || "—"
      if (!map.has(sym)) map.set(sym, [])
      map.get(sym)!.push(row)
    }
    for (const arr of map.values()) {
      arr.sort((a, b) => {
        const da = a["Days remaining"]
        const db = b["Days remaining"]
        if (typeof da === "number" && typeof db === "number") return da - db
        if (typeof da === "number") return -1
        if (typeof db === "number") return 1
        return 0
      })
    }
    return map
  }, [rows])

  const symbols = useMemo(() => Array.from(bySymbol.keys()).sort(), [bySymbol])

  return (
    <section className="predictions-section">
      {symbols.map((symbol) => (
        <SymbolRow
          key={symbol}
          symbol={symbol}
          displayName={symbolNames[symbol] || symbol}
          cards={bySymbol.get(symbol)!}
          expanded={expandedSymbols.has(symbol)}
          onToggle={() => onToggleSymbol(symbol)}
          onAdvanced={onAdvanced}
          onArchive={onArchive}
          onRemove={onRemove}
        />
      ))}
    </section>
  )
}

function SymbolRow({
  symbol,
  displayName,
  cards,
  expanded,
  onToggle,
  onAdvanced,
  onArchive,
  onRemove,
}: {
  symbol: string
  displayName: string
  cards: DisplayRow[]
  expanded: boolean
  onToggle: () => void
  onAdvanced: (id: number) => void
  onArchive: (id: number) => void
  onRemove: (id: number) => void
}) {
  return (
    <div className="symbol-row">
      <div className="symbol-row-header">
        <span
          role="button"
          tabIndex={0}
          className="symbol-row-toggle"
          onClick={onToggle}
          onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onToggle() } }}
          aria-expanded={expanded}
          aria-label={expanded ? "Collapse row" : "Expand row"}
        >
          <span className="symbol-row-arrow" aria-hidden>{expanded ? "▼" : "▶"}</span>
        </span>
        <span className="symbol-name">{displayName}</span>
        <span className="symbol-ticker">({symbol})</span>
      </div>
      {expanded && (
        <div className="card-row-scroll">
          {cards.map((row) => (
            <PredictionCard
              key={row.id}
              row={row}
              onAdvanced={onAdvanced}
              onArchive={onArchive}
              onRemove={onRemove}
            />
          ))}
        </div>
      )}
    </div>
  )
}

