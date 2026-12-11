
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
let lesson
let session

test.use({
  timezoneId: 'Europe/Kyiv',
})

// ========================================
// ДОПОМІЖНА ФУНКЦІЯ ДЛЯ API
// ========================================

async function api(request, method, path, data) {
  return checkResponse(
    await studyRequest(
      request,
      user,
      method,
      path,
      data
    )
  )
}

// ========================================
// ПІДГОТОВКА ТЕСТОВИХ ДАНИХ
// ========================================

test.beforeAll(async ({ request }) => {
  user = await createTestUser(request)

  plan = await createTestPlan(request, user)

  subject = await createTestSubject(request, user)

  await api(
    request,
    'POST',
    `/plans/${plan.id}/subjects`,
    {
      subject_id: subject.id,
    }
  )

  // Навчальне заняття: 13:10–14:30

  lesson = await api(request, 'POST', '/classes', {
    subject_id: subject.id,
    class_type: 'lecture',
    class_number: 1,
    start_at: '2026-12-17T13:10:00+02:00',
    end_at: '2026-12-17T14:30:00+02:00',
    education_format: null,
    teacher: null,
    classroom: null,
    meeting_url: null,
    description: 'E2E Calendar Class',
  })

  // Навчальна сесія: 10:00–10:45

  session = await api(request, 'POST', '/sessions', {
    plan_id: plan.id,
    session_type: 'reading',
    title: 'E2E Calendar Session',
    start_at: '2026-12-17T10:00:00+02:00',
    end_at: '2026-12-17T10:45:00+02:00',
    description: 'E2E Calendar Session',
  })
})

test.beforeEach(async ({ page, request }) => {

  // Відновлення початкових налаштувань

  await resetTestDurations(request, user)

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
  ])

  // Відновлення початкового часу заняття

  await api(
    request,
    'PATCH',
    `/classes/${lesson.id}`,
    {
      class_type: 'lecture',
      start_at: '2026-12-17T13:10:00+02:00',
      end_at: '2026-12-17T14:30:00+02:00',
    }
  )

  // Відновлення початкового часу сесії

  await api(
    request,
    'PATCH',
    `/sessions/${session.id}`,
    {
      session_type: 'reading',
      start_at: '2026-12-17T10:00:00+02:00',
      end_at: '2026-12-17T10:45:00+02:00',
    }
  )

  // Фіксуємо дату лише в тестовому браузері

  await page.clock.setFixedTime(
    new Date('2026-12-17T12:00:00+02:00')
  )

  await authorizePage(page, user)

  await page.goto('/calendar')

await expect(
page.getByRole('heading', {
    name: 'Навчальний календар',
    exact: true,
    level: 2,
})
).toBeVisible()

  await expect(
    page.locator('.calendar-entry.calendar-type-class')
  ).toHaveCount(1)

  await expect(
    page.locator('.calendar-entry.calendar-type-session')
  ).toHaveCount(1)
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
// ДОПОМІЖНІ ФУНКЦІЇ ДЛЯ ІНТЕРФЕЙСУ
// ========================================

function getDialog(page) {
  return page.locator('dialog[open]')
}

function getField(dialog, name) {
  return dialog.locator(`#calendar-edit-${name}`)
}

function getMode(dialog) {
  return dialog.locator('#calendar-time-change-mode')
}

async function openDetails(page, kind) {
  await page.locator(
    `.calendar-entry.calendar-type-${kind}`
  ).first().click()

  const dialog = getDialog(page)

  await expect(dialog).toBeVisible()

  return dialog
}

async function openEditor(page, kind) {
  const details = await openDetails(page, kind)

  await details.getByRole('button', {
    name: 'Редагувати',
    exact: true,
  }).click()

  const dialog = getDialog(page)

  await expect(
    getField(dialog, 'start_at')
  ).toBeVisible()

  return dialog
}

async function saveRecord(dialog) {
  await dialog.getByRole('button', {
    name: 'Зберегти зміни',
    exact: true,
  }).click()

  await expect(dialog).toHaveCount(0)
}

