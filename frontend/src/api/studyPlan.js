import { apiRequest } from './client.js'

// Назва мікросервісу в універсальному API-клієнті
const SERVICE = 'studyPlan'

// Формування параметрів запиту
function buildQuery(params = {}) {
  const query = new URLSearchParams()

  Object.entries(params).forEach(([key, value]) => {
    if (
      value === undefined ||
      value === null ||
      value === ''
    ) {
      return
    }

    if (Array.isArray(value)) {
      value.forEach((item) => {
        query.append(key, String(item))
      })
    } else {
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

// GET-запит
function get(path, token, params = {}) {
  return apiRequest(
    SERVICE,
    `${path}${buildQuery(params)}`,
    { token }
  )
}

// POST-запит
function post(path, token, body) {
  return apiRequest(SERVICE, path, {
    method: 'POST',
    token,
    body,
  })
}

// PUT-запит
function put(path, token, body) {
  return apiRequest(SERVICE, path, {
    method: 'PUT',
    token,
    body,
  })
}

// PATCH-запит
function patch(path, token, body) {
  return apiRequest(SERVICE, path, {
    method: 'PATCH',
    token,
    body,
  })
}

// DELETE-запит
function remove(path, token) {
  return apiRequest(SERVICE, path, {
    method: 'DELETE',
    token,
  })
}

export const studyPlanApi = {

  // ========================================
  // 1. ДОВІДНИКИ
  // ========================================

  getDictionaries() {
    return get('/dictionaries')
  },

  getDictionary(category) {
    return get(
      `/dictionaries/${encode(category)}`
    )
  },

  // ========================================
  // 2. НАВЧАЛЬНІ ДИСЦИПЛІНИ
  // ========================================

  getSubjects(token, params = {}) {
    return get('/subjects', token, params)
  },

  getSubject(token, subjectId) {
    return get(
      `/subjects/${encode(subjectId)}`,
      token
    )
  },

  createSubject(token, data) {
    return post('/subjects', token, data)
  },

  updateSubject(token, subjectId, data) {
    return patch(
      `/subjects/${encode(subjectId)}`,
      token,
      data
    )
  },

  deleteSubject(token, subjectId) {
    return remove(
      `/subjects/${encode(subjectId)}`,
      token
    )
  },

  // ========================================
  // 3. НАВЧАЛЬНІ ПЛАНИ
  // ========================================

  getPlans(token, params = {}) {
    return get('/plans', token, params)
  },

  getSharedPlans(token, params = {}) {
    return get('/plans/shared', token, params)
  },

  getPlan(token, planId) {
    return get(
      `/plans/${encode(planId)}`,
      token
    )
  },

  createPlan(token, data) {
    return post('/plans', token, data)
  },

  updatePlan(token, planId, data) {
    return patch(
      `/plans/${encode(planId)}`,
      token,
      data
    )
  },

  deletePlan(token, planId) {
    return remove(
      `/plans/${encode(planId)}`,
      token
    )
  },

  getPlanStructure(token, planId) {
    return get(
      `/plans/${encode(planId)}/structure`,
      token
    )
  },

  // ========================================
  // 4. ДИСЦИПЛІНИ НАВЧАЛЬНОГО ПЛАНУ
  // ========================================

  getPlanSubjects(token, planId, params = {}) {
    return get(
      `/plans/${encode(planId)}/subjects`,
      token,
      params
    )
  },

  addPlanSubject(token, planId, subjectId) {
    return post(
      `/plans/${encode(planId)}/subjects`,
      token,
      {
        subject_id: subjectId,
      }
    )
  },

  removePlanSubject(token, planId, subjectId) {
    return remove(
      `/plans/${encode(planId)}/subjects/${encode(subjectId)}`,
      token
    )
  },

  // ========================================
  // 5. НАЛАШТУВАННЯ ТИПІВ ЗАНЯТЬ
  // ========================================

  getSubjectClassTypes(
    token,
    subjectId,
    params = {}
  ) {
    return get(
      `/subjects/${encode(subjectId)}/class-types`,
      token,
      params
    )
  },

  getSubjectClassType(token, subjectId, classType) {
    return get(
      `/subjects/${encode(subjectId)}/class-types/${encode(classType)}`,
      token
    )
  },

  createSubjectClassType(token, subjectId, data) {
    return post(
      `/subjects/${encode(subjectId)}/class-types`,
      token,
      data
    )
  },

  updateSubjectClassType(
    token,
    subjectId,
    classType,
    data
  ) {
    return patch(
      `/subjects/${encode(subjectId)}/class-types/${encode(classType)}`,
      token,
      data
    )
  },

  deleteSubjectClassType(token, subjectId, classType) {
    return remove(
      `/subjects/${encode(subjectId)}/class-types/${encode(classType)}`,
      token
    )
  },

  // ========================================
  // 6. НАВЧАЛЬНІ МОДУЛІ
  // ========================================

  getModules(token, params = {}) {
    return get('/modules', token, params)
  },

  getModule(token, moduleId) {
    return get(
      `/modules/${encode(moduleId)}`,
      token
    )
  },

  createModule(token, data) {
    return post('/modules', token, data)
  },

  updateModule(token, moduleId, data) {
    return patch(
      `/modules/${encode(moduleId)}`,
      token,
      data
    )
  },

  deleteModule(token, moduleId) {
    return remove(
      `/modules/${encode(moduleId)}`,
      token
    )
  },

  reorderModules(token, data) {
    return patch('/modules/reorder', token, data)
  },

  // ========================================
  // 7. НАВЧАЛЬНІ ЗАВДАННЯ
  // ========================================

  getTasks(token, params = {}) {
    return get('/tasks', token, params)
  },

  getTask(token, taskId) {
    return get(
      `/tasks/${encode(taskId)}`,
      token
    )
  },

  createTask(token, data) {
    return post('/tasks', token, data)
  },

  updateTask(token, taskId, data) {
    return patch(
      `/tasks/${encode(taskId)}`,
      token,
      data
    )
  },

  deleteTask(token, taskId) {
    return remove(
      `/tasks/${encode(taskId)}`,
      token
    )
  },

  // ========================================
  // 8. НАВЧАЛЬНІ ЗАНЯТТЯ
  // ========================================

  getClasses(token, params = {}) {
    return get('/classes', token, params)
  },

  getClass(token, classId) {
    return get(
      `/classes/${encode(classId)}`,
      token
    )
  },

  createClass(token, data) {
    return post('/classes', token, data)
  },

  updateClass(token, classId, data) {
    return patch(
      `/classes/${encode(classId)}`,
      token,
      data
    )
  },

  deleteClass(token, classId) {
    return remove(
      `/classes/${encode(classId)}`,
      token
    )
  },

  // ========================================
  // 9. НАВЧАЛЬНІ СЕСІЇ
  // ========================================

  getSessions(token, params = {}) {
    return get('/sessions', token, params)
  },

  getSession(token, sessionId) {
    return get(
      `/sessions/${encode(sessionId)}`,
      token
    )
  },

  createSession(token, data) {
    return post('/sessions', token, data)
  },

  updateSession(token, sessionId, data) {
    return patch(
      `/sessions/${encode(sessionId)}`,
      token,
      data
    )
  },

  deleteSession(token, sessionId) {
    return remove(
      `/sessions/${encode(sessionId)}`,
      token
    )
  },

  // ========================================
  // 10. ВАЖЛИВІ ПОДІЇ
  // ========================================

  getEvents(token, params = {}) {
    return get('/events', token, params)
  },

  getEvent(token, eventId) {
    return get(
      `/events/${encode(eventId)}`,
      token
    )
  },

  createEvent(token, data) {
    return post('/events', token, data)
  },

  updateEvent(token, eventId, data) {
    return patch(
      `/events/${encode(eventId)}`,
      token,
      data
    )
  },

  deleteEvent(token, eventId) {
    return remove(
      `/events/${encode(eventId)}`,
      token
    )
  },

  // ========================================
  // 11. НАВЧАЛЬНИЙ КАЛЕНДАР
  // ========================================

  getCalendar(token, params = {}) {
    return get('/calendar', token, {
      timezone: 'Europe/Kyiv',
      ...params,
    })
  },

  // ========================================
  // 12. НАЛАШТУВАННЯ ТРИВАЛОСТІ
  // ========================================

  getDurationSettings(token) {
    return get('/duration-settings', token)
  },

  updateDurationSettings(token, data) {
    return put('/duration-settings', token, data)
  },

  resetDurationSettings(token, activityType) {
    const path = activityType
      ? `/duration-settings?activity_type=${encodeURIComponent(activityType)}`
      : '/duration-settings'

    return remove(path, token)
  },
}
