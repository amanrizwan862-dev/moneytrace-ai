import { Check, X } from 'lucide-react'

export function LoadingSkeleton({ label, chart = false }: { label: string; chart?: boolean }) {
  return (
    <div className={`workspace-loading${chart ? ' workspace-loading-chart' : ''}`} role="status">
      <span className="sr-only">{label}</span>
      <span aria-hidden="true" className="skeleton-line" />
      <span aria-hidden="true" className="skeleton-surface" />
      <span aria-hidden="true" className="skeleton-line skeleton-short" />
    </div>
  )
}

export function SuccessToast({ message, onDismiss }: { message: string; onDismiss: () => void }) {
  if (!message) return null
  return (
    <div className="workspace-toast">
      <Check size={18} aria-hidden="true" />
      <p role="status">{message}</p>
      <button type="button" className="workspace-icon-button" aria-label="Dismiss notification" onClick={onDismiss}>
        <X size={17} aria-hidden="true" />
      </button>
    </div>
  )
}