// ========================================
// 1. ВІДОБРАЖЕННЯ НАВЧАЛЬНИХ ЗАПИСІВ
// ========================================

test('01. Відображення заняття та сесії в календарі', async ({ page }) => {

  await expect(
    page.locator('.calendar-entry.calendar-type-class')
  ).toBeVisible()

  await expect(
    page.locator('.calendar-entry.calendar-type-session')
  ).toContainText('E2E Calendar Session')
})

test('02. Відображення фактичної тривалості заняття', async ({ page }) => {
  const dialog = await openDetails(page, 'class')

  await expect(
    dialog.locator('.calendar-detail-row')
      .filter({ hasText: 'Тривалість' })
  ).toContainText('80 хв')
})

test('03. Відображення фактичної тривалості сесії', async ({ page }) => {
  const dialog = await openDetails(page, 'session')

  await expect(
    dialog.locator('.calendar-detail-row')
      .filter({ hasText: 'Тривалість' })
  ).toContainText('45 хв')
})

// ========================================
// 2. РЕДАГУВАННЯ НАВЧАЛЬНИХ ЗАНЯТЬ
// ========================================

test('04. Перенесення заняття зі збереженням тривалості', async ({ page }) => {
  const dialog = await openEditor(page, 'class')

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

test('05. Перенесення заняття зі збереженням завершення', async ({ page }) => {
  const dialog = await openEditor(page, 'class')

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

test('06. Зміна типу заняття в календарі', async ({ page }) => {
  const dialog = await openEditor(page, 'class')

  await getField(dialog, 'class_type')
    .selectOption('practical')

  await expect(
    getField(dialog, 'end_at')
  ).toHaveValue('2026-12-17T14:50')

  await expect(
    dialog.getByText('Налаштована тривалість: 100 хв')
  ).toBeVisible()
})

// ========================================
// 3. РЕДАГУВАННЯ НАВЧАЛЬНИХ СЕСІЙ
// ========================================

test('07. Перенесення навчальної сесії в календарі', async ({ page }) => {
  const dialog = await openEditor(page, 'session')

  await getField(dialog, 'start_at')
    .fill('2026-12-17T11:00')

  await expect(
    getField(dialog, 'end_at')
  ).toHaveValue('2026-12-17T11:45')

  await expect(
    dialog.getByText('Фактична тривалість: 45 хв')
  ).toBeVisible()

  // Для сесій немає перемикача режимів

  await expect(getMode(dialog)).toHaveCount(0)
})

test('08. Зміна типу навчальної сесії в календарі', async ({ page }) => {
  const dialog = await openEditor(page, 'session')

  await getField(dialog, 'session_type')
    .selectOption('defense_preparation')

  await expect(
    getField(dialog, 'end_at')
  ).toHaveValue('2026-12-17T11:15')

  await expect(
    dialog.getByText('Налаштована тривалість: 75 хв')
  ).toBeVisible()
})

test('09. Ручна зміна тривалості та перенесення сесії', async ({ page }) => {
  const dialog = await openEditor(page, 'session')

  await getField(dialog, 'end_at')
    .fill('2026-12-17T11:30')

  await getField(dialog, 'start_at')
    .fill('2026-12-17T14:00')

  await expect(
    getField(dialog, 'end_at')
  ).toHaveValue('2026-12-17T15:30')

  await expect(
    dialog.getByText('Фактична тривалість: 90 хв')
  ).toBeVisible()
})

// ========================================
// 4. ГРАНИЧНІ СЦЕНАРІЇ
// ========================================

test('10. Перехід через північ та дата завершення', async ({ page }) => {
  const dialog = await openEditor(page, 'session')

  await getField(dialog, 'session_type')
    .selectOption('defense_preparation')

  await getField(dialog, 'start_at')
    .fill('2026-12-17T23:30')

  await expect(
    getField(dialog, 'end_at')
  ).toHaveValue('2026-12-18T00:45')

  await saveRecord(dialog)

  await page.reload()

  const details = await openDetails(page, 'session')

  await expect(
    details.locator('.calendar-detail-row')
      .filter({ hasText: 'Дата завершення' })
  ).toBeVisible()

  await expect(
    details.locator('.calendar-detail-row')
      .filter({ hasText: 'Дата завершення' })
  ).toContainText('18')

  await expect(
    details.locator('.calendar-detail-row')
      .filter({ hasText: 'Тривалість' })
  ).toContainText('75 хв')
})

test('11. Заборона некоректного інтервалу часу', async ({ page, request }) => {
  const dialog = await openEditor(page, 'session')

  await getField(dialog, 'end_at')
    .fill('2026-12-17T09:00')

  await dialog.getByRole('button', {
    name: 'Зберегти зміни',
    exact: true,
  }).click()

  await expect(dialog).toBeVisible()

  await expect(
    dialog.locator('.alert-error')
  ).toBeVisible()

  // Перевіряємо, що Backend не змінив запис

  const record = await api(
    request,
    'GET',
    `/sessions/${session.id}`
  )

  expect(
    new Date(record.end_at).getTime()
  ).toBe(
    Date.parse('2026-12-17T10:45:00+02:00')
  )
})

// ========================================
// 5. ЗБЕРЕЖЕННЯ ТА СИНХРОНІЗАЦІЯ
// ========================================

test('12. Збереження заняття та оновлення календаря', async ({ page, request }) => {
  let dialog = await openEditor(page, 'class')

  await getMode(dialog)
    .selectOption('keep_duration')

  await getField(dialog, 'start_at')
    .fill('2026-12-17T15:00')

  await saveRecord(dialog)

  // Перевірка оновлення без перезавантаження

  await expect(
    page.locator('.calendar-entry.calendar-type-class')
  ).toContainText('15:00')

  // Перевірка збережених даних через API

  const record = await api(
    request,
    'GET',
    `/classes/${lesson.id}`
  )

  expect(
    new Date(record.start_at).getTime()
  ).toBe(
    Date.parse('2026-12-17T15:00:00+02:00')
  )

  expect(
    new Date(record.end_at).getTime()
  ).toBe(
    Date.parse('2026-12-17T16:20:00+02:00')
  )

  // Перевірка через навчальний розклад

  await page.goto('/classes')

  await page.getByRole('button', {
    name: 'Редагувати заняття',
    exact: true,
  }).click()

  dialog = getDialog(page)

  await expect(
    dialog.locator('[name="start_at"]')
  ).toHaveValue('2026-12-17T15:00')

  await expect(
    dialog.locator('[name="end_at"]')
  ).toHaveValue('2026-12-17T16:20')
})

test('13. Синхронізація календаря та навчального плану', async ({ page, request }) => {
  let dialog = await openEditor(page, 'session')

  await getField(dialog, 'start_at')
    .fill('2026-12-17T16:00')

  await saveRecord(dialog)

  await expect(
    page.locator('.calendar-entry.calendar-type-session')
  ).toContainText('16:00')

  const record = await api(
    request,
    'GET',
    `/sessions/${session.id}`
  )

  expect(
    new Date(record.end_at).getTime()
  ).toBe(
    Date.parse('2026-12-17T16:45:00+02:00')
  )

  // Перехід до навчального плану

  await page.goto(`/plans/${plan.id}`)

  await page.getByRole('navigation', {
    name: 'Розділи навчального плану',
  }).getByRole('button', {
    name: /Навчальні сесії|Сесії/i,
  }).click()

  await page.locator('.session-card')
    .filter({ hasText: 'E2E Calendar Session' })
    .getByRole('button', {
      name: 'Редагувати сесію',
      exact: true,
    }).click()

  dialog = getDialog(page)

  await expect(
    dialog.locator('[name="start_at"]')
  ).toHaveValue('2026-12-17T16:00')

  await expect(
    dialog.locator('[name="end_at"]')
  ).toHaveValue('2026-12-17T16:45')
})
