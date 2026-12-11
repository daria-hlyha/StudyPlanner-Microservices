
import { test, expect } from '@playwright/test'

import {
  createTestUser,
  authorizePage,
  logoutTestUser,
  studyRequest,
  checkResponse,
} from './helpers/testUser.js'

import {
  createTestSubject,
  deleteTestSubject,
  setTestDurations,
  resetTestDurations,
} from './helpers/testData.js'

let user
let subject

test.use({
  timezoneId: 'Europe/Kyiv',
})

// ========================================
// ПІДГОТОВКА ТЕСТОВИХ ДАНИХ
// ========================================

test.beforeAll(async ({ request }) => {
  user = await createTestUser(request)

  subject = await createTestSubject(request, user)
})

test.beforeEach(async ({ page, request }) => {

  await resetTestDurations(request, user)

  // Встановлюємо відмінні персональні значення

  await setTestDurations(request, user, [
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
  ])

  // Видаляємо заняття попереднього тесту

  const response = await studyRequest(
    request,
    user,
    'GET',
    '/classes?limit=100'
  )

  const classes = await checkResponse(response)

  for (const item of classes.items) {
    if (item.subject_id !== subject.id) continue

    await checkResponse(await studyRequest(
      request,
      user,
      'DELETE',
      `/classes/${item.id}`
    ))
  }

  // Авторизація у браузері

  await authorizePage(page, user)

  await page.goto('/classes')

  await expect(
    page.getByRole('heading', {
      name: 'Мій навчальний розклад',
    })
  ).toBeVisible()
})

// ========================================
// ОЧИЩЕННЯ ТЕСТОВИХ ДАНИХ
// ========================================

test.afterAll(async ({ request }) => {
  if (!user) return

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
})

// ========================================
// ДОПОМІЖНІ ФУНКЦІЇ
// ========================================

function getDialog(page) {
  return page.locator('dialog[open]')
}

function getField(dialog, name) {
  return dialog.locator(`[name="${name}"]`)
}

function getMode(dialog) {
  return dialog.getByRole('combobox', {
    name: 'При зміні початку заняття',
  })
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
  ).toHaveCount(8)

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
  type = 'lecture',
  start = '2026-12-17T13:10'
) {
  await page.locator('.resource-toolbar')
    .getByRole('button', {
      name: 'Додати заняття',
      exact: true,
    }).click()

  const dialog = getDialog(page)

  await expect(dialog).toBeVisible()

  await getField(dialog, 'subject_id')
    .selectOption(subject.id)

  await getField(dialog, 'class_type')
    .selectOption(type)

  await getField(dialog, 'class_number')
    .fill('1')

  await getField(dialog, 'start_at')
    .fill(start)

  return dialog
}

async function saveClass(dialog) {
  await dialog.locator('button[type="submit"]').click()

  await expect(dialog).toHaveCount(0)
}

async function openEdit(page) {
  await page.getByRole('button', {
    name: 'Редагувати заняття',
    exact: true,
  }).click()

  const dialog = getDialog(page)

  await expect(dialog).toBeVisible()

  return dialog
}

async function createClass(page) {
  const dialog = await openCreate(page)

  await saveClass(dialog)

  return openEdit(page)
}

// ========================================
// 1. НАЛАШТУВАННЯ ТРИВАЛОСТІ
// ========================================

test('01. Відображення восьми типів занять', async ({ page }) => {
  const dialog = await openSettings(page)

  await expect(
    dialog.locator('input[type="number"]')
  ).toHaveCount(8)
})

test('02. Збереження персональної тривалості через інтерфейс', async ({ page, request }) => {
  const dialog = await openSettings(page)

  const lecture = dialog.locator('label.form-field')
    .filter({ hasText: 'Лекція' })
    .locator('input[type="number"]')

  await lecture.fill('85')

  await dialog.getByRole('button', {
    name: /Зберегти/,
  }).click()

  await expect.poll(async () => {
    const response = await studyRequest(
      request,
      user,
      'GET',
      '/duration-settings'
    )

    const settings = await checkResponse(response)

    return settings.items.find(
      (item) =>
        item.activity_type === 'class_type' &&
        item.type_code === 'lecture'
    ).duration_minutes
  }).toBe(85)
})

test('03. Повторне відкриття персональних налаштувань', async ({ page }) => {
  let dialog = await openSettings(page)

  await closeDialog(dialog)

  dialog = await openSettings(page)

  const lecture = dialog.locator('label.form-field')
    .filter({ hasText: 'Лекція' })
    .locator('input[type="number"]')

  await expect(lecture).toHaveValue('80')
})

test('04. Відновлення стандартної тривалості', async ({ page }) => {
  const dialog = await openSettings(page)

  await dialog.getByRole('button', {
    name: /Скинути|Відновити/,
  }).click()

  const lecture = dialog.locator('label.form-field')
    .filter({ hasText: 'Лекція' })
    .locator('input[type="number"]')

  await expect(lecture).toHaveValue('95')
})

// ========================================
// 2. СТВОРЕННЯ НАВЧАЛЬНИХ ЗАНЯТЬ
// ========================================

