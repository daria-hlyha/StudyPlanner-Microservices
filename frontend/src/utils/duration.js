
// Отримання налаштованої тривалості активності

export function getActivityDuration(
  settings,
  activityType,
  typeCode
) {
  return settings.find(
    (item) =>
      item.activity_type === activityType &&
      item.type_code === typeCode
  )?.duration_minutes ?? null
}

// Автоматичний розрахунок часу завершення

export function calculateEndTime(
  startAt,
  durationMinutes
) {
  if (
    !startAt ||
    !Number.isInteger(durationMinutes) ||
    durationMinutes < 1 ||
    durationMinutes > 1440
  ) {
    return ''
  }

  const start = new Date(startAt)

  if (Number.isNaN(start.getTime())) {
    return ''
  }

  const end = new Date(
    start.getTime() + durationMinutes * 60000
  )

  const localEnd = new Date(
    end.getTime() -
    end.getTimezoneOffset() * 60000
  )

  return localEnd.toISOString().slice(0, 16)
}

// Визначення фактичної тривалості активності

export function calculateDuration(startAt, endAt) {
  if (!startAt || !endAt) {
    return null
  }

  const start = new Date(startAt)
  const end = new Date(endAt)

  const duration = Math.round(
    (end.getTime() - start.getTime()) / 60000
  )

  if (!Number.isFinite(duration) || duration <= 0) {
    return null
  }

  return duration
}
