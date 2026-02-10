import { useMemo } from "react"
import type { DisplayRow } from "./types"
import { PredictionCard } from "./PredictionCard"

interface PredictionCardsProps {
  rows: DisplayRow[]
  expandAll: boolean
  onExpandAllChange: (v: boolean) => void
  onAdvanced: (id: number) => void
  onArchive: (id: number) => void
  onRemove: (id: number) => void
}

export function PredictionCards({ rows, expandAll, onExpandAllChange, onAdvanced, onArchive, onRemove }: PredictionCardsProps) {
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
      <div className="expand-all">
        <input
          type="checkbox"
          id="expand-all"
          checked={expandAll}
          onChange={(e) => onExpandAllChange(e.target.checked)}
        />
        <label htmlFor="expand-all">Expand all</label>
      </div>
      {symbols.map((symbol) => (
        <SymbolRow
          key={symbol}
          symbol={symbol}
          cards={bySymbol.get(symbol)!}
          expanded={expandAll}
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
  cards,
  expanded,
  onAdvanced,
  onArchive,
  onRemove,
}: {
  symbol: string
  cards: DisplayRow[]
  expanded: boolean
  onAdvanced: (id: number) => void
  onArchive: (id: number) => void
  onRemove: (id: number) => void
}) {
  return (
    <div className="symbol-row">
      <label>
        <span className="symbol-name">{symbol}</span>
      </label>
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

