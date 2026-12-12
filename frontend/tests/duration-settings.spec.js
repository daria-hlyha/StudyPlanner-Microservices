
import { test, expect } from '@playwright/test'

import {
  createTestUser,
  studyRequest,
  checkResponse,
  logoutTestUser,
  STUDY_PLAN_URL,
} from './helpers/testUser.js'

let user
let secondUser

// Підготовка тестових користувачів

test.beforeAll(async ({ request }) => {
  user = await createTestUser(request)
  secondUser = await createTestUser(request)
})

// Очищення налаштувань перед кожним тестом

test.beforeEach(async ({ request }) => {
  const response = await studyRequest(
    request,
    user,
    'DELETE',
    '/duration-settings'
  )

  await checkResponse(response)
})

// Очищення після завершення тестування

test.afterAll(async ({ request }) => {
  for (const account of [user, secondUser]) {
    if (!account) continue

    const response = await studyRequest(
      request,
      account,
      'DELETE',
      '/duration-settings'
    )

    await checkResponse(response)

    await logoutTestUser(request, account)
  }
})

// Допоміжні функції

async function getSettings(request, account = user) {
  const response = await studyRequest(
    request,
    account,
    'GET',
    '/duration-settings'
  )

  return checkResponse(response)
}

async function updateSettings(request, items) {
  return studyRequest(
    request,
    user,
    'PUT',
    '/duration-settings',
    { items }
  )
}

function findSetting(settings, activityType, typeCode) {
  return settings.items.find(
    (item) =>
      item.activity_type === activityType &&
      item.type_code === typeCode
  )
}

// 1. Стандартні налаштування

test('01. Отримання 19 стандартних налаштувань', async ({ request }) => {
  const settings = await getSettings(request)

  expect(settings.items).toHaveLength(19)

  expect(
    settings.items.filter(
      (item) => item.activity_type === 'class_type'
    )
  ).toHaveLength(8)

  expect(
    settings.items.filter(
      (item) => item.activity_type === 'session_type'
    )
  ).toHaveLength(11)

  expect(
    settings.items.every((item) => !item.is_custom)
  ).toBe(true)
})

// 2. Стандартні значення тривалості

test('02. Стандартна тривалість лекції та читання', async ({ request }) => {
  const settings = await getSettings(request)

  expect(
    findSetting(settings, 'class_type', 'lecture')
      .duration_minutes
  ).toBe(95)

  expect(
    findSetting(settings, 'session_type', 'reading')
      .duration_minutes
  ).toBe(45)
})

// 3. Збереження налаштувань

test('03. Збереження персональної тривалості', async ({ request }) => {
  const response = await updateSettings(request, [
    {
      activity_type: 'class_type',
      type_code: 'lecture',
      duration_minutes: 80,
    },
    {
      activity_type: 'session_type',
      type_code: 'reading',
      duration_minutes: 60,
    },
  ])

  expect(response.status()).toBe(200)

  const settings = await getSettings(request)

  expect(
    findSetting(settings, 'class_type', 'lecture')
      .duration_minutes
  ).toBe(80)

  expect(
    findSetting(settings, 'session_type', 'reading')
      .duration_minutes
  ).toBe(60)

  expect(
    findSetting(settings, 'class_type', 'lecture')
      .is_custom
  ).toBe(true)
})

// 4. Часткове оновлення

test('04. Часткове оновлення налаштувань', async ({ request }) => {
  await checkResponse(await updateSettings(request, [
    {
      activity_type: 'class_type',
      type_code: 'lecture',
      duration_minutes: 80,
    },
    {
      activity_type: 'class_type',
      type_code: 'practical',
      duration_minutes: 100,
    },
  ]))

  await checkResponse(await updateSettings(request, [
    {
      activity_type: 'class_type',
      type_code: 'lecture',
      duration_minutes: 90,
    },
  ]))

  const settings = await getSettings(request)

  expect(
    findSetting(settings, 'class_type', 'lecture')
      .duration_minutes
  ).toBe(90)

  expect(
    findSetting(settings, 'class_type', 'practical')
      .duration_minutes
  ).toBe(100)
})

// 5. Незалежне скидання налаштувань занять

test('05. Скидання лише навчальних занять', async ({ request }) => {
  await checkResponse(await updateSettings(request, [
    {
      activity_type: 'class_type',
      type_code: 'lecture',
      duration_minutes: 80,
    },
    {
      activity_type: 'session_type',
      type_code: 'reading',
      duration_minutes: 60,
    },
  ]))

  const response = await studyRequest(
    request,
    user,
    'DELETE',
    '/duration-settings?activity_type=class_type'
  )

  expect(response.status()).toBe(200)

  const settings = await getSettings(request)

  expect(
    findSetting(settings, 'class_type', 'lecture')
      .duration_minutes
  ).toBe(95)

  expect(
    findSetting(settings, 'session_type', 'reading')
      .duration_minutes
  ).toBe(60)
})

