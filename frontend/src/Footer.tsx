interface FooterProps {
  onViewArchived: () => void
  onAnalytics: () => void
  onRefresh: () => void
  onBackfill: () => void
  refreshing: boolean
  backfilling: boolean
}

export function Footer({ onViewArchived, onAnalytics, onRefresh, onBackfill, refreshing, backfilling }: FooterProps) {
  return (
    <footer className="footer">
      <button type="button" onClick={onViewArchived}>View Archived</button>
      <button type="button" onClick={onAnalytics}>Analytics</button>
      <button type="button" onClick={onRefresh} disabled={refreshing} aria-label="Refresh data and recalculate">
        {refreshing ? "Refreshing…" : "Refresh"}
      </button>
      <button type="button" onClick={onBackfill} disabled={backfilling}>
        {backfilling ? "Backfilling…" : "Backfill"}
      </button>
    </footer>
  )
}
