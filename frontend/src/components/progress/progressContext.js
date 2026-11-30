import { createContext, useContext } from 'react'

// Стан відстеження завдань поточного навчального плану
export const ProgressContext = createContext(null)

// Повертає null, якщо компонент використовується поза навчальним планом
export function usePlanProgress() {
  return useContext(ProgressContext)
}
