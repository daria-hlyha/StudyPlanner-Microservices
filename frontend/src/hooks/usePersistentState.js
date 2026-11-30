import { useEffect, useState } from 'react'

export default function usePersistentState(
  key,
  initialValue
) {
  const [value, setValue] = useState(() => {
    try {
      const savedValue = localStorage.getItem(key)

      if (savedValue !== null) {
        return JSON.parse(savedValue)
      }
    } catch {
      // Якщо збережені налаштування недоступні,
      // використовуємо початкове значення.
    }

    return initialValue
  })

  useEffect(() => {
    try {
      localStorage.setItem(
        key,
        JSON.stringify(value)
      )
    } catch {
      // Інтерфейс продовжує працювати,
      // навіть якщо localStorage недоступний.
    }
  }, [key, value])

  return [value, setValue]
}