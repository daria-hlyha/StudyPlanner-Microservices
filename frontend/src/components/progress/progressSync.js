import { progressApi } from '../../api/progress.js'
import { studyPlanApi } from '../../api/studyPlan.js'


// Режим асинхронної синхронізації через RabbitMQ
export const RABBITMQ_SYNC_ENABLED =
  import.meta.env.VITE_RABBITMQ_SYNC_ENABLED === 'true'

const SYNC_RETRY_DELAY = 1000
const SYNC_MAX_ATTEMPTS = 15

// Синхронізація навчальних завдань Study Plan Service з Progress Service.
//
// Власником завдань є Study Plan Service, а Progress Service зберігає
// лише записи відстеження з тими самими ідентифікаторами (task_id).
// Функція порівнює обидва списки та:
//   - реєструє нові та раніше створені завдання (без дублювання);
//   - оновлює назву, тип, номер, модуль і дисципліну після редагування;
//   - видаляє записи відстеження завдань, яких більше немає в плані.
// Статуси та історія змін під час синхронізації не змінюються.

const SYNC_FIELDS = [
  'plan_id',
  'module_id',
  'subject_id',
  'task_type',
  'task_number',
  'title',
]

// Дані завдання у форматі Progress Service
function toTrackedData(task, planId, modulesById) {
  const module = task.module_id ? modulesById.get(task.module_id) : null

  return {
    plan_id: planId,
    module_id: task.module_id ?? null,
    subject_id: task.subject_id ?? module?.subject_id ?? null,
    task_type: task.task_type ?? null,
    task_number: task.task_number ?? null,
    title: task.title,
  }
}

function getChanges(tracked, expected) {
  const changes = {}

  SYNC_FIELDS.forEach((field) => {
    if ((tracked[field] ?? null) !== (expected[field] ?? null)) {
      changes[field] = expected[field]
    }
  })

  return changes
}



// Отримання завдань, синхронізованих через RabbitMQ.
// Frontend не створює, не оновлює та не видаляє
// записи відстеження в Progress Service.
async function loadRabbitMQTasks(token, structure, isActive) {
  const planId = structure.plan.id

  const modulesById = new Map(
    structure.modules.map((module) => [module.id, module])
  )

  const expected = new Map(
    structure.tasks.map((task) => [
      task.id,
      toTrackedData(task, planId, modulesById),
    ])
  )

  for (let attempt = 0; attempt < SYNC_MAX_ATTEMPTS; attempt += 1) {
    if (!isActive()) {
      return new Map()
    }

    const trackedList = await progressApi.getAllTasks(
      token,
      { plan_id: planId }
    )

    if (!isActive()) {
      return new Map()
    }

    const tracked = new Map(
      trackedList.map((item) => [item.task_id, item])
    )

    const synchronized =
      tracked.size === expected.size &&
      [...expected.entries()].every(([taskId, data]) => {
        const current = tracked.get(taskId)

        return (
          current &&
          Object.keys(getChanges(current, data)).length === 0
        )
      })

    if (synchronized) {
      return tracked
    }

    // RabbitMQ може ще обробляти інтеграційні повідомлення.
    if (attempt < SYNC_MAX_ATTEMPTS - 1) {
      await new Promise((resolve) => {
        setTimeout(resolve, SYNC_RETRY_DELAY)
      })
    }
  }

  throw new Error(
    'Синхронізація через RabbitMQ ще не завершена. Спробуйте оновити прогрес.'
  )
}


// Повертає завдання плану з Progress Service у вигляді Map(task_id -> запис)
export async function syncPlanTasks(
  token,
  structure,
  isActive = () => true
) {
  if (RABBITMQ_SYNC_ENABLED) {
    return loadRabbitMQTasks(token, structure, isActive)
  }
  const planId = structure.plan.id
  const modulesById = new Map(
    structure.modules.map((module) => [module.id, module])
  )

  const expected = new Map(
    structure.tasks.map((task) => [
      task.id,
      toTrackedData(task, planId, modulesById),
    ])
  )

  const trackedList = await progressApi.getAllTasks(token, { plan_id: planId })
  const tracked = new Map(trackedList.map((item) => [item.task_id, item]))

  const operations = []

  // Нові завдання та завдання, створені до підключення Progress Service
  expected.forEach((data, taskId) => {
    const current = tracked.get(taskId)

    if (!current) {
      operations.push(
        progressApi.trackTask(token, { task_id: taskId, ...data })
          .catch((error) => {
            // Завдання вже відстежується (наприклад, раніше було в іншому плані)
            if (error.status === 409) {
              return progressApi.updateTask(token, taskId, data)
            }
            throw error
          })
      )
      return
    }

    // Актуалізація даних після редагування завдання
    const changes = getChanges(current, data)

    if (Object.keys(changes).length > 0) {
      operations.push(progressApi.updateTask(token, taskId, changes))
    }
  })

  // Узгоджене видалення: завдання вилучено з навчального плану
  tracked.forEach((_, taskId) => {
    if (!expected.has(taskId)) {
      operations.push(
        progressApi.untrackTask(token, taskId).catch((error) => {
          if (error.status !== 404) {
            throw error
          }
        })
      )
    }
  })

  const results = await Promise.allSettled(operations)
  const failed = results.find((result) => result.status === 'rejected')

  if (failed) {
    throw failed.reason
  }

  if (operations.length === 0) {
    return tracked
  }

  const refreshed = await progressApi.getAllTasks(token, { plan_id: planId })

  return new Map(refreshed.map((item) => [item.task_id, item]))
}

// Перевірка записів відстеження, зокрема для вже видалених планів.
// Відсутність у списку не є достатньою підставою для видалення:
// підтверджуємо її окремим запитом до сервісу-власника завдання.
export async function reconcileOrphanedTasks(token) {
  // У режимі RabbitMQ видалення записів відстеження
  // виконується Consumer мікросервісу Progress Service.
  if (RABBITMQ_SYNC_ENABLED) {
    return
  }
  const tracked = await progressApi.getAllTasks(token)
  const existing = new Set()
  const limit = 100
  let offset = 0

  while (true) {
    const page = await studyPlanApi.getTasks(token, { limit, offset })
    page.items.forEach((task) => existing.add(task.id))
    offset += page.items.length
    if (offset >= page.total) break
    if (page.items.length === 0) {
      throw new Error('Не вдалося отримати повний список завдань.')
    }
  }

  for (const { task_id: taskId } of tracked) {
    if (existing.has(taskId)) continue

    try {
      await studyPlanApi.getTask(token, taskId)
      continue
    } catch (error) {
      if (error.status !== 404 || error.details?.detail !== 'Study task not found') {
        throw error
      }
    }

    try {
      await progressApi.untrackTask(token, taskId)
    } catch (error) {
      if (error.status !== 404) throw error
    }
  }
}
