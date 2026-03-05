/** Footer: Refresh, Backfill. Expand/Collapse is in the Predictions sort/filter; View Archived is in the Performance widget. All buttons use data-tooltip for hover tooltips. */
interface FooterProps {
  onRefresh: () => void
  onBackfill: () => void
  refreshing: boolean
  backfilling: boolean
}

export function Footer({ onRefresh, onBackfill, refreshing, backfilling }: FooterProps) {
  return (
    <footer className="footer">
      <button type="button" onClick={onRefresh} disabled={refreshing} aria-label="Refresh data and recalculate" data-tooltip="Refresh data and resolve past-due predictions">
        {refreshing ? "Refreshing…" : "Refresh"}
      </button>
      <button type="button" onClick={onBackfill} disabled={backfilling} data-tooltip="Backfill strike (point-in-time) and missing snapshot days for all predictions">
        {backfilling ? "Backfilling…" : "Backfill"}
      </button>
    </footer>
  )
}
