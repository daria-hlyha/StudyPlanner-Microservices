
import { test, expect } from '@playwright/test'

import {
  createTestUser,
  authorizePage,
  logoutTestUser,
  studyRequest,
  checkResponse,
} from './helpers/testUser.js'

import {
  createTestPlan,
  deleteTestPlan,
  createTestSubject,
  deleteTestSubject,
  setTestDurations,
  resetTestDurations,
} from './helpers/testData.js'

let user
let plan
let subject

test.use({
  timezoneId: 'Europe/Kyiv',
})

// ========================================
// ПІДГОТОВКА ТЕСТОВИХ ДАНИХ
// ========================================

test.beforeAll(async ({ request }) => {
  user = await createTestUser(request)

  plan = await createTestPlan(request, user)

  subject = await createTestSubject(request, user)

  await checkResponse(await studyRequest(
    request,
    user,
    'POST',
    `/plans/${plan.id}/subjects`,
    {
      subject_id: subject.id,
    }
  ))
})

test.beforeEach(async ({ page, request }) => {

  await resetTestDurations(request, user)

  await setTestDurations(request, user, [
    {
      activity_type: 'session_type',
      type_code: 'reading',
      duration_minutes: 45,
    },
    {
      activity_type: 'session_type',
      type_code: 'defense_preparation',
      duration_minutes: 75,
    },
    {
      activity_type: 'class_type',
      type_code: 'lecture',
      duration_minutes: 80,
    },
  ])

  // Видалення сесій попереднього тесту

  const structure = await checkResponse(
    await studyRequest(
      request,
      user,
      'GET',
      `/plans/${plan.id}/structure`
    )
  )

  for (const session of structure.sessions) {
    await checkResponse(await studyRequest(
      request,
      user,
      'DELETE',
      `/sessions/${session.id}`
    ))
  }

  // Авторизація та відкриття навчального плану

  await authorizePage(page, user)

  await page.goto(`/plans/${plan.id}`)

  await expect(
    page.getByRole('heading', {
      name: 'E2E Test Plan',
      exact: true,
    })
  ).toBeVisible()

  await openSessionsTab(page)
})

// ========================================
// ОЧИЩЕННЯ ТЕСТОВИХ ДАНИХ
// ========================================

test.afterAll(async ({ request }) => {
  if (!user) return

  try {
    if (plan) {
      await deleteTestPlan(request, user, plan.id)
    }
  } finally {
    try {
      if (subject) {
        await deleteTestSubject(
          request,
          user,
          subject.id
        )
      }
    } finally {
      try {
        await resetTestDurations(request, user)
      } finally {
        await logoutTestUser(request, user)
      }
    }
  }
})

// ========================================
// ДОПОМІЖНІ ФУНКЦІЇ
// ========================================

async function openSessionsTab(page) {
  await page.getByRole('navigation', {
    name: 'Розділи навчального плану',
  }).getByRole('button', {
    name: /Навчальні сесії|Сесії/i,
  }).click()

  await expect(
    page.getByRole('heading', {
      name: 'Навчальні сесії',
      exact: true,
    })
  ).toBeVisible()
}

function getDialog(page) {
  return page.locator('dialog[open]')
}

function getField(dialog, name) {
  return dialog.locator(`[name="${name}"]`)
}

function getReadingInput(dialog) {
  return dialog.locator('label.form-field')
    .filter({ hasText: /Читання/ })
    .locator('input[type="number"]')
}

async function openSettings(page) {
  await page.getByRole('button', {
    name: 'Налаштування тривалості',
    exact: true,
  }).click()

  const dialog = getDialog(page)

  await expect(dialog).toBeVisible()

  await expect(
    dialog.locator('input[type="number"]')
  ).toHaveCount(11)

  return dialog
}

async function closeDialog(dialog) {
  await dialog.getByRole('button', {
    name: 'Закрити вікно',
  }).click()

  await expect(dialog).toHaveCount(0)
}

async function openCreate(
  page,
  type = 'reading',
  start = '2026-12-17T10:00'
) {
  await page.locator('.plan-section-header')
    .getByRole('button', {
      name: 'Додати сесію',
      exact: true,
    }).click()

  const dialog = getDialog(page)

  await expect(dialog).toBeVisible()

  await getField(dialog, 'title')
    .fill('E2E Test Session')

  await getField(dialog, 'session_type')
    .selectOption(type)

  await getField(dialog, 'start_at')
    .fill(start)

  return dialog
}

