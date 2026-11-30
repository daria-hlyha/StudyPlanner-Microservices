import { useEffect, useState } from 'react'

import {
  CalendarDays,
  Plus,
  Pencil,
  Trash2,
  Save,
  Clock,
  BookOpen,
  FileText,
  Link2,
} from 'lucide-react'

import { useAuth } from '../../context/useAuth.js'
import { studyPlanApi } from '../../api/studyPlan.js'

import Modal from '../Modal.jsx'
import ConfirmDialog from '../ConfirmDialog.jsx'
import EmptyState from '../EmptyState.jsx'

function toLocalInput(value) {
  if (!value) return ''

  const date = new Date(value)

  if (Number.isNaN(date.getTime())) {
    return ''
  }

  return new Date(
    date.getTime() -
    date.getTimezoneOffset() * 60000
  ).toISOString().slice(0, 16)
}

function formatTime(value) {
  return new Date(value).toLocaleTimeString('uk-UA', {
    hour: '2-digit',
    minute: '2-digit',
  })
}

function getEventDate(item) {
  if (item.event_date) {
    return item.event_date
  }

  return toLocalInput(item.start_at).slice(0, 10)
}

function getDateParts(item) {
  const dateValue = getEventDate(item)

  if (!dateValue) {
    return {
      day: '—',
      month: 'Без дати',
      year: '',
    }
  }

  const date = new Date(`${dateValue}T12:00:00`)

  return {
    day: date.getDate(),

    month: date.toLocaleDateString('uk-UA', {
      day: 'numeric',
      month: 'long',
    }).replace(/^\d+\s*/, ''),

    year: date.getFullYear(),
  }
}

function safeUrl(value) {
  try {
    const url = new URL(value)

    return ['https:', 'http:'].includes(url.protocol)
      ? url.href
      : null
  } catch {
    return null
  }
}

function getEventColor(type) {
  if (type === 'deadline' || type === 'submission') {
    return 'event-danger'
  }

  if (type === 'defense' || type === 'retake') {
    return 'event-warning'
  }

  if (
    type === 'exam' ||
    type === 'credit' ||
    type === 'test' ||
    type === 'module_test'
  ) {
    return 'event-purple'
  }

  return 'event-blue'
}

function buildForm(item = {}) {
  return {
    title: item.title ?? '',
    event_type: item.event_type ?? '',
    description: item.description ?? '',
    event_url: item.event_url ?? '',

    context: item.class_id
      ? 'class'
      : item.task_id
        ? 'task'
        : item.subject_id
          ? 'subject'
          : 'plan',

    subject_id: item.subject_id ?? '',
    task_id: item.task_id ?? '',
    class_id: item.class_id ?? '',

    time_mode: item.start_at
      ? 'timed'
      : 'date',

    event_date: item.event_date ?? '',
    start_at: toLocalInput(item.start_at),
    end_at: toLocalInput(item.end_at),
  }
}

// Завантаження занять дисципліни

async function loadSubjectClasses(token, subjectId) {
  const items = []
  let offset = 0

  while (true) {
    const response = await studyPlanApi.getClasses(
      token,
      {
        subject_id: subjectId,
        limit: 100,
        offset,
      }
    )

    items.push(...response.items)
    offset += response.items.length

    if (
      response.items.length === 0 ||
      offset >= response.total
    ) {
      break
    }
  }

  return items
}

