/** Sort & filter pane for Predictions tab. See HANDOFF-CARD-DISPLAY § Sort and filter. */

import type {
  PredictionsFilters,
  ResultFilter,
  SourceFilter,
  DirectionFilter,
} from "./predictionFilterUtils"

export type SortByOption = "ticker" | "days_left" | "timeframe" | "confidence"

const SORT_LABELS: Record<SortByOption, string> = {
  ticker: "Ticker",
  days_left: "Days left",
  timeframe: "Timeframe",
  confidence: "Confidence",
}

const RESULT_OPTIONS: { value: ResultFilter; label: string }[] = [
  { value: "all", label: "All results" },
  { value: "pending", label: "Pending" },
  { value: "resolved", label: "Resolved" },
  { value: "correct", label: "Correct (✓)" },
  { value: "wrong", label: "Wrong (✗)" },
]

const SOURCE_OPTIONS: { value: SourceFilter; label: string }[] = [
  { value: "all", label: "All sources" },
  { value: "manual", label: "Manual" },
  { value: "best_trade", label: "Best Trade" },
]

const DIRECTION_OPTIONS: { value: DirectionFilter; label: string }[] = [
  { value: "all", label: "All directions" },
  { value: "call", label: "CALL" },
  { value: "put", label: "PUT" },
]

interface PredictionsSortFilterProps {
  sortBy: SortByOption
  onSortByChange: (value: SortByOption) => void
  filters: PredictionsFilters
  onFiltersChange: (f: PredictionsFilters) => void
  disabled?: boolean
  expandCollapseLabel?: string
  onExpandCollapseAll?: () => void
  /** When true, no border/box-shadow/background (e.g. inside card container). */
  inCard?: boolean
}

export function PredictionsSortFilter({
  sortBy,
  onSortByChange,
  filters,
  onFiltersChange,
  disabled = false,
  expandCollapseLabel,
  onExpandCollapseAll,
  inCard = false,
}: PredictionsSortFilterProps) {
  return (
    <section className={`sort-filter-pane${inCard ? " sort-filter-pane--in-card" : ""}`} aria-label="Sort and filter predictions">
      <div className="sort-filter-inner">
        <label htmlFor="predictions-sort-by" className="sort-filter-label">
          Sort by
        </label>
        <select
          id="predictions-sort-by"
          value={sortBy}
          onChange={(e) => onSortByChange(e.target.value as SortByOption)}
          disabled={disabled}
          aria-label="Sort predictions by"
          className="sort-filter-select"
        >
          {(Object.keys(SORT_LABELS) as SortByOption[]).map((key) => (
            <option key={key} value={key}>
              {SORT_LABELS[key]}
            </option>
          ))}
        </select>

        <span className="sort-filter-divider" aria-hidden />

        <label htmlFor="filter-result" className="sort-filter-label">
          Result
        </label>
        <select
          id="filter-result"
          value={filters.result}
          onChange={(e) => onFiltersChange({ ...filters, result: e.target.value as ResultFilter })}
          disabled={disabled}
          aria-label="Filter by result"
          className="sort-filter-select"
        >
          {RESULT_OPTIONS.map((o) => (
            <option key={o.value} value={o.value}>{o.label}</option>
          ))}
        </select>

        <label htmlFor="filter-source" className="sort-filter-label">
          Source
        </label>
        <select
          id="filter-source"
          value={filters.source}
          onChange={(e) => onFiltersChange({ ...filters, source: e.target.value as SourceFilter })}
          disabled={disabled}
          aria-label="Filter by source"
          className="sort-filter-select"
        >
          {SOURCE_OPTIONS.map((o) => (
            <option key={o.value} value={o.value}>{o.label}</option>
          ))}
        </select>

        <label htmlFor="filter-direction" className="sort-filter-label">
          Direction
        </label>
        <select
          id="filter-direction"
          value={filters.direction}
          onChange={(e) => onFiltersChange({ ...filters, direction: e.target.value as DirectionFilter })}
          disabled={disabled}
          aria-label="Filter by direction"
          className="sort-filter-select"
        >
          {DIRECTION_OPTIONS.map((o) => (
            <option key={o.value} value={o.value}>{o.label}</option>
          ))}
        </select>

        {expandCollapseLabel != null && onExpandCollapseAll != null && (
          <>
            <span className="sort-filter-divider" aria-hidden />
            <button type="button" onClick={onExpandCollapseAll} data-tooltip={expandCollapseLabel} className="sort-filter-expand-collapse">
              {expandCollapseLabel}
            </button>
          </>
        )}
      </div>
    </section>
  )
}