// 6. Незалежне скидання налаштувань сесій

test('06. Скидання лише навчальних сесій', async ({ request }) => {
  await checkResponse(await updateSettings(request, [
    {
      activity_type: 'class_type',
      type_code: 'lecture',
      duration_minutes: 80,
    },
    {
      activity_type: 'session_type',
      type_code: 'reading',
      duration_minutes: 60,
    },
  ]))

  const response = await studyRequest(
    request,
    user,
    'DELETE',
    '/duration-settings?activity_type=session_type'
  )

  expect(response.status()).toBe(200)

  const settings = await getSettings(request)

  expect(
    findSetting(settings, 'class_type', 'lecture')
      .duration_minutes
  ).toBe(80)

  expect(
    findSetting(settings, 'session_type', 'reading')
      .duration_minutes
  ).toBe(45)
})

// 7. Повне скидання

test('07. Відновлення всіх стандартних налаштувань', async ({ request }) => {
  await checkResponse(await updateSettings(request, [
    {
      activity_type: 'class_type',
      type_code: 'lecture',
      duration_minutes: 80,
    },
    {
      activity_type: 'session_type',
      type_code: 'reading',
      duration_minutes: 60,
    },
  ]))

  await checkResponse(await studyRequest(
    request,
    user,
    'DELETE',
    '/duration-settings'
  ))

  const settings = await getSettings(request)

  expect(
    settings.items.every(
      (item) =>
        !item.is_custom &&
        item.duration_minutes ===
          item.default_duration_minutes
    )
  ).toBe(true)
})

// 8–11. Валідація тривалості

for (const duration of [0, -10, 1441, 45.5]) {
  test(`Відхилення некоректної тривалості: ${duration}`, async ({ request }) => {
    const response = await updateSettings(request, [
      {
        activity_type: 'class_type',
        type_code: 'lecture',
        duration_minutes: duration,
      },
    ])

    expect(response.status()).toBe(422)
  })
}

// 12. Неправильна категорія

test('12. Невідповідність типу активності категорії', async ({ request }) => {
  const response = await updateSettings(request, [
    {
      activity_type: 'class_type',
      type_code: 'reading',
      duration_minutes: 60,
    },
  ])

  expect(response.status()).toBe(422)
})

// 13. Дублювання налаштувань

test('13. Відхилення дубльованих налаштувань', async ({ request }) => {
  const response = await updateSettings(request, [
    {
      activity_type: 'class_type',
      type_code: 'lecture',
      duration_minutes: 80,
    },
    {
      activity_type: 'class_type',
      type_code: 'lecture',
      duration_minutes: 90,
    },
  ])

  expect(response.status()).toBe(422)
})

// 14. Некоректна категорія скидання

test('14. Некоректна категорія скидання', async ({ request }) => {
  const response = await studyRequest(
    request,
    user,
    'DELETE',
    '/duration-settings?activity_type=unknown'
  )

  expect(response.status()).toBe(422)
})

// 15. Відсутність авторизації

test('15. Заборона доступу без JWT', async ({ request }) => {
  const response = await request.get(
    `${STUDY_PLAN_URL}/duration-settings`
  )

  expect(response.status()).toBe(401)
})


// 16. Ізоляція персональних налаштувань

test('16. Незалежність налаштувань користувачів', async ({ request }) => {
  await checkResponse(await updateSettings(request, [
    {
      activity_type: 'class_type',
      type_code: 'lecture',
      duration_minutes: 150,
    },
  ]))

  const firstSettings = await getSettings(request)

  const secondSettings = await getSettings(
    request,
    secondUser
  )

  expect(
    findSetting(firstSettings, 'class_type', 'lecture')
      .duration_minutes
  ).toBe(150)

  expect(
    findSetting(secondSettings, 'class_type', 'lecture')
      .duration_minutes
  ).toBe(95)
})

// 17. Граничні допустимі значення

test('17. Допустимі межі тривалості', async ({ request }) => {
  const response = await updateSettings(request, [
    {
      activity_type: 'class_type',
      type_code: 'lecture',
      duration_minutes: 1,
    },
    {
      activity_type: 'session_type',
      type_code: 'reading',
      duration_minutes: 1440,
    },
  ])

  expect(response.status()).toBe(200)

  const settings = await getSettings(request)

  expect(
    findSetting(settings, 'class_type', 'lecture')
      .duration_minutes
  ).toBe(1)

  expect(
    findSetting(settings, 'session_type', 'reading')
      .duration_minutes
  ).toBe(1440)
})
