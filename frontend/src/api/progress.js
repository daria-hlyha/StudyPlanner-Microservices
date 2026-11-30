import { apiRequest } from './client.js'

// Назва мікросервісу в універсальному API-клієнті
const SERVICE = 'progress'

// Максимальна кількість записів за один запит (обмеження Progress Service)
const PAGE_LIMIT = 100

// Статуси навчальних завдань, які підтримує Progress Service
export const TASK_STATUSES = [
  { code: 'not_started', label: 'Не розпочато' },
  { code: 'in_progress', label: 'У процесі' },
  { code: 'completed', label: 'Виконано' },
  { code: 'postponed', label: 'Відкладено' },
]

// Стани навчальних цілей, які розраховує Progress Service
export const GOAL_STATUSES = {
  achieved: 'Досягнуто',
  in_progress: 'Триває',
  not_achieved: 'Не досягнуто',
}

export function getStatusLabel(code) {
  return TASK_STATUSES.find((item) => item.code === code)?.label
    ?? 'Не визначено'
}

// Формування параметрів запиту
function buildQuery(params = {}) {
  const query = new URLSearchParams()

  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') {
      query.append(key, String(value))
    }
  })

  const result = query.toString()

  return result ? `?${result}` : ''
}

// Безпечне формування параметрів маршруту
function encode(value) {
  return encodeURIComponent(String(value))
}

function get(path, token, params = {}) {
  return apiRequest(SERVICE, `${path}${buildQuery(params)}`, { token })
}

function post(path, token, body) {
  return apiRequest(SERVICE, path, { method: 'POST', token, body })
}

function patch(path, token, body) {
  return apiRequest(SERVICE, path, { method: 'PATCH', token, body })
}

function remove(path, token) {
  return apiRequest(SERVICE, path, { method: 'DELETE', token })
}

export const progressApi = {

  // ========================================
  // 1. ВІДСТЕЖЕННЯ НАВЧАЛЬНИХ ЗАВДАНЬ
  // ========================================

  // Параметри: plan_id, module_id, subject_id, status, limit, offset
  getTasks(token, params = {}) {
    return get('/tasks', token, params)
  },

  // Усі завдання з урахуванням обмеження на кількість записів
  async getAllTasks(token, params = {}) {
    const items = []
    let offset = 0

    while (true) {
      const page = await get('/tasks', token, {
        ...params,
        limit: PAGE_LIMIT,
        offset,
      })

      items.push(...page)
      offset += page.length

      if (page.length < PAGE_LIMIT) {
        return items
      }
    }
  },

  getTask(token, taskId) {
    return get(`/tasks/${encode(taskId)}`, token)
  },

  // Реєстрація завдання Study Plan Service для відстеження
  trackTask(token, data) {
    return post('/tasks', token, data)
  },

  updateTask(token, taskId, data) {
    return patch(`/tasks/${encode(taskId)}`, token, data)
  },

  untrackTask(token, taskId) {
    return remove(`/tasks/${encode(taskId)}`, token)
  },

  // ========================================
  // 2. СТАТУСИ ЗАВДАНЬ
  // ========================================

  // Відповідь: { task, module_progress, plan_progress }
  updateStatus(token, taskId, status) {
    return patch(`/tasks/${encode(taskId)}/status`, token, { status })
  },

  getStatusHistory(token, taskId) {
    return get(`/tasks/${encode(taskId)}/history`, token)
  },

  // ========================================
  // 3. ПРОГРЕС
  // ========================================

  getPlanProgress(token, planId) {
    return get(`/progress/plans/${encode(planId)}`, token)
  },

  getPlanModulesProgress(token, planId) {
    return get(`/progress/plans/${encode(planId)}/modules`, token)
  },

  getModuleProgress(token, moduleId) {
    return get(`/progress/modules/${encode(moduleId)}`, token)
  },

  // Загальний прогрес поточного користувача
  getMySummary(token) {
    return get('/progress/me', token)
  },

  // ========================================
  // 4. НАВЧАЛЬНІ ЦІЛІ
  // ========================================

  getGoals(token) {
    return get('/goals', token)
  },

  getGoal(token, goalId) {
    return get(`/goals/${encode(goalId)}`, token)
  },

  createGoal(token, data) {
    return post('/goals', token, data)
  },

  updateGoal(token, goalId, data) {
    return patch(`/goals/${encode(goalId)}`, token, data)
  },

  deleteGoal(token, goalId) {
    return remove(`/goals/${encode(goalId)}`, token)
  },
}
