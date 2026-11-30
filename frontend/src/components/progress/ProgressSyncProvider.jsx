import { useCallback, useEffect, useMemo, useState } from 'react'

import { useAuth } from '../../context/useAuth.js'
import { progressApi } from '../../api/progress.js'

import { ProgressContext } from './progressContext.js'
import { syncPlanTasks } from './progressSync.js'

// Синхронізує завдання навчального плану з Progress Service
// і надає їхні статуси компонентам плану (TaskStatus, PlanProgress).
export default function ProgressSyncProvider({ structure, children }) {
  const { token } = useAuth()

  const [trackedTasks, setTrackedTasks] = useState(() => new Map())
  const [syncing, setSyncing] = useState(true)
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)

  // Лічильник змін: компоненти прогресу перезавантажують показники
  const [version, setVersion] = useState(0)

  useEffect(() => {
    let active = true

    syncPlanTasks(token, structure)
      .then((tasks) => {
        if (active) {
          setTrackedTasks(tasks)
          setError('')
          setVersion((previous) => previous + 1)
        }
      })
      .catch((requestError) => {
        if (active) {
          setError(
            `Не вдалося синхронізувати завдання з Progress Service. ${requestError.message}`
          )
        }
      })
      .finally(() => {
        if (active) {
          setSyncing(false)
        }
      })

    return () => {
      active = false
    }
  }, [token, structure, attempt])

  const retry = useCallback(() => {
    setSyncing(true)
    setError('')
    setAttempt((previous) => previous + 1)
  }, [])

  // Зміна статусу: зберігається лише після успішної відповіді сервера
  const changeStatus = useCallback(async (taskId, status) => {
    const result = await progressApi.updateStatus(token, taskId, status)

    setTrackedTasks((previous) => {
      const next = new Map(previous)
      next.set(taskId, result.task)
      return next
    })
    setVersion((previous) => previous + 1)

    return result
  }, [token])

  const value = useMemo(() => ({
    planId: structure.plan.id,
    trackedTasks,
    syncing,
    error,
    version,
    retry,
    changeStatus,
  }), [structure.plan.id, trackedTasks, syncing, error, version, retry, changeStatus])

  return (
    <ProgressContext.Provider value={value}>
      {children}
    </ProgressContext.Provider>
  )
}
