/** Toast notifications: fixed top-right, 3s auto-dismiss. success = yellow, error = red, warning = orange. Used via notify() from App. */
import { useEffect } from "react"

export type ToastType = "success" | "error" | "warning"

export interface ToastItem {
  id: number
  type: ToastType
  text: string
}

const DISPLAY_MS = 3000 // auto-dismiss after 3 seconds

interface ToastBarProps {
  toasts: ToastItem[]
  onDismiss: (id: number) => void
}

export function ToastBar({ toasts, onDismiss }: ToastBarProps) {
  return (
    <div className="toast-container" aria-live="polite">
      {toasts.map((t) => (
        <ToastBubble key={t.id} item={t} onDismiss={() => onDismiss(t.id)} />
      ))}
    </div>
  )
}

function ToastBubble({ item, onDismiss }: { item: ToastItem; onDismiss: () => void }) {
  useEffect(() => {
    const t = setTimeout(onDismiss, DISPLAY_MS)
    return () => clearTimeout(t)
  }, [onDismiss])

  return (
    <div className={`toast-bubble toast-bubble--${item.type}`} role="alert">
      {item.text}
    </div>
  )
}
