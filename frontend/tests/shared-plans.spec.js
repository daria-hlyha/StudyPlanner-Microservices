
import { test, expect } from '@playwright/test'


// ==========================================================
// 1. ТЕСТОВІ ДАНІ
// ==========================================================

const TOKEN = 'mock-acl-test-token'

const USER_ID = '10000000-0000-4000-8000-000000000001'
const OWNER_ID = '10000000-0000-4000-8000-000000000002'

const OWN_PLAN_ID = '20000000-0000-4000-8000-000000000001'
const SHARED_PLAN_ID = '20000000-0000-4000-8000-000000000002'

const SUBJECT_ID = '30000000-0000-4000-8000-000000000001'
const MODULE_ID = '40000000-0000-4000-8000-000000000001'
const TASK_ID = '50000000-0000-4000-8000-000000000001'

const SESSION_ID = '60000000-0000-4000-8000-000000000001'
const EVENT_ID = '70000000-0000-4000-8000-000000000001'

const TIMESTAMP = '2026-12-11T12:00:00Z'


const USER = {
  user_id: USER_ID,
  username: 'acl_test_user',
  email: 'acl_test@example.com',
  full_name: 'ACL Test User',
  institution_or_group: null,
  is_active: true,
  roles: ['user'],
}


const OWN_PLAN = {
  id: OWN_PLAN_ID,
  user_id: USER_ID,
  title: 'Мій тестовий план',
  plan_type: 'academic',
  description: 'Власний навчальний план',
  start_date: '2026-12-01',
  end_date: '2026-12-31',
  created_at: TIMESTAMP,
  updated_at: TIMESTAMP,
}


const SHARED_PLAN = {
  id: SHARED_PLAN_ID,
  user_id: OWNER_ID,
  title: 'Спільний тестовий план',
  plan_type: 'academic',
  description: 'План іншого користувача',
  start_date: '2026-12-01',
  end_date: '2026-12-31',
  created_at: TIMESTAMP,
  updated_at: TIMESTAMP,
}


const SUBJECT = {
  id: SUBJECT_ID,
  name: 'Мікросервісна архітектура',
  short_name: 'МАтРС',
  academic_year: '2026/2027',
  semester: 7,
  assessment_type: null,
}


const MODULE = {
  id: MODULE_ID,
  plan_id: SHARED_PLAN_ID,
  subject_id: SUBJECT_ID,
  title: 'Розподілені системи',
  description: 'Навчальний модуль',
  position: 1,
}


const TASK = {
  id: TASK_ID,
  plan_id: SHARED_PLAN_ID,
  subject_id: SUBJECT_ID,
  module_id: MODULE_ID,
  task_type: 'practical_work',
  task_number: 4,
  title: 'Реалізація механізму ACL',
  description: 'Тестове навчальне завдання',
}


const SESSION = {
  id: SESSION_ID,
  plan_id: SHARED_PLAN_ID,
  subject_id: SUBJECT_ID,
  task_id: TASK_ID,
  session_type: 'self_study',
  title: 'Підготовка до практичної роботи',
  description: 'Тестова навчальна сесія',
  start_at: '2026-12-17T10:00:00Z',
  end_at: '2026-12-17T11:00:00Z',
}


const EVENT = {
  id: EVENT_ID,
  plan_id: SHARED_PLAN_ID,
  subject_id: SUBJECT_ID,
  task_id: TASK_ID,
  class_id: null,
  event_type: 'defense',
  title: 'Захист практичної роботи',
  description: 'Тестова важлива подія',
  event_date: '2026-12-18',
  start_at: null,
  end_at: null,
  event_url: null,
}


const SHARED_STRUCTURE = {
  plan: SHARED_PLAN,
  subjects: [SUBJECT],
  modules: [MODULE],
  tasks: [TASK],
  sessions: [SESSION],
  events: [EVENT],
}


const OWN_STRUCTURE = {
  plan: OWN_PLAN,
  subjects: [],
  modules: [],
  tasks: [],
  sessions: [],
  events: [],
}


// ==========================================================
// 2. ТЕСТОВІ ДОВІДНИКИ
// ==========================================================

