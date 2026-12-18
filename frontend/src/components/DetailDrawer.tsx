import { useEffect, useId, useRef, type ReactNode } from 'react'
import { X } from 'lucide-react'

export default function DetailDrawer({ title, children, onDismiss, closeLabel = 'Close transaction details' }: {
  title: string
  closeLabel?: string
  children: ReactNode
  onDismiss: () => void
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  const titleId = useId()
  useEffect(() => {
    const modal = dialog.current
    const returnTarget = document.activeElement
    if (!modal) return
    modal.showModal()
    return () => {
      modal.close()
      if (returnTarget instanceof HTMLElement && returnTarget.isConnected) returnTarget.focus()
    }
  }, [])

  return (
    <dialog ref={dialog} className="workspace-drawer" aria-labelledby={titleId}
      onCancel={(event) => {
        event.preventDefault()
        onDismiss()
      }}>
      <header>
        <h2 id={titleId}>{title}</h2>
        <button type="button" className="workspace-icon-button" aria-label={closeLabel} onClick={onDismiss}>
          <X size={18} aria-hidden="true" />
        </button>
      </header>
      <div className="workspace-drawer-body">{children}</div>
    </dialog>
  )
}
