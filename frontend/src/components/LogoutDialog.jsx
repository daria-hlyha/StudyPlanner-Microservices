import { useRef, useState } from 'react'
import { LogOut, X } from 'lucide-react'

import { useAuth } from '../context/useAuth.js'

export default function LogoutDialog() {
  const { logout } = useAuth()

  const dialogRef = useRef(null)

  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')

  function openDialog() {
    setError('')
    dialogRef.current?.showModal()
  }

  function closeDialog() {
    if (!submitting) {
      dialogRef.current?.close()
    }
  }

  async function handleLogout() {
    setSubmitting(true)
    setError('')

    try {
      await logout()

      dialogRef.current?.close()
    } catch (error) {
      setError(error.message)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <>
      <button
        type="button"
        className="button button-secondary sidebar-logout"
        onClick={openDialog}
      >
        <LogOut size={17} />
        Вийти із системи
      </button>

      <dialog
        ref={dialogRef}
        className="logout-dialog"
        aria-labelledby="logout-title"
        aria-describedby="logout-description"
        onCancel={(event) => {
          if (submitting) {
            event.preventDefault()
          }
        }}
      >
        <button
          type="button"
          className="dialog-close"
          aria-label="Закрити вікно"
          onClick={closeDialog}
          disabled={submitting}
        >
          <X size={19} />
        </button>

        <div className="logout-dialog-icon">
          <LogOut size={24} />
        </div>

        <h2 id="logout-title">
          Вийти із системи?
        </h2>

        <p id="logout-description">
          Ви завершите поточну сесію.
          Ваші збережені навчальні дані
          залишаться доступними після повторного входу.
        </p>

        {error && (
          <div className="alert alert-error" role="alert">
            {error}
          </div>
        )}

        <div className="dialog-actions">
          <button
            type="button"
            className="button button-secondary"
            onClick={closeDialog}
            disabled={submitting}
            autoFocus
          >
            Залишитися
          </button>

          <button
            type="button"
            className="button button-danger"
            onClick={handleLogout}
            disabled={submitting}
          >
            <LogOut size={16} />

            {submitting ? 'Вихід...' : 'Вийти'}
          </button>
        </div>
      </dialog>
    </>
  )
}