const DICTIONARIES = {
  plan_type: [
    {
      code: 'academic',
      label: 'Навчальний',
    },
  ],

  task_type: [
    {
      code: 'practical_work',
      label: 'Практична робота',
    },
  ],

  session_type: [
    {
      code: 'self_study',
      label: 'Самостійна робота',
    },
  ],

  event_type: [
    {
      code: 'defense',
      label: 'Захист',
    },
  ],

  class_type: [],
  education_format: [],
  assessment_type: [],
}


// ==========================================================
// 3. ТЕСТОВИЙ ПРОГРЕС
// ==========================================================

const PLAN_PROGRESS = {
  scope_id: SHARED_PLAN_ID,
  total_tasks: 1,
  completed: 1,
  not_started: 0,
  in_progress: 0,
  postponed: 0,
  progress_percent: 100,
}


const MODULE_PROGRESS = {
  scope_id: MODULE_ID,
  total_tasks: 1,
  completed: 1,
  not_started: 0,
  in_progress: 0,
  postponed: 0,
  progress_percent: 100,
}


// ==========================================================
// 4. ДОПОМІЖНІ ФУНКЦІЇ
// ==========================================================

function buildSharedPlan(role = 'viewer') {
  return {
    ...SHARED_PLAN,

    access_id: '80000000-0000-4000-8000-000000000001',

    permissions: {
      role,
      can_view: true,
      can_comment: role === 'commenter',
      can_edit: false,
    },
  }
}


function paginate(items, url) {
  const limit = Number(
    url.searchParams.get('limit') ?? 50
  )

  const offset = Number(
    url.searchParams.get('offset') ?? 0
  )

  return {
    items: items.slice(offset, offset + limit),
    total: items.length,
    limit,
    offset,
  }
}


function filterPlans(items, url) {
  const search = (
    url.searchParams.get('search') ?? ''
  ).toLowerCase()

  const planType = url.searchParams.get('plan_type')

  return items.filter((plan) => {

    const matchesSearch =
      !search ||
      plan.title.toLowerCase().includes(search)

    const matchesType =
      !planType ||
      plan.plan_type === planType

    return matchesSearch && matchesType
  })
}


async function respond(route, data, status = 200) {
  await route.fulfill({
    status,
    contentType: 'application/json',
    body: JSON.stringify(data),
  })
}


// ==========================================================
// 5. MOCK API
// ==========================================================