async function saveSession(dialog) {
  await dialog.locator('button[type="submit"]').click()

  await expect(dialog).toHaveCount(0)
}

async function openEdit(page) {
  await page.locator('.session-card')
    .filter({ hasText: 'E2E Test Session' })
    .getByRole('button', {
      name: 'Редагувати сесію',
      exact: true,
    }).click()

  const dialog = getDialog(page)

  await expect(dialog).toBeVisible()

  return dialog
}

async function createSession(page) {
  const dialog = await openCreate(page)

  await saveSession(dialog)

  return openEdit(page)
}

async function getSettings(request) {
  return checkResponse(await studyRequest(
    request,
    user,
    'GET',
    '/duration-settings'
  ))
}

// ========================================
// 1. НАЛАШТУВАННЯ ТРИВАЛОСТІ
// ========================================

test('01. Відображення 11 типів навчальних сесій', async ({ page }) => {
  const dialog = await openSettings(page)

  await expect(
    dialog.locator('input[type="number"]')
  ).toHaveCount(11)
})

test('02. Збереження персональної тривалості читання', async ({ page, request }) => {
  const dialog = await openSettings(page)

  await getReadingInput(dialog).fill('60')

  await dialog.getByRole('button', {
    name: /Зберегти/,
  }).click()

  await expect.poll(async () => {
    const settings = await getSettings(request)

    return settings.items.find(
      (item) =>
        item.activity_type === 'session_type' &&
        item.type_code === 'reading'
    ).duration_minutes
  }).toBe(60)

  await closeDialog(dialog)

  const reopened = await openSettings(page)

  await expect(
    getReadingInput(reopened)
  ).toHaveValue('60')
})

test('03. Незалежне скидання налаштувань сесій', async ({ page, request }) => {
  await setTestDurations(request, user, [
    {
      activity_type: 'session_type',
      type_code: 'reading',
      duration_minutes: 90,
    },
  ])

  const dialog = await openSettings(page)

  await expect(
    getReadingInput(dialog)
  ).toHaveValue('90')

  await dialog.getByRole('button', {
    name: /Скинути|Відновити/,
  }).click()

  await expect(
    getReadingInput(dialog)
  ).toHaveValue('45')

  const settings = await getSettings(request)

  const lecture = settings.items.find(
    (item) =>
      item.activity_type === 'class_type' &&
      item.type_code === 'lecture'
  )

  expect(lecture.duration_minutes).toBe(80)
})

// ========================================
// 2. СТВОРЕННЯ НАВЧАЛЬНИХ СЕСІЙ
// ========================================

test('04. Автоматичний розрахунок завершення сесії', async ({ page }) => {
  const dialog = await openCreate(page)

  await expect(
    getField(dialog, 'end_at')
  ).toHaveValue('2026-12-17T10:45')

  await expect(
    dialog.getByText('Тривалість сесії: 45 хв')
  ).toBeVisible()
})

test('05. Зміна типу навчальної сесії', async ({ page }) => {
  const dialog = await openCreate(page)

  await getField(dialog, 'session_type')
    .selectOption('defense_preparation')

  await expect(
    getField(dialog, 'end_at')
  ).toHaveValue('2026-12-17T11:15')

  await expect(
    dialog.getByText('Тривалість сесії: 75 хв')
  ).toBeVisible()
})

test('06. Зміна початку під час створення сесії', async ({ page }) => {
  const dialog = await openCreate(page)

  await getField(dialog, 'start_at')
    .fill('2026-12-17T11:00')

  await expect(
    getField(dialog, 'end_at')
  ).toHaveValue('2026-12-17T11:45')
})

// ========================================
// 3. РЕДАГУВАННЯ НАВЧАЛЬНИХ СЕСІЙ
// ========================================

test('07. Перенесення існуючої навчальної сесії', async ({ page }) => {
  const dialog = await createSession(page)

  await getField(dialog, 'start_at')
    .fill('2026-12-17T12:00')

  await expect(
    getField(dialog, 'end_at')
  ).toHaveValue('2026-12-17T12:45')
})