export default function EventsTab({
  structure,
  dictionaries,
  getLabel,
  onChanged,
}) {
  const { token } = useAuth()

  const [modalOpen, setModalOpen] = useState(false)
  const [editingEvent, setEditingEvent] = useState(null)

  const [form, setForm] = useState(buildForm())
  const [formError, setFormError] = useState('')
  const [saving, setSaving] = useState(false)

  const [deletingEvent, setDeletingEvent] = useState(null)
  const [deleting, setDeleting] = useState(false)
  const [deleteError, setDeleteError] = useState('')

  const [classes, setClasses] = useState([])
  const [classesLoading, setClassesLoading] =
    useState(false)
  const [classesError, setClassesError] = useState('')

  const eventTypes = dictionaries.event_type ?? []

  const subjects = structure.subjects
  const modules = structure.modules
  const tasks = structure.tasks

  // Сортування подій за датою та часом

  const events = [...structure.events].sort(
    (first, second) => {
      const firstDate =
        first.start_at ??
        `${first.event_date ?? '9999-12-31'}T00:00:00`

      const secondDate =
        second.start_at ??
        `${second.event_date ?? '9999-12-31'}T00:00:00`

      return (
        new Date(firstDate) -
        new Date(secondDate)
      )
    }
  )

  // Завантаження занять для вибраної дисципліни

  useEffect(() => {
    if (
      !modalOpen ||
      form.context !== 'class' ||
      !form.subject_id
    ) {
      return
    }

    let active = true

    async function loadClasses() {
      setClassesLoading(true)
      setClassesError('')

      try {
        const items = await loadSubjectClasses(
          token,
          form.subject_id
        )

        if (active) {
          setClasses(items)
        }
      } catch (requestError) {
        if (active) {
          setClasses([])
          setClassesError(requestError.message)
        }
      } finally {
        if (active) {
          setClassesLoading(false)
        }
      }
    }

    loadClasses()

    return () => {
      active = false
    }
  }, [
    token,
    modalOpen,
    form.context,
    form.subject_id,
  ])

  function getSubjectName(subjectId) {
    return subjects.find(
      (subject) => subject.id === subjectId
    )?.name ?? ''
  }

  function getTaskName(taskId) {
    return tasks.find(
      (task) => task.id === taskId
    )?.title ?? ''
  }

  function getTaskLabel(task) {
    const module = modules.find(
      (item) => item.id === task.module_id
    )

    return [
      getSubjectName(
        task.subject_id ?? module?.subject_id
      ),
      module?.title,
      task.title,
    ].filter(Boolean).join(' / ')
  }

  function getClassLabel(item) {
    const type = getLabel(
      'class_type',
      item.class_type
    )

    const number = item.class_number
      ? ` №${item.class_number}`
      : ''

    const date = new Date(
      item.start_at
    ).toLocaleDateString('uk-UA')

    return `${type}${number} — ${date}, ${formatTime(item.start_at)}`
  }

  // Створення події

  function openCreateModal() {
    setEditingEvent(null)
    setForm(buildForm())
    setClasses([])
    setClassesError('')
    setFormError('')
    setModalOpen(true)
  }

  // Редагування події

  function openEditModal(item) {
    setEditingEvent(item)
    setForm(buildForm(item))
    setClasses([])
    setClassesError('')
    setFormError('')
    setModalOpen(true)
  }

  function closeModal() {
    if (!saving) {
      setModalOpen(false)
      setFormError('')
    }
  }

  function handleChange(event) {
    const { name, value } = event.target

    setForm((previous) => ({
      ...previous,
      [name]: value,
    }))

    setFormError('')
  }

  function handleContextChange(event) {
    setForm((previous) => ({
      ...previous,
      context: event.target.value,
      subject_id: '',
      task_id: '',
      class_id: '',
    }))

    setClasses([])
    setClassesError('')
    setFormError('')
  }

  function handleSubjectChange(event) {
    setForm((previous) => ({
      ...previous,
      subject_id: event.target.value,
      class_id: '',
    }))

    setClasses([])
    setClassesError('')
    setFormError('')
  }

  function handleTimeModeChange(event) {
    setForm((previous) => ({
      ...previous,
      time_mode: event.target.value,
      event_date: '',
      start_at: '',
      end_at: '',
    }))

    setFormError('')
  }

  // Збереження події

  async function handleSubmit(event) {
    event.preventDefault()

    setFormError('')

    if (!form.title.trim()) {
      setFormError('Введіть назву події.')
      return
    }

    if (!form.event_type) {
      setFormError('Оберіть тип події.')
      return
    }

    if (
      form.context === 'subject' &&
      !form.subject_id
    ) {
      setFormError('Оберіть дисципліну.')
      return
    }

    if (
      form.context === 'task' &&
      !form.task_id
    ) {
      setFormError('Оберіть навчальне завдання.')
      return
    }

    if (
      form.context === 'class' &&
      !form.class_id
    ) {
      setFormError('Оберіть навчальне заняття.')
      return
    }

    if (
      form.event_url.trim() &&
      !safeUrl(form.event_url.trim())
    ) {
      setFormError(
        'Вкажіть коректне посилання HTTP або HTTPS.'
      )
      return
    }

    const data = {
      title: form.title.trim(),
      event_type: form.event_type,
      description: form.description.trim() || null,
      event_url: form.event_url.trim() || null,

      event_date: null,
      start_at: null,
      end_at: null,
    }

    // Подія без конкретного часу

    if (form.time_mode === 'date') {
      if (!form.event_date) {
        setFormError('Оберіть дату події.')
        return
      }

      data.event_date = form.event_date
    }

    // Подія з конкретним часом

    if (form.time_mode === 'timed') {
      const start = new Date(form.start_at)

      if (Number.isNaN(start.getTime())) {
        setFormError('Вкажіть дату та час початку.')
        return
      }

      data.start_at = start.toISOString()

      if (form.end_at) {
        const end = new Date(form.end_at)

        if (
          Number.isNaN(end.getTime()) ||
          end <= start
        ) {
          setFormError(
            'Час завершення повинен бути пізніше часу початку.'
          )
          return
        }

        data.end_at = end.toISOString()
      }
    }

    setSaving(true)

    try {
      if (editingEvent) {

        await studyPlanApi.updateEvent(
          token,
          editingEvent.id,
          data
        )

      } else {

        let context

        if (form.context === 'task') {
          context = {
            task_id: form.task_id,
          }
        } else if (form.context === 'class') {
        context = {
            class_id: form.class_id,
        }
        } else if (form.context === 'subject') {
          context = {
            plan_id: structure.plan.id,
            subject_id: form.subject_id,
          }
        } else {
          context = {
            plan_id: structure.plan.id,
          }
        }

        await studyPlanApi.createEvent(token, {
          ...data,
          ...context,
        })

      }

      setModalOpen(false)

      onChanged(
        editingEvent
          ? 'Важливу подію успішно оновлено.'
          : 'Важливу подію успішно створено.'
      )

    } catch (requestError) {
      setFormError(requestError.message)
    } finally {
      setSaving(false)
    }
  }

  // Видалення події

  function openDeleteDialog(item) {
    setDeletingEvent(item)
    setDeleteError('')
  }

  function closeDeleteDialog() {
    if (!deleting) {
      setDeletingEvent(null)
      setDeleteError('')
    }
  }

  async function handleDelete() {
    if (!deletingEvent) return

    setDeleting(true)
    setDeleteError('')

    try {
      await studyPlanApi.deleteEvent(
        token,
        deletingEvent.id
      )

      setDeletingEvent(null)

      onChanged(
        'Важливу подію успішно видалено.'
      )

    } catch (requestError) {
      setDeleteError(requestError.message)
    } finally {
      setDeleting(false)
    }
  }

  return (
    <section className="plan-section glass-panel">

      <div className="plan-section-header">

        <div>
          <h3>Важливі події</h3>

          <p>
            Дедлайни, захисти та іспити
            {' · '}
            Усього: {events.length}
          </p>
        </div>

        <button
          type="button"
          className="button button-primary"
          onClick={openCreateModal}
        >
          <Plus size={17} />
          Додати подію
        </button>

      </div>

      {/* Список важливих подій */}

      {events.length === 0 ? (

        <EmptyState
          icon={CalendarDays}
          title="Важливих подій поки немає"
          description="Додайте дедлайни, захисти, заліки або іспити."
          actionLabel="Додати подію"
          onAction={openCreateModal}
        />

      ) : (

        <div className="event-list">

          {events.map((item) => {

            const date = getDateParts(item)

            const subjectName = getSubjectName(
              item.subject_id
            )

            const taskName = getTaskName(
              item.task_id
            )

            const colorClass = getEventColor(
              item.event_type
            )

            return (
              <article
                key={item.id}
                className={`event-card ${colorClass}`}
              >

                <div className="event-date-block">

                <strong>{date.day}</strong>

                <span className="event-date-month">
                    {date.month}
                </span>

                <small className="event-date-year">
                    {date.year}
                </small>

                </div>

                <div className="class-card-copy">

                  <span className="event-type-label">
                    {getLabel(
                      'event_type',
                      item.event_type
                    )}
                  </span>

                  <h3>{item.title}</h3>

                  <div className="class-meta">

                    <span>
                      <Clock size={14} />

                      {item.start_at
                        ? formatTime(item.start_at)
                        : 'Увесь день'}

                      {item.end_at && (
                        <>
                          {' — '}
                          {formatTime(item.end_at)}
                        </>
                      )}
                    </span>

                    {item.end_at &&
                      toLocalInput(item.start_at).slice(0, 10) !==
                      toLocalInput(item.end_at).slice(0, 10) && (
                        <span>
                          До {new Date(item.end_at)
                            .toLocaleDateString('uk-UA')}
                        </span>
                    )}

                    {subjectName && (
                      <span>
                        <BookOpen size={14} />
                        {subjectName}
                      </span>
                    )}

                    {taskName && (
                      <span>
                        <FileText size={14} />
                        {taskName}
                      </span>
                    )}

                  </div>

                  {item.class_id && (
                    <span className="structure-caption">
                      Пов’язано з навчальним заняттям
                    </span>
                  )}

                  {!subjectName &&
                    !taskName &&
                    !item.class_id && (
                      <span className="structure-caption">
                        Загальна подія плану
                      </span>
                    )}

                  {item.description && (
                    <p className="class-description">
                      {item.description}
                    </p>
                  )}

                  {safeUrl(item.event_url) && (
                    <a
                      className="class-meeting-link"
                      href={safeUrl(item.event_url)}
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      <Link2 size={15} />
                      Відкрити посилання
                    </a>
                  )}

                </div>

                <div className="resource-card-actions">

                  <button
                    type="button"
                    className="icon-button"
                    title="Редагувати подію"
                    aria-label="Редагувати подію"
                    onClick={() => openEditModal(item)}
                  >
                    <Pencil size={16} />
                  </button>

                  <button
                    type="button"
                    className="icon-button icon-button-danger"
                    title="Видалити подію"
                    aria-label="Видалити подію"
                    onClick={() => openDeleteDialog(item)}
                  >
                    <Trash2 size={16} />
                  </button>

                </div>

              </article>
            )
          })}

        </div>

      )}

      {/* Створення та редагування події */}

      <Modal
        open={modalOpen}
        title={
          editingEvent
            ? 'Редагування важливої події'
            : 'Нова важлива подія'
        }
        description="Заплануйте дедлайн, захист, іспит або іншу подію."
        onClose={closeModal}
        busy={saving}
        wide
      >

        <form
          className="resource-form"
          onSubmit={handleSubmit}
        >

          {formError && (
            <div className="alert alert-error" role="alert">
              {formError}
            </div>
          )}

          <div className="resource-form-grid">

            <label className="form-field resource-field-wide">

              <span>
                Назва події
                <span className="required-mark"> *</span>
              </span>

              <input
                name="title"
                value={form.title}
                onChange={handleChange}
                maxLength={255}
                placeholder="Наприклад, захист практичної роботи"
                required
                disabled={saving}
              />

            </label>

            <label className="form-field">

              <span>
                Тип події
                <span className="required-mark"> *</span>
              </span>

              <select
                name="event_type"
                value={form.event_type}
                onChange={handleChange}
                required
                disabled={saving}
              >

                <option value="">
                  Оберіть тип події
                </option>

                {eventTypes.map((item) => (
                  <option
                    key={item.code}
                    value={item.code}
                  >
                    {item.label}
                  </option>
                ))}

              </select>

            </label>

            <label className="form-field">

              <span>Навчальний контекст</span>

              <select
                name="context"
                value={form.context}
                onChange={handleContextChange}
                disabled={saving || Boolean(editingEvent)}
              >

                <option value="plan">
                  Загальна подія плану
                </option>

                <option value="subject">
                  Навчальна дисципліна
                </option>

                <option value="task">
                  Навчальне завдання
                </option>

                <option value="class">
                  Навчальне заняття
                </option>

              </select>

            </label>

            {/* Вибір дисципліни */}

            {(form.context === 'subject' ||
              form.context === 'class') && (

              <label className="form-field resource-field-wide">

                <span>
                  Дисципліна
                  <span className="required-mark"> *</span>
                </span>

                <select
                  name="subject_id"
                  value={form.subject_id}
                  onChange={handleSubjectChange}
                  required
                  disabled={
                    saving || Boolean(editingEvent)
                  }
                >

                  <option value="">
                    Оберіть дисципліну
                  </option>

                  {subjects.map((subject) => (
                    <option
                      key={subject.id}
                      value={subject.id}
                    >
                      {subject.name}
                    </option>
                  ))}

                </select>

              </label>

            )}

            {/* Вибір завдання */}

            {form.context === 'task' && (

              <label className="form-field resource-field-wide">

                <span>
                  Навчальне завдання
                  <span className="required-mark"> *</span>
                </span>

                <select
                  name="task_id"
                  value={form.task_id}
                  onChange={handleChange}
                  required
                  disabled={
                    saving || Boolean(editingEvent)
                  }
                >

                  <option value="">
                    Оберіть завдання
                  </option>

                  {tasks.map((task) => (
                    <option
                      key={task.id}
                      value={task.id}
                    >
                      {getTaskLabel(task)}
                    </option>
                  ))}

                </select>

              </label>

            )}

            {/* Вибір навчального заняття */}

            {form.context === 'class' && (

              <label className="form-field resource-field-wide">

                <span>
                  Навчальне заняття
                  <span className="required-mark"> *</span>
                </span>

                <select
                  name="class_id"
                  value={form.class_id}
                  onChange={handleChange}
                  required
                  disabled={
                    saving ||
                    classesLoading ||
                    !form.subject_id ||
                    Boolean(editingEvent)
                  }
                >

                  <option value="">
                    {classesLoading
                      ? 'Завантаження занять...'
                      : 'Оберіть заняття'}
                  </option>

                  {editingEvent &&
                    form.class_id &&
                    !classes.some(
                      (item) => item.id === form.class_id
                    ) && (
                      <option value={form.class_id}>
                        Поточне пов’язане заняття
                      </option>
                    )}

                  {classes.map((item) => (
                    <option
                      key={item.id}
                      value={item.id}
                    >
                      {getClassLabel(item)}
                    </option>
                  ))}

                </select>

                {classesError && (
                  <small className="alert alert-error">
                    {classesError}
                  </small>
                )}

                {!classesLoading &&
                  !classesError &&
                  form.subject_id &&
                  classes.length === 0 &&
                  !editingEvent && (
                    <small className="structure-caption">
                      Для дисципліни поки немає занять.
                    </small>
                  )}

              </label>

            )}

            {/* Формат часу */}

            <label className="form-field resource-field-wide">

              <span>Формат дати та часу</span>

              <select
                name="time_mode"
                value={form.time_mode}
                onChange={handleTimeModeChange}
                disabled={saving}
              >

                <option value="date">
                  Увесь день — без конкретного часу
                </option>

                <option value="timed">
                  Конкретна дата та час
                </option>

              </select>

            </label>

            {form.time_mode === 'date' ? (

              <label className="form-field resource-field-wide">

                <span>
                  Дата події
                  <span className="required-mark"> *</span>
                </span>

                <input
                  type="date"
                  name="event_date"
                  value={form.event_date}
                  onChange={handleChange}
                  required
                  disabled={saving}
                />

              </label>

            ) : (

              <>

                <label className="form-field">

                  <span>
                    Початок події
                    <span className="required-mark"> *</span>
                  </span>

                  <input
                    type="datetime-local"
                    name="start_at"
                    value={form.start_at}
                    onChange={handleChange}
                    required
                    disabled={saving}
                  />

                </label>

                <label className="form-field">

                  <span>Завершення події</span>

                  <input
                    type="datetime-local"
                    name="end_at"
                    value={form.end_at}
                    onChange={handleChange}
                    min={form.start_at || undefined}
                    disabled={saving}
                  />

                </label>

              </>

            )}

            <label className="form-field resource-field-wide">

              <span>Посилання</span>

              <input
                type="url"
                name="event_url"
                value={form.event_url}
                onChange={handleChange}
                maxLength={2083}
                placeholder="https://..."
                disabled={saving}
              />

            </label>

            <label className="form-field resource-field-wide">

              <span>Опис та примітки</span>

              <textarea
                name="description"
                value={form.description}
                onChange={handleChange}
                placeholder="Додаткова інформація про подію"
                rows={3}
                disabled={saving}
              />

            </label>

          </div>

          <div className="modal-actions">

            <button
              type="button"
              className="button button-secondary"
              onClick={closeModal}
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
                : editingEvent
                  ? 'Зберегти зміни'
                  : 'Створити подію'}
            </button>

          </div>

        </form>

      </Modal>

      <ConfirmDialog
        open={Boolean(deletingEvent)}
        title="Видалення важливої події"
        description={
          `Видалити подію «${deletingEvent?.title ?? ''}»?`
        }
        onClose={closeDeleteDialog}
        onConfirm={handleDelete}
        busy={deleting}
        error={deleteError}
      />

    </section>
  )
}