async function setupMockApi(page, options = {}) {

  const state = {
    role: options.role ?? 'viewer',
    sharedPlans: options.sharedPlans ?? null,

    sharedListStatus: 200,
    structureStatus: 200,
    progressStatus: 200,

    revoked: false,

    requests: [],
    writeRequests: [],
    unexpectedRequests: [],
  }

  await page.addInitScript((token) => {
    sessionStorage.setItem(
      'studyplanner_access_token',
      token
    )
  }, TOKEN)

  await page.route(
    (url) => url.pathname.startsWith('/api/'),
    async (route) => {

    const request = route.request()
    const method = request.method()

    const url = new URL(request.url())
    const path = url.pathname

    state.requests.push({
      method,
      path,
      query: url.searchParams.toString(),
      authorization: request.headers().authorization,
    })


    // Фіксуємо будь-які операції запису

    if (method !== 'GET') {

      state.writeRequests.push({
        method,
        path,
      })

      return respond(
        route,
        { detail: 'Write operation forbidden' },
        403
      )
    }


    // ======================================
    // AUTH SERVICE
    // ======================================

    if (
      path === '/api/auth/api/v1/auth/verify'
    ) {
      return respond(route, {
        valid: true,
        user_id: USER_ID,
        roles: ['user'],
      })
    }

    if (
      path === '/api/auth/api/v1/users/me'
    ) {
      return respond(route, USER)
    }


    // ======================================
    // STUDY PLAN SERVICE
    // ======================================

    const studyPrefix = '/api/study-plan'

    if (path.startsWith(studyPrefix)) {

      const resource = path.slice(
        studyPrefix.length
      )

      // Довідники

      if (resource === '/dictionaries') {
        return respond(route, DICTIONARIES)
      }

      if (
        resource.startsWith('/dictionaries/')
      ) {

        const category = resource.split('/').pop()

        return respond(
          route,
          DICTIONARIES[category] ?? []
        )
      }


      // Власні навчальні плани

      if (resource === '/plans') {

        const items = filterPlans(
          [OWN_PLAN],
          url
        )

        return respond(
          route,
          paginate(items, url)
        )
      }


      // Спільні навчальні плани

      if (resource === '/plans/shared') {

        if (state.sharedListStatus !== 200) {
          return respond(
            route,
            { detail: 'Shared plans unavailable' },
            state.sharedListStatus
          )
        }

        const items = state.revoked
          ? []
          : (
              state.sharedPlans ??
              [buildSharedPlan(state.role)]
            )

        return respond(
          route,
          paginate(
            filterPlans(items, url),
            url
          )
        )
      }


      // Структура власного плану

      if (
        resource ===
        `/plans/${OWN_PLAN_ID}/structure`
      ) {
        return respond(route, OWN_STRUCTURE)
      }


      // Структура спільного плану

      if (
        resource ===
        `/plans/${SHARED_PLAN_ID}/structure`
      ) {

        if (state.revoked) {
          return respond(
            route,
            { detail: 'Study plan not found' },
            404
          )
        }

        if (state.structureStatus !== 200) {
          return respond(
            route,
            { detail: 'Study plan unavailable' },
            state.structureStatus
          )
        }

        return respond(route, SHARED_STRUCTURE)
      }


      // Власні дисципліни

      if (resource === '/subjects') {
        return respond(
          route,
          paginate([], url)
        )
      }


      // Налаштування тривалості

      if (resource === '/duration-settings') {
        return respond(route, {
          items: [],
        })
      }


      // Інші списки ресурсів власника

      if (
        [
          '/modules',
          '/tasks',
          '/sessions',
          '/events',
          '/classes',
        ].includes(resource)
      ) {
        return respond(
          route,
          paginate([], url)
        )
      }

    }


    // ======================================
    // PROGRESS SERVICE
    // ======================================

    const progressPrefix = '/api/progress'

    if (path.startsWith(progressPrefix)) {

      const resource = path.slice(
        progressPrefix.length
      )

      if (state.progressStatus !== 200) {
        return respond(
          route,
          { detail: 'Progress unavailable' },
          state.progressStatus
        )
      }

      if (
        resource ===
        `/progress/plans/${SHARED_PLAN_ID}`
      ) {
        return respond(route, PLAN_PROGRESS)
      }

      if (
        resource ===
        `/progress/plans/${SHARED_PLAN_ID}/modules`
      ) {
        return respond(route, [MODULE_PROGRESS])
      }

      if (
        resource ===
        `/progress/plans/${OWN_PLAN_ID}`
      ) {
        return respond(route, {
          ...PLAN_PROGRESS,
          scope_id: OWN_PLAN_ID,
          total_tasks: 0,
          completed: 0,
          progress_percent: 0,
        })
      }

      if (
        resource ===
        `/progress/plans/${OWN_PLAN_ID}/modules`
      ) {
        return respond(route, [])
      }

      if (
        resource === '/tasks' ||
        resource === '/goals'
      ) {
        return respond(route, [])
      }

    }


    // Невідомий запит не передається реальному серверу

    state.unexpectedRequests.push({
      method,
      path,
    })

    return respond(
      route,
      { detail: `Unexpected mock request: ${path}` },
      404
    )

  })

  return state
}


// ==========================================================
// 6. ДОПОМІЖНІ ФУНКЦІЇ ІНТЕРФЕЙСУ
// ==========================================================

async function openPlans(page) {

  await page.goto('/plans')

  await expect(
    page.getByRole('heading', {
      name: 'Мої навчальні плани',
      exact: true,
    })
  ).toBeVisible()
}


async function openSharedPlans(page) {

  await openPlans(page)

  await page.getByRole('button', {
    name: 'Спільні плани',
    exact: true,
  }).click()

  await expect(
    page.getByRole('heading', {
      name: 'Спільні навчальні плани',
      exact: true,
    })
  ).toBeVisible()
}


async function openSharedPlan(page) {

  await page.goto(`/plans/${SHARED_PLAN_ID}`)

  await expect(
    page.getByRole('heading', {
      name: SHARED_PLAN.title,
      exact: true,
    })
  ).toBeVisible()
}


