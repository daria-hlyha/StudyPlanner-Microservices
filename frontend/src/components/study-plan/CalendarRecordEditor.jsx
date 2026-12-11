import { useState } from 'react'
import Modal from '../Modal.jsx'
import { calendarResources } from './calendarResources.js'
import {
  getActivityDuration,
  calculateEndTime,
  calculateDuration,
} from '../../utils/duration.js'

// Як і в інших формах проєкту, datetime-local використовує час браузера.
function localTime(value) {
  if (!value) return ''
  const date = new Date(value)
  return new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 16)
}

function buildForm(record) {
  return {
    ...record,
    start_at: localTime(record.start_at),
    end_at: localTime(record.end_at),
    time_mode: record.event_date ? 'date' : 'time',
  }
}

export default function CalendarRecordEditor({
  kind,
  record,
  token,
  dictionaries,
  durationSettings = [],
  onClose,
  onSaved,
}) {
  const [form, setForm] = useState(() => buildForm(record))
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [timeChangeMode, setTimeChangeMode] =
  useState('keep_duration')
  const resource = calendarResources[kind]

  // Визначення категорії навчальної активності

  const activityType =
    kind === 'class'
      ? 'class_type'
      : kind === 'session'
        ? 'session_type'
        : null

  // Фактична тривалість

  const formDuration = calculateDuration(
    form.start_at,
    form.end_at
  )

  // Налаштована тривалість

  const configuredDuration = activityType
    ? getActivityDuration(
        durationSettings,
        activityType,
        form[activityType]
      )
    : null

  const linkedClass = kind === 'event' && Boolean(record.direct_links?.class_id ?? record.class_id)


  function change(name, value) {
    setForm((previous) => {
      const updated = {
        ...previous,
        [name]: value,
      }

      // Для подій та завдань логіка не змінюється

      if (!activityType) {
        return updated
      }

      // Зміна типу заняття або сесії

      if (name === activityType) {
        const duration = getActivityDuration(
          durationSettings,
          activityType,
          updated[activityType]
        )

        updated.end_at = calculateEndTime(
          updated.start_at,
          duration
        )
      }

      // Зміна часу початку

      if (name === 'start_at') {

        // Збереження завершення університетського заняття

        if (
          kind === 'class' &&
          timeChangeMode === 'keep_end' &&
          previous.end_at
        ) {
          return updated
        }

        // Отримання фактичної тривалості

        const previousDuration = calculateDuration(
          previous.start_at,
          previous.end_at
        )

        // Отримання налаштованої тривалості

        const defaultDuration = getActivityDuration(
          durationSettings,
          activityType,
          updated[activityType]
        )

        const duration =
          previousDuration ?? defaultDuration

        updated.end_at = calculateEndTime(
          updated.start_at,
          duration
        )
      }

      return updated
    })

    setError('')
  }


  function field(name, label, type = 'text', options = {}) {
    return <div className="form-field">
      <label htmlFor={`calendar-edit-${name}`}>{label}</label>
      <input id={`calendar-edit-${name}`} type={type} value={form[name] ?? ''} onChange={(event) => change(name, event.target.value)} disabled={busy} {...options} />
    </div>
  }

  function select(name, label, category, optional = false) {
    return <div className="form-field">
      <label htmlFor={`calendar-edit-${name}`}>{label}</label>
      <select id={`calendar-edit-${name}`} value={form[name] ?? ''} required={!optional} disabled={busy} onChange={(event) => change(name, event.target.value)}>
        {optional && <option value="">Не визначено</option>}
        {(dictionaries[category] ?? []).map((item) => <option key={item.code} value={item.code}>{item.label}</option>)}
      </select>
    </div>
  }

  async function submit(event) {
    event.preventDefault()
    setError('')
    const nullable = (name) => String(form[name] ?? '').trim() || null
    const iso = (name) => {
      // Не змінюємо секунди/часовий зсув незміненого значення.
      if (form[name] === localTime(record[name])) return record[name] ?? null
      return form[name] ? new Date(form[name]).toISOString() : null
    }
    try {
      const data = { description: nullable('description') }
      if (kind !== 'class') {
        data.title = nullable('title')
        if (!data.title) throw new Error('Введіть назву.')
      }
      if (kind === 'task') {
        data.task_type = form.task_type
        data.task_number = form.task_number === '' || form.task_number == null ? null : Number(form.task_number)
      }
      if (kind === 'class') {
        data.class_type = form.class_type
        data.class_number = form.class_number === '' || form.class_number == null ? null : Number(form.class_number)
        data.education_format = nullable('education_format')
        for (const name of ['teacher', 'classroom', 'meeting_url']) data[name] = nullable(name)
      }
      if (kind === 'session') data.session_type = form.session_type
      if (kind === 'class' || kind === 'session') {
        data.start_at = iso('start_at')
        data.end_at = iso('end_at')
        if (!data.start_at || !data.end_at || new Date(data.end_at) <= new Date(data.start_at)) throw new Error('Час завершення має бути пізніше часу початку.')
      }
      if (kind === 'event') {
        data.event_type = form.event_type
        data.event_url = nullable('event_url')
        if (!linkedClass) {
          data.event_date = form.time_mode === 'date' ? nullable('event_date') : null
          data.start_at = form.time_mode === 'time' ? iso('start_at') : null
          data.end_at = form.time_mode === 'time' && form.event_type !== 'deadline' ? iso('end_at') : null
          if (!data.event_date && !data.start_at) throw new Error('Вкажіть дату або час початку.')
          if (data.end_at && new Date(data.end_at) <= new Date(data.start_at)) throw new Error('Час завершення має бути пізніше часу початку.')
        } else if (form.event_type === 'deadline') {
          throw new Error('Дедлайн не може успадковувати час заняття.')
        }
      }
      setBusy(true)
      await resource.update(token, record.id, data)
      onSaved()
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setBusy(false)
    }
  }

  return <Modal open title={`Редагування: ${resource.label}`} description="Навчальний контекст запису зберігається. Час вводиться за часовим поясом браузера." onClose={onClose} busy={busy} wide>
    <form className="resource-form" onSubmit={submit}>
      {error && <div className="alert alert-error" role="alert">{error}</div>}
      <div className="resource-form-grid">
        {kind !== 'class' && field('title', 'Назва', 'text', { required: true, maxLength: 255 })}
        {kind === 'task' && <>{select('task_type', 'Тип завдання', 'task_type')}{field('task_number', 'Номер завдання', 'number', { min: 1, max: 32767, step: 1 })}</>}
        {kind === 'class' && <>{select('class_type', 'Тип заняття', 'class_type')}{field('class_number', 'Номер заняття', 'number', { min: 1, max: 32767, step: 1 })}{select('education_format', 'Формат навчання', 'education_format', true)}{field('teacher', 'Викладач', 'text', { maxLength: 255 })}{field('classroom', 'Аудиторія', 'text', { maxLength: 100 })}{field('meeting_url', 'Посилання', 'url')}</>}
        {kind === 'session' && select('session_type', 'Тип сесії', 'session_type')}
        {kind === 'event' && <>{select('event_type', 'Тип події', 'event_type')}{field('event_url', 'Посилання', 'url')}{linkedClass ? <p>Дата та час успадковуються від заняття.</p> : <div className="form-field"><label htmlFor="calendar-edit-mode">Дата та час</label><select id="calendar-edit-mode" value={form.time_mode} disabled={busy} onChange={(event) => change('time_mode', event.target.value)}><option value="date">Увесь день</option><option value="time">Визначений час</option></select></div>}</>}
        {kind === 'event' && !linkedClass && form.time_mode === 'date' && field('event_date', 'Дата', 'date', { required: true })}

        {/* Режим перерахунку часу заняття */}

        {kind === 'class' && (
          <div className="form-field resource-field-wide">

            <label htmlFor="calendar-time-change-mode">
              При зміні початку заняття
            </label>

            <select
              id="calendar-time-change-mode"
              value={timeChangeMode}
              onChange={(event) =>
                setTimeChangeMode(event.target.value)
              }
              disabled={busy}
            >
              <option value="keep_duration">
                Зберігати тривалість заняття
              </option>

              <option
                value="keep_end"
                disabled={!form.end_at}
              >
                Зберігати час завершення
              </option>
            </select>

            <small>
              {timeChangeMode === 'keep_duration'
                ? 'Час завершення автоматично переноситься разом із початком заняття.'
                : 'Час завершення залишається незмінним, а тривалість перераховується.'}
            </small>

          </div>
        )}


        {(kind === 'class' ||
          kind === 'session' ||
          (kind === 'event' &&
            !linkedClass &&
            form.time_mode === 'time')) && (
          <>
            {field(
              'start_at',
              'Початок',
              'datetime-local',
              { required: true }
            )}

            {!(kind === 'event' &&
              form.event_type === 'deadline') && (
              <div className="calendar-end-field">

                {field(
                  'end_at',
                  'Завершення',
                  'datetime-local',
                  { required: kind !== 'event' }
                )}

                {activityType && (
                  <div className="calendar-duration-info">

                    {formDuration !== null && (
                      <small>
                        Фактична тривалість: {formDuration} хв
                      </small>
                    )}

                    {configuredDuration !== null && (
                      <small>
                        Налаштована тривалість: {configuredDuration} хв
                      </small>
                    )}

                  </div>
                )}

              </div>
            )}
          </>
        )}

        <div className="form-field resource-field-wide"><label htmlFor="calendar-edit-description">Опис та примітки</label><textarea id="calendar-edit-description" rows={3} value={form.description ?? ''} onChange={(event) => change('description', event.target.value)} disabled={busy}/></div>
      </div>
      <div className="modal-actions"><button type="button" className="button button-secondary" onClick={onClose} disabled={busy}>Скасувати</button><button type="submit" className="button button-primary" disabled={busy}>{busy ? 'Збереження...' : 'Зберегти зміни'}</button></div>
    </form>
  </Modal>
}
