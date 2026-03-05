/** Footer: Expand all / Collapse all, Refresh, Backfill. View Archived is in the Performance widget on Predictions tab. All buttons use data-tooltip for hover tooltips. */
interface FooterProps {
  onRefresh: () => void
  onBackfill: () => void
  refreshing: boolean
  backfilling: boolean
  expandCollapseLabel?: string
  onExpandCollapseAll?: () => void
}

export function Footer({ onRefresh, onBackfill, refreshing, backfilling, expandCollapseLabel, onExpandCollapseAll }: FooterProps) {
  return (
    <footer className="footer">
      {expandCollapseLabel != null && onExpandCollapseAll != null && (
        <button type="button" onClick={onExpandCollapseAll} data-tooltip={expandCollapseLabel}>
          {expandCollapseLabel}
        </button>
      )}
      <button type="button" onClick={onRefresh} disabled={refreshing} aria-label="Refresh data and recalculate" data-tooltip="Refresh data and resolve past-due predictions">
        {refreshing ? "Refreshing…" : "Refresh"}
      </button>
      <button type="button" onClick={onBackfill} disabled={backfilling} data-tooltip="Backfill strike (point-in-time) and missing snapshot days for all predictions">
        {backfilling ? "Backfilling…" : "Backfill"}
      </button>
    </footer>
  )
}
