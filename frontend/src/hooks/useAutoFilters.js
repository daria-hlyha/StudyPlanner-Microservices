import { useEffect, useRef, useState } from 'react'

// Фільтри застосовуються в обробниках подій, а не під час ефектів.
export function useAutoFilters(initialFilters, onApply) {
  const [filters, setFilters] = useState(initialFilters)
  const [appliedFilters, setAppliedFilters] = useState(initialFilters)
  const applied = useRef(initialFilters)
  const timers = useRef(new Map())

  useEffect(() => {
    const pending = timers.current
    return () => {
      pending.forEach(clearTimeout)
      pending.clear()
    }
  }, [])

  function apply(name, value) {
    if (applied.current[name] === value) return
    const next = { ...applied.current, [name]: value }
    applied.current = next
    setAppliedFilters(next)
    onApply()
  }

  function handleFilterChange(event) {
    const { name, value } = event.target
    setFilters(previous => ({ ...previous, [name]: value }))
    clearTimeout(timers.current.get(name))
    timers.current.delete(name)

    if (value === '') {
      apply(name, '')
      return
    }

    if (name === 'academic_year' && !/^[0-9]{4}\/[0-9]{4}$/.test(value)) return
    if (name === 'semester' && (
      !/^[0-9]+$/.test(value) || Number(value) < 1 || Number(value) > 32767
    )) return

    if (['search', 'academic_year', 'semester'].includes(name)) {
      timers.current.set(name, setTimeout(() => {
        timers.current.delete(name)
        apply(name, value.trim())
      }, 300))
    } else {
      apply(name, value)
    }
  }

  function resetFilters() {
    timers.current.forEach(clearTimeout)
    timers.current.clear()
    const next = { ...initialFilters }
    applied.current = next
    setFilters(next)
    setAppliedFilters(next)
    onApply()
  }

  return { filters, appliedFilters, handleFilterChange, resetFilters }
}
