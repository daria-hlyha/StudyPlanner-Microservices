const API_URLS = {
  auth: '/api/auth',
  studyPlan: '/api/study-plan',
  progress: '/api/progress',
}

export class ApiError extends Error {
  constructor(message, status, details = null) {
    super(message)

    this.name = 'ApiError'
    this.status = status
    this.details = details
  }
}

export async function apiRequest(
  service,
  path,
  { method = 'GET', body, token, signal } = {},
) {
  const baseUrl = API_URLS[service]

  if (!baseUrl) {
    throw new Error(`Невідомий мікросервіс: ${service}`)
  }

  const headers = {
    Accept: 'application/json',
  }

  if (body !== undefined) {
    headers['Content-Type'] = 'application/json'
  }

  if (token) {
    headers.Authorization = `Bearer ${token}`
  }

  let response

  try {
    response = await fetch(`${baseUrl}${path}`, {
      method,
      headers,
      body: body === undefined
        ? undefined
        : JSON.stringify(body),
      signal,
    })
  } catch (error) {
    if (error.name === 'AbortError') {
      throw error
    }

    throw new ApiError(
      'Не вдалося підключитися до сервера.',
      0,
    )
  }

  const raw = await response.text()

  let data = null

  if (raw) {
    try {
      data = JSON.parse(raw)
    } catch {
      data = raw
    }
  }

  if (!response.ok) {
    const messages = {
      400: 'Некоректні дані запиту.',
      401: 'Необхідно увійти в систему.',
      403: 'Недостатньо прав доступу.',
      404: 'Ресурс не знайдено.',
      409: 'Конфлікт даних.',
      422: 'Перевірте правильність введених даних.',
      500: 'Внутрішня помилка сервера.',
      502: 'Помилка з’єднання з мікросервісом.',
      503: 'Сервіс тимчасово недоступний.',
      504: 'Перевищено час очікування відповіді.',
    }

    throw new ApiError(
      messages[response.status] || 'Помилка виконання запиту.',
      response.status,
      data,
    )
  }

  return data
}