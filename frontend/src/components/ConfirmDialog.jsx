import { Trash2 } from 'lucide-react'
import Modal from './Modal.jsx'

export default function ConfirmDialog({
  open,
  title = 'Підтвердження видалення',
  description,
  onClose,
  onConfirm,
  busy = false,
  error = '',
}) {
  return (
    <Modal
      open={open}
      title={title}
      onClose={onClose}
      busy={busy}
    >
      <div className="confirm-content">
        <div className="confirm-icon">
          <Trash2 size={26} />
        </div>

        <p>{description}</p>

        <span className="confirm-warning">
          Цю дію неможливо скасувати.
        </span>
      </div>

      {error && (
        <div className="alert alert-error" role="alert">
          {error}
        </div>
      )}

      <div className="modal-actions">
        <button
          type="button"
          className="button button-secondary"
          onClick={onClose}
          disabled={busy}
          autoFocus
        >
          Скасувати
        </button>

        <button
          type="button"
          className="button button-danger"
          onClick={onConfirm}
          disabled={busy}
        >
          <Trash2 size={16} />

          {busy ? 'Видалення...' : 'Видалити'}
        </button>
      </div>
    </Modal>
  )
}