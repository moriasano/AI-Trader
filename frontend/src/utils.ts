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
