/**
 * Unified performance widget: summary (resolved count, accuracy %) + accuracy-over-time chart.
 * Used at top of Predictions (scope=all) and Best Trade (scope=best_trade). "Analytics" opens Analytics modal.
 * See ACCURACY-OVER-TIME-PLAN.md.
 */
import { useCallback, useEffect, useState } from "react"
import {
  LineChart as RechartsLineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from "recharts"
import { getAnalytics, getAccuracyOverTime } from "./api"
import type { Analytics } from "./types"
import type { ToastType } from "./Toast"
import { getErrorMessage, formatChartDate } from "./utils"

const CHART_DAYS = 90

interface PerformanceWidgetProps {
  /** "all" for Predictions tab, "best_trade" for Best Trade tab. */
  scope: "all" | "best_trade"
  onOpenAnalytics: () => void
  onNotify?: (type: ToastType, text: string) => void
  /** Optional second button (e.g. "Archive" on Predictions, "View log" on Best Trade); shown next to Analytics, centered. */
  secondaryButton?: { label: string; onClick: () => void; tooltip?: string }
  /** When set, shown as larger heading on same line as Accuracy summary (e.g. "Performance"). */
  title?: string
}

export function PerformanceWidget({
  scope,
  onOpenAnalytics,
  onNotify,
  secondaryButton,
  title,
}: PerformanceWidgetProps) {
  const [analytics, setAnalytics] = useState<Analytics | null>(null)
  const [points, setPoints] = useState<{ date: string; accuracy_pct: number; total_resolved: number; correct: number }[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(() => {
    setLoading(true)
    setError(null)
    const source = scope === "best_trade" ? "best_trade_log" : "all"
    Promise.all([getAnalytics(), getAccuracyOverTime({ days: CHART_DAYS, source })])
      .then(([a, r]) => {
        setAnalytics(a)
        setPoints(r.points ?? [])
      })
      .catch((e) => {
        const msg = getErrorMessage(e, "Failed to load performance")
        setError(msg)
        onNotify?.("error", msg)
      })
      .finally(() => setLoading(false))
  }, [scope, onNotify])

  useEffect(() => {
    load()
  }, [load])

  const acc = scope === "best_trade" ? analytics?.accuracy_best_trade_log : analytics?.accuracy
  const totalResolved = acc?.total_resolved ?? 0
  const accuracyPct = acc?.accuracy_pct ?? 0
  const correct = acc?.correct ?? 0

  return (
    <section className="performance-widget" aria-label="Performance">
      {loading && <p className="performance-widget-loading">Loading…</p>}
      {!loading && error && (
        <p className="empty-state-hint performance-widget-error">{error}</p>
      )}
      {!loading && !error && (
        <>
          <div className="performance-widget-header">
            {title && <h2 className="performance-widget-title">{title}</h2>}
            <span className="performance-widget-summary-inline">
              {totalResolved > 0 ? (
                <>Accuracy <strong>{accuracyPct}%</strong> ({correct} of {totalResolved})</>
              ) : (
                <>Accuracy —</>
              )}
            </span>
          </div>
          {points.length > 0 ? (
            <div className="chart-placeholder performance-widget-chart" style={{ minHeight: 200 }}>
              <ResponsiveContainer width="100%" height={200}>
                <RechartsLineChart data={points} margin={{ top: 8, right: 8, left: 8, bottom: 8 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--color-border)" />
                  <XAxis
                    dataKey="date"
                    tick={{ fontSize: 11 }}
                    tickFormatter={(v) => (v ? formatChartDate(String(v)) : "")}
                  />
                  <YAxis
                    domain={[0, 100]}
                    tick={{ fontSize: 11 }}
                    tickFormatter={(v) => `${v}%`}
                  />
                  <Tooltip
                    contentStyle={{ fontSize: "12px" }}
                    labelFormatter={(label) => `Date: ${label ? formatChartDate(String(label)) : ""}`}
                    formatter={(value: number | undefined, _name, props) => {
                      const p = props?.payload
                      if (p && typeof value === "number") {
                        return [`${value}% (${p.correct}/${p.total_resolved})`, "Accuracy"]
                      }
                      return [value != null ? `${value}%` : "—", "Accuracy"]
                    }}
                  />
                  <Line
                    type="monotone"
                    dataKey="accuracy_pct"
                    stroke="var(--chart-confidence)"
                    strokeWidth={2}
                    dot={false}
                    name="Accuracy"
                  />
                </RechartsLineChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <p className="empty-state-hint performance-widget-empty">
              No resolved predictions yet. Accuracy over time will appear as predictions resolve.
            </p>
          )}
          <div className="performance-widget-actions">
            {secondaryButton && (
              <button type="button" className="button-sm" onClick={secondaryButton.onClick} data-tooltip={secondaryButton.tooltip ?? secondaryButton.label}>
                {secondaryButton.label}
              </button>
            )}
            <button type="button" className="button-sm" onClick={onOpenAnalytics} data-tooltip="View analytics and accuracy">
              Analytics
            </button>
          </div>
        </>
      )}
    </section>
  )
}
