import { useState } from 'react'
import { Save } from 'lucide-react'

import { useAuth } from '../../context/useAuth.js'
import { progressApi } from '../../api/progress.js'

import Modal from '../Modal.jsx'

function today() {
  const now = new Date()
  const offset = now.getTimezoneOffset() * 60000

  return new Date(now - offset).toISOString().slice(0, 10)
}

function addDays(dateText, days) {
  const date = new Date(`${dateText}T00:00:00`)
  date.setDate(date.getDate() + days)

  const offset = date.getTimezoneOffset() * 60000

  return new Date(date - offset).toISOString().slice(0, 10)
}

function buildForm(goal, fixedPlanId) {
  const start = goal?.start_date ?? today()

  return {
    title: goal?.title ?? '',
    plan_id: goal?.plan_id ?? fixedPlanId ?? '',
    module_id: goal?.module_id ?? '',
    target_count: goal?.target_count ?? '',
    start_date: start,
    end_date: goal?.end_date ?? addDays(start, 7),
  }
}

// Повідомлення про помилку перевірки даних від сервера
function getErrorMessage(error) {
  const detail = error.details?.detail

  if (typeof detail === 'string') {
    return detail === 'end_date must not be earlier than start_date'
      ? 'Дата завершення не може бути раніше дати початку.'
      : detail
  }

  return error.message
}

// Створення та редагування навчальної цілі.
// Для редагування Progress Service дозволяє змінювати назву,
// цільову кількість завдань і період; план і модуль задаються при створенні.
export default function GoalForm({
  open,
  goal = null,
  plans = [],
  modulesByPlan = {},
  fixedPlanId = null,
  onClose,
  onSaved,
}) {
  const { token } = useAuth()

  const [form, setForm] = useState(() => buildForm(goal, fixedPlanId))
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  const editing = Boolean(goal)
  const planModules = modulesByPlan[form.plan_id] ?? []

  const planTitle = plans.find((plan) => plan.id === form.plan_id)?.title
  const moduleTitle = planModules.find((module) => module.id === form.module_id)?.title

  function handleChange(event) {
    const { name, value } = event.target

    setForm((previous) => ({
      ...previous,
      [name]: value,
      ...(name === 'plan_id' ? { module_id: '' } : {}),
    }))

    setError('')
  }

  function handleClose() {
    if (!saving) {
      onClose()
    }
  }

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')

    const targetCount = Number(form.target_count)

    if (!form.title.trim()) {
      setError('Введіть назву навчальної цілі.')
      return
    }

    if (!Number.isInteger(targetCount) || targetCount < 1 || targetCount > 10000) {
      setError('Цільова кількість завдань має бути цілим числом від 1 до 10000.')
      return
    }

    if (!form.start_date || !form.end_date) {
      setError('Вкажіть період виконання цілі.')
      return
    }

    if (form.end_date < form.start_date) {
      setError('Дата завершення не може бути раніше дати початку.')
      return
    }

    const data = {
      title: form.title.trim(),
      target_count: targetCount,
      start_date: form.start_date,
      end_date: form.end_date,
    }

    setSaving(true)

    try {
      if (editing) {
        await progressApi.updateGoal(token, goal.goal_id, data)
      } else {
        await progressApi.createGoal(token, {
          ...data,
          plan_id: form.plan_id || null,
          module_id: form.module_id || null,
        })
      }

      onSaved(
        editing
          ? 'Навчальну ціль успішно оновлено.'
          : 'Навчальну ціль успішно створено.'
      )
    } catch (requestError) {
      setError(getErrorMessage(requestError))
    } finally {
      setSaving(false)
    }
  }

  return (
    <Modal
      open={open}
      title={editing ? 'Редагування навчальної цілі' : 'Нова навчальна ціль'}
      description="Ціль досягається, коли за обраний період виконано потрібну кількість завдань."
      onClose={handleClose}
      busy={saving}
      wide
    >
      <form className="resource-form" onSubmit={handleSubmit}>

        {error && (
          <div className="alert alert-error" role="alert">
            {error}
          </div>
        )}

        <div className="resource-form-grid">

          <label className="form-field resource-field-wide">
            <span>
              Назва цілі <span className="required-mark">*</span>
            </span>

            <input
              name="title"
              value={form.title}
              onChange={handleChange}
              placeholder="Наприклад, завершити 10 практичних робіт"
              maxLength={255}
              required
              disabled={saving}
            />
          </label>

          {editing || fixedPlanId ? (
            <div className="form-field">
              <span>Навчальний план</span>
              <p className="progress-readonly">
                {planTitle || (form.plan_id ? 'Навчальний план' : 'Усі навчальні плани')}
              </p>
            </div>
          ) : (
            <label className="form-field">
              <span>Навчальний план</span>

              <select
                name="plan_id"
                value={form.plan_id}
                onChange={handleChange}
                disabled={saving}
              >
                <option value="">Усі навчальні плани</option>

                {plans.map((plan) => (
                  <option key={plan.id} value={plan.id}>
                    {plan.title}
                  </option>
                ))}
              </select>
            </label>
          )}

          {editing ? (
            <div className="form-field">
              <span>Навчальний модуль</span>
              <p className="progress-readonly">
                {moduleTitle || (form.module_id ? 'Навчальний модуль' : 'Усі модулі')}
              </p>
            </div>
          ) : (
            <label className="form-field">
              <span>Навчальний модуль</span>

              <select
                name="module_id"
                value={form.module_id}
                onChange={handleChange}
                disabled={saving || !form.plan_id || planModules.length === 0}
              >
                <option value="">Усі модулі</option>

                {planModules.map((module) => (
                  <option key={module.id} value={module.id}>
                    {module.title}
                  </option>
                ))}
              </select>
            </label>
          )}

          <label className="form-field">
            <span>
              Цільова кількість завдань <span className="required-mark">*</span>
            </span>

            <input
              name="target_count"
              type="number"
              min={1}
              max={10000}
              step={1}
              value={form.target_count}
              onChange={handleChange}
              placeholder="Наприклад, 10"
              required
              disabled={saving}
            />
          </label>

          <div className="progress-form-dates">
            <label className="form-field">
              <span>
                Початок <span className="required-mark">*</span>
              </span>

              <input
                name="start_date"
                type="date"
                value={form.start_date}
                onChange={handleChange}
                required
                disabled={saving}
              />
            </label>

            <label className="form-field">
              <span>
                Завершення <span className="required-mark">*</span>
              </span>

              <input
                name="end_date"
                type="date"
                value={form.end_date}
                min={form.start_date || undefined}
                onChange={handleChange}
                required
                disabled={saving}
              />
            </label>
          </div>

        </div>

        <div className="modal-actions">
          <button
            type="button"
            className="button button-secondary"
            onClick={handleClose}
            disabled={saving}
          >
            Скасувати
          </button>

          <button
            type="submit"
            className="button button-primary"
            disabled={saving}
          >
            <Save size={17} />
            {saving
              ? 'Збереження...'
              : editing
                ? 'Зберегти зміни'
                : 'Створити ціль'}
          </button>
        </div>

      </form>
    </Modal>
  )
}