async function openPlanTab(page, name) {

  await page.getByRole('navigation', {
    name: 'Розділи спільного навчального плану',
  }).getByRole('button', {
    name,
  }).click()
}


// ==========================================================
// 7. СПИСОК НАВЧАЛЬНИХ ПЛАНІВ
// ==========================================================

test('01. Відображення власних планів', async ({ page }) => {

  await setupMockApi(page)
  await openPlans(page)

  await expect(
    page.locator('.plan-card').getByRole(
      'heading',
      { name: OWN_PLAN.title }
    )
  ).toBeVisible()

  await expect(
    page.getByRole('button', {
      name: 'Створити план',
      exact: true,
    })
  ).toBeVisible()
})


test('02. Перемикання на спільні плани', async ({ page }) => {

  await setupMockApi(page)
  await openSharedPlans(page)

  await expect(
    page.locator('.plan-card').getByRole(
      'heading',
      { name: SHARED_PLAN.title }
    )
  ).toBeVisible()

  await expect(
    page.getByRole('heading', {
      name: OWN_PLAN.title,
      exact: true,
    })
  ).toHaveCount(0)
})


test('03. Відображення ролі Viewer', async ({ page }) => {

  await setupMockApi(page, {
    role: 'viewer',
  })

  await openSharedPlans(page)

  await expect(
    page.locator('.shared-plan-access')
  ).toHaveText('Viewer — Переглядач')
})


test('04. Відображення ролі Commenter', async ({ page }) => {

  await setupMockApi(page, {
    role: 'commenter',
  })

  await openSharedPlans(page)

  await expect(
    page.locator('.shared-plan-access')
  ).toHaveText('Commenter — Коментатор')
})


test('05. Відсутність кнопки створення', async ({ page }) => {

  await setupMockApi(page)
  await openSharedPlans(page)

  await expect(
    page.locator('.plan-card')
  ).toHaveCount(1)

  await expect(
    page.getByRole('button', {
      name: 'Створити план',
      exact: true,
    })
  ).toHaveCount(0)
})


test('06. Відсутність редагування та видалення', async ({ page }) => {

  await setupMockApi(page)
  await openSharedPlans(page)

  await expect(
    page.locator('.plan-card')
  ).toHaveCount(1)

  await expect(
    page.locator(
      '.plan-card .resource-card-actions'
    )
  ).toHaveCount(0)
})


test('07. Порожній список спільних планів', async ({ page }) => {

  await setupMockApi(page, {
    sharedPlans: [],
  })

  await openSharedPlans(page)

  await expect(
    page.getByText(
      'У вас ще немає спільних планів',
      { exact: true }
    )
  ).toBeVisible()

  await expect(
    page.locator('.plan-card')
  ).toHaveCount(0)
})


test('08. Пошук і фільтрація спільних планів', async ({ page }) => {

  const state = await setupMockApi(page)

  await openSharedPlans(page)

  const search = page.getByRole('searchbox', {
    name: 'Пошук навчального плану',
  })

  await search.fill('Неіснуючий план')

  await expect(
    page.getByText(
      'Навчальних планів не знайдено',
      { exact: true }
    )
  ).toBeVisible()

  await search.fill('Спільний')

  await expect(
    page.locator('.plan-card')
  ).toHaveCount(1)

  await page.getByLabel(
    'Тип навчального плану',
    { exact: true }
  ).selectOption('academic')

  await expect.poll(() =>
    state.requests.some((request) =>
      request.path.endsWith('/plans/shared') &&
      request.query.includes('plan_type=academic')
    )
  ).toBe(true)
})


test('09. Пагінація спільних планів', async ({ page }) => {

  const plans = Array.from(
    { length: 7 },
    (_, index) => ({
      ...buildSharedPlan(),

      id: `90000000-0000-4000-8000-${String(
        index + 1
      ).padStart(12, '0')}`,

      title: `Спільний план ${index + 1}`,
    })
  )

  const state = await setupMockApi(page, {
    sharedPlans: plans,
  })

  await openSharedPlans(page)

  await expect(
    page.locator('.plan-card')
  ).toHaveCount(6)

  await expect.poll(() =>
    state.requests.some((request) =>
      request.path.endsWith('/plans/shared') &&
      request.query.includes('limit=6') &&
      request.query.includes('offset=0')
    )
  ).toBe(true)
})