test('05. Автоматичне завершення лекції', async ({ page }) => {
  const dialog = await openCreate(page)

  await expect(
    getField(dialog, 'end_at')
  ).toHaveValue('2026-12-17T14:30')
})

test('06. Зміна типу заняття', async ({ page }) => {
  const dialog = await openCreate(page)

  await getField(dialog, 'class_type')
    .selectOption('practical')

  await expect(
    getField(dialog, 'end_at')
  ).toHaveValue('2026-12-17T14:50')
})

// ========================================
// 3. РЕДАГУВАННЯ НАВЧАЛЬНИХ ЗАНЯТЬ
// ========================================

test('07. Перенесення заняття зі збереженням тривалості', async ({ page }) => {
  const dialog = await createClass(page)

  await getMode(dialog)
    .selectOption('keep_duration')

  await getField(dialog, 'start_at')
    .fill('2026-12-17T13:20')

  await expect(
    getField(dialog, 'end_at')
  ).toHaveValue('2026-12-17T14:40')

  await expect(
    dialog.getByText('Фактична тривалість: 80 хв')
  ).toBeVisible()
})

test('08. Запізнення викладача зі збереженням завершення', async ({ page }) => {
  const dialog = await createClass(page)

  await getMode(dialog)
    .selectOption('keep_end')

  await getField(dialog, 'start_at')
    .fill('2026-12-17T13:20')

  await expect(
    getField(dialog, 'end_at')
  ).toHaveValue('2026-12-17T14:30')

  await expect(
    dialog.getByText('Фактична тривалість: 70 хв')
  ).toBeVisible()
})

test('09. Ручна зміна часу завершення', async ({ page }) => {
  const dialog = await createClass(page)

  await getField(dialog, 'end_at')
    .fill('2026-12-17T14:10')

  await expect(
    dialog.getByText('Фактична тривалість: 60 хв')
  ).toBeVisible()

  await expect(
    dialog.getByText('Налаштована тривалість: 80 хв')
  ).toBeVisible()
})

test('10. Перенесення після ручної зміни тривалості', async ({ page }) => {
  const dialog = await createClass(page)

  await getField(dialog, 'end_at')
    .fill('2026-12-17T14:10')

  await getMode(dialog)
    .selectOption('keep_duration')

  await getField(dialog, 'start_at')
    .fill('2026-12-17T15:00')

  await expect(
    getField(dialog, 'end_at')
  ).toHaveValue('2026-12-17T16:00')

  await expect(
    dialog.getByText('Фактична тривалість: 60 хв')
  ).toBeVisible()
})

// ========================================
// 4. ГРАНИЧНІ СЦЕНАРІЇ
// ========================================

test('11. Перехід заняття через північ', async ({ page }) => {
  const dialog = await openCreate(
    page,
    'lecture',
    '2026-12-17T23:30'
  )

  await expect(
    getField(dialog, 'end_at')
  ).toHaveValue('2026-12-18T00:50')

  await expect(
    dialog.getByText('Фактична тривалість: 80 хв')
  ).toBeVisible()
})

test('12. Заборона некоректного інтервалу часу', async ({ page, request }) => {
  const dialog = await openCreate(page)

  await getField(dialog, 'end_at')
    .fill('2026-12-17T12:00')

  await dialog.locator('button[type="submit"]').click()

  await expect(dialog).toBeVisible()

  const response = await studyRequest(
    request,
    user,
    'GET',
    '/classes?limit=100'
  )

  const classes = await checkResponse(response)

  expect(classes.items).toHaveLength(0)
})

// ========================================
// 5. ЗБЕРЕЖЕННЯ РЕЗУЛЬТАТІВ
// ========================================

test('13. Збереження та повторне відкриття заняття', async ({ page }) => {
  let dialog = await createClass(page)

  await getField(dialog, 'start_at')
    .fill('2026-12-17T15:00')

  await expect(
    getField(dialog, 'end_at')
  ).toHaveValue('2026-12-17T16:20')

  await saveClass(dialog)

  await page.reload()

  dialog = await openEdit(page)

  await expect(
    getField(dialog, 'start_at')
  ).toHaveValue('2026-12-17T15:00')

  await expect(
    getField(dialog, 'end_at')
  ).toHaveValue('2026-12-17T16:20')
})

test('14. Зміна налаштувань не змінює існуючі заняття', async ({ page, request }) => {
  let dialog = await createClass(page)

  await closeDialog(dialog)

  await setTestDurations(request, user, [
    {
      activity_type: 'class_type',
      type_code: 'lecture',
      duration_minutes: 120,
    },
  ])

  dialog = await openEdit(page)

  await expect(
    getField(dialog, 'start_at')
  ).toHaveValue('2026-12-17T13:10')

  await expect(
    getField(dialog, 'end_at')
  ).toHaveValue('2026-12-17T14:30')

  await expect(
    dialog.getByText('Фактична тривалість: 80 хв')
  ).toBeVisible()

  await expect(
    dialog.getByText('Налаштована тривалість: 120 хв')
  ).toBeVisible()

  await closeDialog(dialog)

  // Нове заняття вже використовує 120 хвилин

  dialog = await openCreate(page)

  await expect(
    getField(dialog, 'end_at')
  ).toHaveValue('2026-12-17T15:10')
})
