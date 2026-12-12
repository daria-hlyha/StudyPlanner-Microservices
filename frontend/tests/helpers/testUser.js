
import { randomUUID } from 'node:crypto'

const AUTH_URL =
  process.env.TEST_AUTH_URL || 'http://127.0.0.1:8000'

export const STUDY_PLAN_URL =
  process.env.TEST_STUDY_PLAN_URL || 'http://127.0.0.1:8001'

// Перевірка відповіді сервера

export async function checkResponse(response) {
  if (!response.ok()) {
    throw new Error(
      `HTTP ${response.status()}: ${await response.text()}`
    )
  }

  if (response.status() === 204) {
    return null
  }

  const text = await response.text()

  return text ? JSON.parse(text) : null
}

// Реєстрація тестового користувача

export async function createTestUser(request) {
  const username =
    `e2e_${randomUUID().replaceAll('-', '').slice(0, 16)}`

  const password = `Test_${randomUUID()}_123!`

  const registration = await request.post(
    `${AUTH_URL}/api/v1/auth/register`,
    {
      data: {
        username,
        email: `${username}@example.com`,
        password,
        full_name: 'Automated Test User',
        institution_or_group: null,
      },
    }
  )

  await checkResponse(registration)

  const login = await request.post(
    `${AUTH_URL}/api/v1/auth/login`,
    {
      data: {
        login: username,
        password,
      },
    }
  )

  const result = await checkResponse(login)

  return {
    username,
    password,
    token: result.access_token,
  }
}

// Запити до Study Plan Service

export async function studyRequest(
  request,
  user,
  method,
  path,
  data
) {
  return request.fetch(
    `${STUDY_PLAN_URL}${path}`,
    {
      method,
      headers: {
        Authorization: `Bearer ${user.token}`,
      },
      ...(data !== undefined ? { data } : {}),
    }
  )
}

// Авторизація у браузері

export async function authorizePage(page, user) {
  await page.addInitScript((token) => {
    sessionStorage.setItem(
      'studyplanner_access_token',
      token
    )
  }, user.token)
}

// Завершення тестової сесії

export async function logoutTestUser(request, user) {
  const response = await request.post(
    `${AUTH_URL}/api/v1/auth/logout`,
    {
      headers: {
        Authorization: `Bearer ${user.token}`,
      },
    }
  )

  await checkResponse(response)
}