// ==========================================================
// 8. ПЕРЕГЛЯД СПІЛЬНОГО ПЛАНУ
// ==========================================================

test('10. Відкриття спільного плану', async ({ page }) => {

  await setupMockApi(page)
  await openSharedPlans(page)

  await page.locator('.plan-card')
    .getByRole('button', {
      name: 'Відкрити план',
    }).click()

  await expect(page).toHaveURL(
    `/plans/${SHARED_PLAN_ID}`
  )

  await expect(
    page.getByRole('heading', {
      name: SHARED_PLAN.title,
      exact: true,
    })
  ).toBeVisible()
})


test('11. Перегляд навчальних дисциплін', async ({ page }) => {

  await setupMockApi(page)
  await openSharedPlan(page)

  await expect(
    page.getByRole('heading', {
      name: SUBJECT.name,
      exact: true,
    })
  ).toBeVisible()
})


test('12. Перегляд навчальних модулів', async ({ page }) => {

  await setupMockApi(page)
  await openSharedPlan(page)

  await page.locator('summary')
    .filter({ hasText: SUBJECT.name })
    .click()

  await expect(
    page.getByRole('heading', {
      name: MODULE.title,
      exact: true,
    })
  ).toBeVisible()
})


test('13. Перегляд навчальних завдань', async ({ page }) => {

  await setupMockApi(page)
  await openSharedPlan(page)

  await page.locator('summary')
    .filter({ hasText: SUBJECT.name })
    .click()

  await page.locator('summary')
    .filter({ hasText: MODULE.title })
    .click()

  await expect(
    page.getByRole('heading', {
      name: TASK.title,
      exact: true,
    })
  ).toBeVisible()
})


test('14. Перегляд навчальних сесій', async ({ page }) => {

  await setupMockApi(page)
  await openSharedPlan(page)

  await openPlanTab(page, /Навчальні сесії/)

  await expect(
    page.getByRole('heading', {
      name: SESSION.title,
      exact: true,
    })
  ).toBeVisible()
})


test('15. Перегляд важливих подій', async ({ page }) => {

  await setupMockApi(page)
  await openSharedPlan(page)

  await openPlanTab(page, /Важливі події/)

  await expect(
    page.getByRole('heading', {
      name: EVENT.title,
      exact: true,
    })
  ).toBeVisible()
})


test('16. Перегляд прогресу', async ({ page }) => {

  await setupMockApi(page)
  await openSharedPlan(page)

  await openPlanTab(page, /Прогрес/)

  await expect(
    page.getByRole('heading', {
      name: 'Виконання навчального плану',
      exact: true,
    })
  ).toBeVisible()

  await expect(
    page.getByText(
      'Виконано 1 із 1 завдань',
      { exact: true }
    ).first()
  ).toBeVisible()
})


test('17. Збереження ролі після оновлення', async ({ page }) => {

  await setupMockApi(page, {
    role: 'commenter',
  })

  await openSharedPlan(page)

  await expect(
    page.locator('.shared-access-banner')
  ).toContainText('Commenter — Коментатор')

  await page.reload()

  await expect(
    page.locator('.shared-access-banner')
  ).toContainText('Commenter — Коментатор')
})


// ==========================================================
// 9. БЕЗПЕКА ТА ОБРОБКА ПОМИЛОК
// ==========================================================

test('18. Відсутність компонентів редагування', async ({ page }) => {

  await setupMockApi(page)
  await openSharedPlan(page)

  await page.locator('summary')
    .filter({ hasText: SUBJECT.name })
    .click()

  await page.locator('summary')
    .filter({ hasText: MODULE.title })
    .click()

  await expect(
    page.getByRole('button', {
      name: /Додати дисципліну|Додати модуль|Додати завдання/,
    })
  ).toHaveCount(0)

  await openPlanTab(page, /Навчальні сесії/)

  await expect(
    page.getByRole('button', {
      name: /Додати сесію|Редагувати сесію|Видалити сесію/,
    })
  ).toHaveCount(0)

  await openPlanTab(page, /Важливі події/)

  await expect(
    page.getByRole('button', {
      name: /Додати подію|Редагувати подію|Видалити подію/,
    })
  ).toHaveCount(0)
})


