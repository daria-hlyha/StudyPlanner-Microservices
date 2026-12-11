
import { test, expect } from '@playwright/test'

import {
  getActivityDuration,
  calculateEndTime,
  calculateDuration,
} from '../src/utils/duration.js'

const settings = [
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
]

// Отримання налаштованої тривалості

test('01. Персональна тривалість лекції', () => {
  expect(
    getActivityDuration(settings, 'class_type', 'lecture')
  ).toBe(80)
})

test('02. Персональна тривалість практичного заняття', () => {
  expect(
    getActivityDuration(settings, 'class_type', 'practical')
  ).toBe(100)
})

test('03. Персональна тривалість читання', () => {
  expect(
    getActivityDuration(settings, 'session_type', 'reading')
  ).toBe(45)
})

test('04. Відсутній тип активності', () => {
  expect(
    getActivityDuration(settings, 'class_type', 'unknown')
  ).toBeNull()
})

// Автоматичний розрахунок завершення

test('05. Автоматичне завершення лекції', () => {
  expect(
    calculateEndTime('2026-12-17T08:00', 80)
  ).toBe('2026-12-17T09:20')
})

test('06. Автоматичне завершення практичного заняття', () => {
  expect(
    calculateEndTime('2026-12-17T07:45', 100)
  ).toBe('2026-12-17T09:25')
})

test('07. Автоматичне завершення навчальної сесії', () => {
  expect(
    calculateEndTime('2026-12-17T14:00', 45)
  ).toBe('2026-12-17T14:45')
})

test('08. Перехід через північ', () => {
  expect(
    calculateEndTime('2026-12-17T23:30', 100)
  ).toBe('2026-12-18T01:10')
})

test('09. Мінімальна тривалість', () => {
  expect(
    calculateEndTime('2026-12-17T10:00', 1)
  ).toBe('2026-12-17T10:01')
})

test('10. Максимальна тривалість', () => {
  expect(
    calculateEndTime('2026-12-17T10:00', 1440)
  ).toBe('2026-12-18T10:00')
})

// Фактична тривалість

test('11. Фактична тривалість лекції', () => {
  expect(
    calculateDuration(
      '2026-12-17T13:10',
      '2026-12-17T14:45'
    )
  ).toBe(95)
})

test('12. Перенесення заняття зі збереженням тривалості', () => {
  const duration = calculateDuration(
    '2026-12-17T13:10',
    '2026-12-17T14:45'
  )

  expect(
    calculateEndTime('2026-12-17T13:20', duration)
  ).toBe('2026-12-17T14:55')
})

test('13. Запізнення викладача', () => {
  expect(
    calculateDuration(
      '2026-12-17T13:20',
      '2026-12-17T14:45'
    )
  ).toBe(85)
})

test('14. Зміна типу заняття', () => {
  const duration = getActivityDuration(
    settings,
    'class_type',
    'practical'
  )

  expect(
    calculateEndTime('2026-12-17T10:00', duration)
  ).toBe('2026-12-17T11:40')
})

test('15. Збереження вручну встановленої тривалості', () => {
  const duration = calculateDuration(
    '2026-12-17T10:20',
    '2026-12-17T11:35'
  )

  expect(
    calculateEndTime('2026-12-17T12:00', duration)
  ).toBe('2026-12-17T13:15')
})

// Перевірка некоректних значень

test('16. Нульова тривалість', () => {
  expect(
    calculateEndTime('2026-12-17T10:00', 0)
  ).toBe('')
})

test('17. Від’ємна тривалість', () => {
  expect(
    calculateEndTime('2026-12-17T10:00', -10)
  ).toBe('')
})

test('18. Перевищення максимальної тривалості', () => {
  expect(
    calculateEndTime('2026-12-17T10:00', 1441)
  ).toBe('')
})

test('19. Некоректний час початку', () => {
  expect(
    calculateEndTime('invalid', 60)
  ).toBe('')
})

test('20. Завершення раніше початку', () => {
  expect(
    calculateDuration(
      '2026-12-17T11:00',
      '2026-12-17T10:00'
    )
  ).toBeNull()
})

test('21. Однаковий початок і завершення', () => {
  expect(
    calculateDuration(
      '2026-12-17T10:00',
      '2026-12-17T10:00'
    )
  ).toBeNull()
})

test('22. Відсутній час початку', () => {
  expect(
    calculateEndTime('', 95)
  ).toBe('')
})

test('23. Дробова тривалість', () => {
  expect(
    calculateEndTime('2026-12-17T10:00', 45.5)
  ).toBe('')
})

test('24. Фактична тривалість через північ', () => {
  expect(
    calculateDuration(
      '2026-12-17T23:30',
      '2026-12-18T00:45'
    )
  ).toBe(75)
})

test('25. Незалежність категорій активностей', () => {
  expect(
    getActivityDuration(settings, 'class_type', 'reading')
  ).toBeNull()
})
