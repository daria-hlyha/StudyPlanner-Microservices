
import {
  studyRequest,
  checkResponse,
} from './testUser.js'

// Створення тестової дисципліни

export async function createTestSubject(request, user) {
  const response = await studyRequest(
    request,
    user,
    'POST',
    '/subjects',
    {
      name: 'E2E Test Subject',
      short_name: 'E2E',
      description: 'Дисципліна для автоматизованого тестування',
      academic_year: '2026/2027',
      semester: 7,
      assessment_type: null,
    }
  )

  return checkResponse(response)
}

// Видалення тестової дисципліни

export async function deleteTestSubject(
  request,
  user,
  subjectId
) {
  const response = await studyRequest(
    request,
    user,
    'DELETE',
    `/subjects/${subjectId}`
  )

  await checkResponse(response)
}

// Збереження налаштувань тривалості

export async function setTestDurations(request, user, items) {
  const response = await studyRequest(
    request,
    user,
    'PUT',
    '/duration-settings',
    { items }
  )

  return checkResponse(response)
}

// Скидання налаштувань тривалості

export async function resetTestDurations(request, user) {
  const response = await studyRequest(
    request,
    user,
    'DELETE',
    '/duration-settings'
  )

  return checkResponse(response)
}

 // Створення тестового навчального плану

export async function createTestPlan(request, user) {
  const dictionary = await checkResponse(
    await studyRequest(
      request,
      user,
      'GET',
      '/dictionaries/plan_type'
    )
  )

  const response = await studyRequest(
    request,
    user,
    'POST',
    '/plans',
    {
      title: 'E2E Test Plan',
      plan_type: dictionary[0].code,
      description: 'План для автоматизованого тестування',
      start_date: '2026-12-01',
      end_date: '2026-12-31',
    }
  )

  return checkResponse(response)
}

// Видалення тестового навчального плану

export async function deleteTestPlan(
  request,
  user,
  planId
) {
  const response = await studyRequest(
    request,
    user,
    'DELETE',
    `/plans/${planId}`
  )

  await checkResponse(response)
}
