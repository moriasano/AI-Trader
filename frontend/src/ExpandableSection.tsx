/** Reusable expandable/collapsible section: header with title, optional summary, chevron; toggles content. */
import { useState } from "react"

export interface ExpandableSectionProps {
  /** Section title (e.g. "Watchlist") */
  title: string
  /** Optional summary shown next to title (e.g. "3 symbols"); when undefined, no count is shown */
  summary?: string
  /** Whether the section is expanded by default */
  defaultExpanded?: boolean
  /** Whether the section can be toggled (if false, always expanded and no toggle) */
  collapsible?: boolean
  children: React.ReactNode
}

export function ExpandableSection({
  title,
  summary,
  defaultExpanded = false,
  collapsible = true,
  children,
}: ExpandableSectionProps) {
  const [expanded, setExpanded] = useState(defaultExpanded)

  const toggle = () => {
    if (collapsible) setExpanded((e) => !e)
  }

  const isExpanded = !collapsible || expanded

  return (
    <div className="expandable-section">
      {collapsible ? (
        <button
          type="button"
          className="expandable-section-header"
          onClick={toggle}
          aria-expanded={isExpanded}
          aria-controls="expandable-section-body"
          id="expandable-section-toggle"
        >
          <span className="expandable-section-chevron" aria-hidden>
            {isExpanded ? "▼" : "▶"}
          </span>
          <span className="expandable-section-title">{title}</span>
          {summary != null && summary !== "" && (
            <span className="expandable-section-summary">{summary}</span>
          )}
        </button>
      ) : (
        <div className="expandable-section-header expandable-section-header--static">
          <span className="expandable-section-title">{title}</span>
          {summary != null && summary !== "" && (
            <span className="expandable-section-summary">{summary}</span>
          )}
        </div>
      )}
      {isExpanded && (
        <div id="expandable-section-body" className="expandable-section-body" aria-labelledby="expandable-section-toggle">
          {children}
        </div>
      )}
    </div>
  )
}
