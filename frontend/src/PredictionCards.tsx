/** Predictions grouped by chosen sort; one scrollable row of cards per group. Expand/collapse per row. See HANDOFF-CARD-DISPLAY § Sort and filter. */
import { useMemo } from "react"
import type { DisplayRow } from "./types"
import type { SortByOption } from "./PredictionsSortFilter"
import { getGroupKey, getGroupKeys, compareWithinGroup } from "./predictionSortUtils"
import { PredictionCard } from "./PredictionCard"
import { ResolvedPredictionCard } from "./ResolvedPredictionCard"

export { getGroupKeys }

interface PredictionCardsProps {
  rows: DisplayRow[]
  symbolNames: Record<string, string>
  sortBy: SortByOption
  expandedGroups: Set<string>
  onToggleGroup: (key: string) => void
  onAdvanced: (id: number) => void
  onArchive: (id: number) => void
  onRemove: (id: number) => void
}

export function PredictionCards({
  rows,
  symbolNames,
  sortBy,
  expandedGroups,
  onToggleGroup,
  onAdvanced,
  onArchive,
  onRemove,
}: PredictionCardsProps) {
  const { groupKeys, byGroup } = useMemo(() => {
    const map = new Map<string, DisplayRow[]>()
    for (const row of rows) {
      const key = getGroupKey(row, sortBy)
      if (!map.has(key)) map.set(key, [])
      map.get(key)!.push(row)
    }
    for (const arr of map.values()) arr.sort(compareWithinGroup)
    const keys = getGroupKeys(rows, sortBy)
    return { groupKeys: keys, byGroup: map }
  }, [rows, sortBy])

  return (
    <section className="predictions-section">
      {groupKeys.map((groupKey) => (
        <GroupRow
          key={groupKey}
          groupKey={groupKey}
          sortBy={sortBy}
          symbolNames={symbolNames}
          cards={byGroup.get(groupKey) ?? []}
          expanded={expandedGroups.has(groupKey)}
          onToggle={() => onToggleGroup(groupKey)}
          onAdvanced={onAdvanced}
          onArchive={onArchive}
          onRemove={onRemove}
        />
      ))}
    </section>
  )
}

function GroupRow({
  groupKey,
  sortBy,
  symbolNames,
  cards,
  expanded,
  onToggle,
  onAdvanced,
  onArchive,
  onRemove,
}: {
  groupKey: string
  sortBy: SortByOption
  symbolNames: Record<string, string>
  cards: DisplayRow[]
  expanded: boolean
  onToggle: () => void
  onAdvanced: (id: number) => void
  onArchive: (id: number) => void
  onRemove: (id: number) => void
}) {
  const displayName = sortBy === "ticker" ? (symbolNames[groupKey] || groupKey) : null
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
        <span className="symbol-name">{displayName ?? groupKey}</span>
        {sortBy === "ticker" && <span className="symbol-ticker">({groupKey})</span>}
      </div>
      {expanded && (
        <div className="card-row-scroll">
          {cards.map((row) => {
            const resolved = (row.Result ?? "").trim() === "✓" || (row.Result ?? "").trim() === "✗"
            return resolved ? (
              <ResolvedPredictionCard
                key={row.id}
                row={row}
                onAdvanced={onAdvanced}
                onArchive={onArchive}
                onRemove={onRemove}
              />
            ) : (
              <PredictionCard
                key={row.id}
                row={row}
                onAdvanced={onAdvanced}
                onArchive={onArchive}
                onRemove={onRemove}
              />
            )
          })}
        </div>
      )}
    </div>
  )
}
