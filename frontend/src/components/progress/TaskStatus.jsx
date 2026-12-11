import { useState } from 'react'
import { History } from 'lucide-react'

import { useAuth } from '../../context/useAuth.js'
import { progressApi, TASK_STATUSES, getStatusLabel } from '../../api/progress.js'

import Modal from '../Modal.jsx'
import { usePlanProgress } from './progressContext.js'

import '../../styles/progress.css'

function formatDateTime(value) {
  if (!value) {
    return ''
  }

  return new Date(value).toLocaleString('uk-UA', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

// Статус виконання навчального завдання з можливістю зміни.
// Дані надходять із Progress Service через ProgressSyncProvider.
export default function TaskStatus({ taskId, taskTitle }) {
  const { token } = useAuth()
  const progress = usePlanProgress()

  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  const [historyOpen, setHistoryOpen] = useState(false)
  const [history, setHistory] = useState([])
  const [historyLoading, setHistoryLoading] = useState(false)
  const [historyError, setHistoryError] = useState('')

  // Компонент використовується лише всередині навчального плану
  if (!progress) {
    return null
  }

  const tracked = progress.trackedTasks.get(taskId)

  if (!tracked) {
    return (
      <span
        className="progress-status-pill progress-status-unknown"
        title={progress.error || 'Синхронізація з Progress Service'}
      >
        {progress.syncing ? 'Синхронізація...' : 'Статус недоступний'}
      </span>
    )
  }

  async function handleChange(event) {
    const status = event.target.value

    setSaving(true)
    setError('')

    try {
      await progress.changeStatus(taskId, status)
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setSaving(false)
    }
  }

  async function openHistory() {
    setHistoryOpen(true)
    setHistoryLoading(true)
    setHistoryError('')

    try {
      const items = await progressApi.getStatusHistory(token, taskId)
      setHistory([...items].reverse())
    } catch (requestError) {
      setHistoryError(requestError.message)
    } finally {
      setHistoryLoading(false)
    }
  }

  return (
    <div className="progress-task-status">

      <div className="progress-task-status-row">

        <select
          className={`progress-status-select progress-status-${tracked.status}`}
          value={tracked.status}
          onChange={handleChange}
          disabled={saving || progress.syncing}
          aria-label={`Статус завдання «${taskTitle}»`}
          title={error || 'Змінити статус виконання'}
        >
          {TASK_STATUSES.map((item) => (
            <option key={item.code} value={item.code}>
              {item.label}
            </option>
          ))}
        </select>

        <button
          type="button"
          className="icon-button"
          title="Історія зміни статусу"
          aria-label="Історія зміни статусу"
          onClick={openHistory}
        >
          <History size={15} />
        </button>

      </div>

      {error && (
        <span className="progress-inline-error" role="alert">
          {error}
        </span>
      )}

      {historyOpen && (
        <Modal
          open={historyOpen}
          title="Історія зміни статусу"
          description={taskTitle}
          onClose={() => setHistoryOpen(false)}
        >
          {historyLoading && (
            <p className="structure-caption" role="status">
              Завантаження історії...
            </p>
          )}

          {historyError && (
            <div className="alert alert-error" role="alert">
              {historyError}
            </div>
          )}

          {!historyLoading && !historyError && (
            <ol className="progress-history">
              {history.map((item) => (
                <li key={item.history_id}>
                  <span className={`progress-status-pill progress-status-${item.new_status}`}>
                    {getStatusLabel(item.new_status)}
                  </span>

                  <span className="progress-history-meta">
                    {item.old_status
                      ? `з «${getStatusLabel(item.old_status)}»`
                      : 'додано до відстеження'}
                    {' · '}
                    {formatDateTime(item.changed_at)}
                  </span>
                </li>
              ))}
            </ol>
          )}
        </Modal>
      )}

    </div>
  )
}
