/**
 * CENTRAL: User-facing error message from unknown throwable.
 * Use this in all catch blocks that show a toast or inline error.
 * See docs/CODEBASE-MAINTENANCE.md.
 *
 * @param e - Caught value (Error or unknown)
 * @param fallback - Message when e is not an Error or has no message
 * @returns String safe to show to the user
 */
export function getErrorMessage(e: unknown, fallback: string): string {
  if (e instanceof Error && e.message) return e.message
  return fallback
}

/**
 * Format a date string (YYYY-MM-DD) for chart x-axis: short form M/D/YY (e.g. 3/4/26).
 * Returns "" for empty or invalid input.
 */
export function formatChartDate(dateStr: string): string {
  if (!dateStr || typeof dateStr !== "string") return ""
  const s = dateStr.slice(0, 10)
  if (s.length !== 10) return ""
  const parts = s.split("-")
  if (parts.length !== 3) return ""
  const y = parts[0]
  const m = parts[1]
  const d = parts[2]
  if (!y || !m || !d) return ""
  const yy = y.length >= 2 ? y.slice(-2) : y
  const month = parseInt(m, 10)
  const day = parseInt(d, 10)
  if (Number.isNaN(month) || Number.isNaN(day)) return ""
  return `${month}/${day}/${yy}`
}
