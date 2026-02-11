/** Footer: Expand all / Collapse all, View Archived, Analytics, Refresh, Backfill. All buttons use data-tooltip for hover tooltips. */
interface FooterProps {
  onViewArchived: () => void
  onAnalytics: () => void
  onRefresh: () => void
  onBackfill: () => void
  refreshing: boolean
  backfilling: boolean
  expandCollapseLabel?: string
  onExpandCollapseAll?: () => void
}

export function Footer({ onViewArchived, onAnalytics, onRefresh, onBackfill, refreshing, backfilling, expandCollapseLabel, onExpandCollapseAll }: FooterProps) {
  return (
    <footer className="footer">
      {expandCollapseLabel != null && onExpandCollapseAll != null && (
        <button type="button" onClick={onExpandCollapseAll} data-tooltip={expandCollapseLabel}>
          {expandCollapseLabel}
        </button>
      )}
      <button type="button" onClick={onViewArchived} data-tooltip="View archived predictions">View Archived</button>
      <button type="button" onClick={onAnalytics} data-tooltip="View analytics and accuracy">Analytics</button>
      <button type="button" onClick={onRefresh} disabled={refreshing} aria-label="Refresh data and recalculate" data-tooltip="Refresh data and resolve past-due predictions">
        {refreshing ? "Refreshing…" : "Refresh"}
      </button>
      <button type="button" onClick={onBackfill} disabled={backfilling} data-tooltip="Backfill strike (point-in-time) and missing snapshot days for all predictions">
        {backfilling ? "Backfilling…" : "Backfill"}
      </button>
    </footer>
  )
}
