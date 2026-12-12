
import { useCallback, useEffect, useMemo, useState } from 'react'

import { useAuth } from '../../context/useAuth.js'
import { progressApi } from '../../api/progress.js'

import { ProgressContext } from './progressContext.js'
import { syncPlanTasks } from './progressSync.js'

// Отримання статусів навчальних завдань
// із мікросервісу Progress Service.
export default function ProgressSyncProvider({ structure, children }) {
  const { token } = useAuth()

  const [trackedTasks, setTrackedTasks] = useState(() => new Map())
  const [syncing, setSyncing] = useState(true)
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)

  // Лічильник змін для оновлення показників прогресу.
  const [version, setVersion] = useState(0)

  useEffect(() => {
    let active = true

    Promise.resolve()
      .then(() => {
        if (!active) {
          return new Map()
        }

        setSyncing(true)
        setError('')

        return syncPlanTasks(
          token,
          structure,
          () => active
        )
      })
      .then((tasks) => {
        if (active) {
          setTrackedTasks(tasks)
          setError('')
          setVersion((previous) => previous + 1)
        }
      })
      .catch((requestError) => {
        if (active) {
          setTrackedTasks(new Map())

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

  // Повторне отримання актуальних статусів.
  const retry = useCallback(() => {
    setSyncing(true)
    setError('')
    setAttempt((previous) => previous + 1)
  }, [])

  // Зміна статусу залишається відповідальністю Progress Service.
  const changeStatus = useCallback(async (taskId, status) => {
    const result = await progressApi.updateStatus(
      token,
      taskId,
      status
    )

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
  }), [
    structure.plan.id,
    trackedTasks,
    syncing,
    error,
    version,
    retry,
    changeStatus,
  ])

  return (
    <ProgressContext.Provider value={value}>
      {children}
    </ProgressContext.Provider>
  )
}
