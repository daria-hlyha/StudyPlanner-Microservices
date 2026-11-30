import { useEffect, useRef } from 'react'
import { X } from 'lucide-react'

export default function Modal({
  open,
  title,
  description,
  onClose,
  children,
  busy = false,
  wide = false,
}) {
  const dialogRef = useRef(null)

  useEffect(() => {
    const dialog = dialogRef.current

    if (!dialog) {
      return
    }

    if (open && !dialog.open) {
      dialog.showModal()
    }

    if (!open && dialog.open) {
      dialog.close()
    }
  }, [open])

  function handleClose() {
    if (!busy) {
      onClose()
    }
  }

  function handleCancel(event) {
    event.preventDefault()
    handleClose()
  }

  return (
    <dialog
      ref={dialogRef}
      className={
        `workspace-modal${wide ? ' workspace-modal-wide' : ''}`
      }
      onCancel={handleCancel}
      aria-label={title}
    >
      <div className="modal-header">
        <div className="modal-heading">
          <h2>{title}</h2>

          {description && (
            <p>{description}</p>
          )}
        </div>

        <button
          type="button"
          className="icon-button modal-close"
          onClick={handleClose}
          disabled={busy}
          aria-label="Закрити вікно"
        >
          <X size={20} />
        </button>
      </div>

      <div className="modal-content">
        {children}
      </div>
    </dialog>
  )
}