test('08. Ручна зміна часу завершення', async ({ page }) => {
  const dialog = await createSession(page)

  await getField(dialog, 'end_at')
    .fill('2026-12-17T11:30')

  await expect(
    dialog.getByText('Тривалість сесії: 90 хв')
  ).toBeVisible()
})

test('09. Перенесення зі збереженням ручної тривалості', async ({ page }) => {
  const dialog = await createSession(page)

  await getField(dialog, 'end_at')
    .fill('2026-12-17T11:30')

  await getField(dialog, 'start_at')
    .fill('2026-12-17T14:00')

  await expect(
    getField(dialog, 'end_at')
  ).toHaveValue('2026-12-17T15:30')

  await expect(
    dialog.getByText('Тривалість сесії: 90 хв')
  ).toBeVisible()
})

test('10. Зміна типу існуючої навчальної сесії', async ({ page }) => {
  const dialog = await createSession(page)

  await getField(dialog, 'session_type')
    .selectOption('defense_preparation')

  await expect(
    getField(dialog, 'end_at')
  ).toHaveValue('2026-12-17T11:15')
})

// ========================================
// 4. ГРАНИЧНІ СЦЕНАРІЇ
// ========================================

test('11. Перехід навчальної сесії через північ', async ({ page }) => {
  const dialog = await openCreate(
    page,
    'defense_preparation',
    '2026-12-17T23:30'
  )

  await expect(
    getField(dialog, 'end_at')
  ).toHaveValue('2026-12-18T00:45')

  await expect(
    dialog.getByText('Тривалість сесії: 75 хв')
  ).toBeVisible()

  await saveSession(dialog)

  const reopened = await openEdit(page)

  await expect(
    getField(reopened, 'end_at')
  ).toHaveValue('2026-12-18T00:45')
})

test('12. Заборона некоректного інтервалу часу', async ({ page, request }) => {
  const dialog = await openCreate(page)

  await getField(dialog, 'end_at')
    .fill('2026-12-17T09:00')

  await dialog.locator('button[type="submit"]').click()

  await expect(dialog).toBeVisible()

  const structure = await checkResponse(
    await studyRequest(
      request,
      user,
      'GET',
      `/plans/${plan.id}/structure`
    )
  )

  expect(structure.sessions).toHaveLength(0)
})

// ========================================
// 5. ЗБЕРЕЖЕННЯ ТА НАВЧАЛЬНИЙ КОНТЕКСТ
// ========================================

test('13. Збереження та повторне відкриття сесії', async ({ page }) => {
  let dialog = await createSession(page)

  await getField(dialog, 'start_at')
    .fill('2026-12-17T15:00')

  await saveSession(dialog)

  await page.reload()

  await openSessionsTab(page)

  dialog = await openEdit(page)

  await expect(
    getField(dialog, 'start_at')
  ).toHaveValue('2026-12-17T15:00')

  await expect(
    getField(dialog, 'end_at')
  ).toHaveValue('2026-12-17T15:45')
})

test('14. Збереження навчального контексту сесії', async ({ page }) => {
  let dialog = await openCreate(page)

  await getField(dialog, 'context')
    .selectOption('subject')

  await getField(dialog, 'subject_id')
    .selectOption(subject.id)

  await saveSession(dialog)

  dialog = await openEdit(page)

  await expect(
    getField(dialog, 'context')
  ).toHaveValue('subject')

  await expect(
    getField(dialog, 'subject_id')
  ).toHaveValue(subject.id)

  await expect(
    getField(dialog, 'context')
  ).toBeDisabled()

  await expect(
    getField(dialog, 'subject_id')
  ).toBeDisabled()
})

test('15. Нові налаштування не змінюють існуючі сесії', async ({ page, request }) => {
  let dialog = await createSession(page)

  await closeDialog(dialog)

  await setTestDurations(request, user, [
    {
      activity_type: 'session_type',
      type_code: 'reading',
      duration_minutes: 120,
    },
  ])

  dialog = await openEdit(page)

  await expect(
    getField(dialog, 'start_at')
  ).toHaveValue('2026-12-17T10:00')

  await expect(
    getField(dialog, 'end_at')
  ).toHaveValue('2026-12-17T10:45')

  await closeDialog(dialog)

  // Нова сесія використовує оновлені налаштування

  dialog = await openCreate(page)

  await expect(
    getField(dialog, 'end_at')
  ).toHaveValue('2026-12-17T12:00')
})