test('19. Відсутність синхронізації чужих завдань', async ({ page }) => {

  const state = await setupMockApi(page)

  await openSharedPlan(page)
  await openPlanTab(page, /Прогрес/)

  await expect(
    page.getByRole('heading', {
      name: 'Виконання навчального плану',
      exact: true,
    })
  ).toBeVisible()

  const synchronizationRequests =
    state.requests.filter((request) =>
      request.path.startsWith(
        '/api/progress/tasks'
      )
    )

  expect(synchronizationRequests).toHaveLength(0)

  expect(state.writeRequests).toHaveLength(0)
})


test('20. Відсутність операцій запису', async ({ page }) => {

  const state = await setupMockApi(page, {
    role: 'commenter',
  })

  await openSharedPlan(page)

  await openPlanTab(page, /Навчальні сесії/)

  await expect(
    page.getByRole('heading', {
      name: SESSION.title,
    })
  ).toBeVisible()

  await openPlanTab(page, /Важливі події/)

  await expect(
    page.getByRole('heading', {
      name: EVENT.title,
    })
  ).toBeVisible()

  await openPlanTab(page, /Прогрес/)

  await expect(
    page.getByRole('heading', {
      name: 'Виконання навчального плану',
    })
  ).toBeVisible()

  expect(state.writeRequests).toHaveLength(0)
  expect(state.unexpectedRequests).toHaveLength(0)
})


test('21. Обробка HTTP 403', async ({ page }) => {

  const state = await setupMockApi(page)

  state.structureStatus = 403

  await page.goto(`/plans/${SHARED_PLAN_ID}`)

  await expect(
    page.getByRole('alert').filter({
      hasText: 'доступ до нього відкликано',
    })
  ).toBeVisible()

  await expect(
    page.locator('.shared-access-banner')
  ).toHaveCount(0)
})


test('22. Обробка HTTP 404', async ({ page }) => {

  const state = await setupMockApi(page)

  state.structureStatus = 404

  await page.goto(`/plans/${SHARED_PLAN_ID}`)

  await expect(
    page.getByRole('alert').filter({
      hasText: 'Навчальний план не знайдено',
    })
  ).toBeVisible()
})


test('23. Обробка HTTP 503', async ({ page }) => {

  const state = await setupMockApi(page)

  state.sharedListStatus = 503

  await openSharedPlans(page)

  await expect(
    page.getByRole('alert').filter({
      hasText: 'Сервіс тимчасово недоступний',
    })
  ).toBeVisible()

  await expect(
    page.getByRole('button', {
      name: 'Повторити спробу',
    })
  ).toBeVisible()
})


test('24. Очищення даних після відкликання доступу', async ({ page }) => {

  const state = await setupMockApi(page)

  await openSharedPlan(page)

  state.revoked = true

  await page.locator('.shared-access-banner')
    .getByRole('button', {
      name: 'Оновити',
      exact: true,
    }).click()

  await expect(
    page.getByRole('alert').filter({
      hasText: 'доступ до нього відкликано',
    })
  ).toBeVisible()

  await expect(
    page.getByRole('heading', {
      name: SHARED_PLAN.title,
      exact: true,
    })
  ).toHaveCount(0)

  await expect(
    page.locator('.shared-access-banner')
  ).toHaveCount(0)
})


test('25. Збереження функціональності власного плану', async ({ page }) => {

  await setupMockApi(page)

  await page.goto(`/plans/${OWN_PLAN_ID}`)

  await expect(
    page.getByRole('heading', {
      name: OWN_PLAN.title,
      exact: true,
    })
  ).toBeVisible()

  await expect(
    page.getByRole('button', {
      name: 'Додати дисципліну',
      exact: true,
    })
  ).toBeVisible()

  await expect(
    page.locator('.shared-access-banner')
  ).toHaveCount(0)

  await expect(
    page.getByRole('navigation', {
      name: 'Розділи навчального плану',
    })
  ).toBeVisible()
})
