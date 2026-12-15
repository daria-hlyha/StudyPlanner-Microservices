import { useState } from 'react'

import {
  CalendarClock,
  Plus,
  Pencil,
  Trash2,
  Save,
  Clock,
  BookOpen,
  FileText,
  Settings,
} from 'lucide-react'

import { useAuth } from '../../context/useAuth.js'
import { studyPlanApi } from '../../api/studyPlan.js'

import Modal from '../Modal.jsx'
import ConfirmDialog from '../ConfirmDialog.jsx'
import EmptyState from '../EmptyState.jsx'
import DurationSettingsModal from './DurationSettingsModal.jsx'
import {
  getActivityDuration,
  calculateEndTime,
  calculateDuration,
} from '../../utils/duration.js'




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

function formatDate(value) {
  return new Date(value).toLocaleDateString('uk-UA', {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  })
}

function formatTime(value) {
  return new Date(value).toLocaleTimeString('uk-UA', {
    hour: '2-digit',
    minute: '2-digit',
  })
}

function buildForm(item = {}) {
  return {
    title: item.title ?? '',
    session_type: item.session_type ?? '',
    description: item.description ?? '',

    context: item.task_id
      ? 'task'
      : item.subject_id
        ? 'subject'
        : 'plan',

    subject_id: item.subject_id ?? '',
    task_id: item.task_id ?? '',

    start_at: toLocalInput(item.start_at),
    end_at: toLocalInput(item.end_at),
  }
}

export default function SessionsTab({
  structure,
  dictionaries,
  getLabel,
  onChanged,
}) {
  const { token } = useAuth()

  const [durationSettingsOpen, setDurationSettingsOpen] =
    useState(false)

  const [durationSettings, setDurationSettings] =
    useState([])

  const [openingCreate, setOpeningCreate] =
    useState(false)

  const [createError, setCreateError] =
    useState('')

  const [modalOpen, setModalOpen] = useState(false)
  const [editingSession, setEditingSession] =
    useState(null)

  const [form, setForm] = useState(buildForm())
  const [formError, setFormError] = useState('')
  const [saving, setSaving] = useState(false)

  const [deletingSession, setDeletingSession] =
    useState(null)

  const [deleting, setDeleting] = useState(false)
  const [deleteError, setDeleteError] = useState('')

  const sessionTypes = dictionaries.session_type ?? []

  const subjects = structure.subjects
  const modules = structure.modules
  const tasks = structure.tasks

  const sessions = [...structure.sessions].sort(
    (first, second) =>
      new Date(first.start_at) -
      new Date(second.start_at)
  )

  // Отримання навчального контексту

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

    const subjectName = getSubjectName(
      task.subject_id ?? module?.subject_id
    )

    return [
      subjectName,
      module?.title,
      task.title,
    ].filter(Boolean).join(' / ')
  }

  // Створення сесії


  // Створення навчальної сесії

  async function openCreateModal() {
    if (openingCreate) return

    setOpeningCreate(true)
    setCreateError('')
    setFormError('')

    try {
      const response =
        await studyPlanApi.getDurationSettings(token)

      setDurationSettings(response.items)

      setEditingSession(null)
      setForm(buildForm())
      setModalOpen(true)

    } catch (requestError) {
      setCreateError(
        'Не вдалося завантажити налаштування тривалості: ' +
        requestError.message
      )

    } finally {
      setOpeningCreate(false)
    }
  }


  // Редагування сесії


  // Редагування сесії

  async function openEditModal(session) {
    if (openingCreate) return

    setOpeningCreate(true)
    setCreateError('')
    setFormError('')

    try {
      const response =
        await studyPlanApi.getDurationSettings(token)

      setDurationSettings(response.items)

      setEditingSession(session)
      setForm(buildForm(session))
      setModalOpen(true)

    } catch (requestError) {
      setCreateError(
        'Не вдалося завантажити налаштування тривалості: ' +
        requestError.message
      )

    } finally {
      setOpeningCreate(false)
    }
  }


  function closeModal() {
    if (!saving) {
      setModalOpen(false)
      setFormError('')
    }
  }



  function handleChange(event) {
    const { name, value } = event.target

    setForm((previous) => {
      const updated = {
        ...previous,
        [name]: value,
      }

      // 1. Зміна типу навчальної сесії

      if (name === 'session_type') {

        const duration = getActivityDuration(
          durationSettings,
          'session_type',
          updated.session_type
        )

        updated.end_at = calculateEndTime(
          updated.start_at,
          duration
        )
      }

      // 2. Зміна часу початку сесії

      if (name === 'start_at') {

        // Отримання попередньої фактичної тривалості

        const previousDuration = calculateDuration(
          previous.start_at,
          previous.end_at
        )

        // Отримання налаштованої тривалості

        const configuredDuration = getActivityDuration(
          durationSettings,
          'session_type',
          updated.session_type
        )

        // Збереження фактичної тривалості,
        // якщо вона вже була визначена

        const duration =
          previousDuration ?? configuredDuration

        updated.end_at = calculateEndTime(
          updated.start_at,
          duration
        )
      }

      return updated
    })

    setFormError('')
  }



  function handleContextChange(event) {
    setForm((previous) => ({
      ...previous,
      context: event.target.value,
      subject_id: '',
      task_id: '',
    }))

    setFormError('')
  }

  // Створення та оновлення сесії

  async function handleSubmit(event) {
    event.preventDefault()

    setFormError('')

    if (!form.title.trim()) {
      setFormError('Введіть назву навчальної сесії.')
      return
    }

    if (!form.session_type) {
      setFormError('Оберіть тип навчальної сесії.')
      return
    }

    if (
      form.context === 'subject' &&
      !form.subject_id
    ) {
      setFormError('Оберіть навчальну дисципліну.')
      return
    }

    if (
      form.context === 'task' &&
      !form.task_id
    ) {
      setFormError('Оберіть навчальне завдання.')
      return
    }

    const start = new Date(form.start_at)
    const end = new Date(form.end_at)

    if (
      Number.isNaN(start.getTime()) ||
      Number.isNaN(end.getTime()) ||
      end <= start
    ) {
      setFormError(
        'Час завершення повинен бути пізніше часу початку.'
      )
      return
    }

    const data = {
      title: form.title.trim(),

      session_type: form.session_type,

      description:
        form.description.trim() || null,

      start_at: start.toISOString(),
      end_at: end.toISOString(),
    }

    setSaving(true)

    try {
      if (editingSession) {

        await studyPlanApi.updateSession(
          token,
          editingSession.id,
          data
        )

      } else {

        let context

        if (form.context === 'task') {
          context = {
            task_id: form.task_id,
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

        await studyPlanApi.createSession(token, {
          ...data,
          ...context,
        })

      }

      setModalOpen(false)

      onChanged(
        editingSession
          ? 'Навчальну сесію успішно оновлено.'
          : 'Навчальну сесію успішно створено.'
      )

    } catch (requestError) {
      setFormError(requestError.message)
    } finally {
      setSaving(false)
    }
  }

  // Видалення навчальної сесії

  function openDeleteDialog(session) {
    setDeletingSession(session)
    setDeleteError('')
  }

  function closeDeleteDialog() {
    if (!deleting) {
      setDeletingSession(null)
      setDeleteError('')
    }
  }

  async function handleDelete() {
    if (!deletingSession) return

    setDeleting(true)
    setDeleteError('')

    try {
      await studyPlanApi.deleteSession(
        token,
        deletingSession.id
      )

      setDeletingSession(null)

      onChanged(
        'Навчальну сесію успішно видалено.'
      )


    } catch (requestError) {
      setDeleteError(requestError.message)
    } finally {
      setDeleting(false)
    }
  }

  // Розрахунок фактичної тривалості сесії

  const formDuration = calculateDuration(
    form.start_at,
    form.end_at
  )

  return (
    <section className="plan-section glass-panel">

      {/* Верхня панель */}


      <div className="plan-section-header">

        <div>
          <h3>Навчальні сесії</h3>

          <p>
            Планування самостійного навчання
            {' · '}
            Усього: {sessions.length}
          </p>
        </div>


      <div className="duration-toolbar-actions">

        <button
          type="button"
          className="button button-secondary"
          onClick={() => setDurationSettingsOpen(true)}
        >
          <Settings size={17} />
          Налаштування тривалості
        </button>

        <button
          type="button"
          className="button button-primary"
          onClick={openCreateModal}
          disabled={openingCreate}
        >
          <Plus size={17} />
          Додати сесію
        </button>

      </div>


      </div>

      {createError && (
        <div className="alert alert-error" role="alert">
          {createError}
        </div>
      )}

      {/* Список навчальних сесій */}

      {sessions.length === 0 ? (

        <EmptyState
          icon={CalendarClock}
          title="Навчальних сесій поки немає"
          description="Заплануйте час для самостійного навчання, виконання робіт або підготовки до іспитів."
          actionLabel="Додати сесію"
          onAction={openCreateModal}
        />

      ) : (

        <div className="session-list">

          {sessions.map((session) => {

            const duration = Math.round(
              (
                new Date(session.end_at) -
                new Date(session.start_at)
              ) / 60000
            )

            const subjectName = getSubjectName(
              session.subject_id
            )

            const taskName = getTaskName(
              session.task_id
            )

            return (
              <article
                key={session.id}
                className="class-card session-card"
              >

                <div className="class-date-block">

                  <CalendarClock size={20} />

                  <strong>
                    {formatDate(session.start_at)}
                  </strong>

                  <span>
                    {formatTime(session.start_at)}
                    {' — '}
                    {formatTime(session.end_at)}
                  </span>

                  {formatDate(session.start_at) !==
                    formatDate(session.end_at) && (
                      <small>
                        До {formatDate(session.end_at)}
                      </small>
                    )}

                </div>

                <div className="class-card-copy">

                  <div className="class-type-row">

                    <span className="plan-type-label">
                      {getLabel(
                        'session_type',
                        session.session_type
                      )}
                    </span>

                  </div>

                  <h3>{session.title}</h3>

                  <div className="class-meta">

                    <span>
                      <Clock size={14} />
                      {duration} хв
                    </span>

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

                  {!subjectName && !taskName && (
                    <span className="structure-caption">
                      Загальна навчальна сесія плану
                    </span>
                  )}

                  {session.description && (
                    <p className="class-description">
                      {session.description}
                    </p>
                  )}

                </div>

                <div className="resource-card-actions">

                  <button
                    type="button"
                    className="icon-button"
                    title="Редагувати сесію"
                    aria-label="Редагувати сесію"
                    onClick={() => openEditModal(session)}
                    disabled={openingCreate}
                  >
                    <Pencil size={16} />
                  </button>

                  <button
                    type="button"
                    className="icon-button icon-button-danger"
                    title="Видалити сесію"
                    aria-label="Видалити сесію"
                    onClick={() => openDeleteDialog(session)}
                  >
                    <Trash2 size={16} />
                  </button>

                </div>

              </article>
            )
          })}

        </div>

      )}

      {/* Налаштування тривалості навчальних сесій */}

      {durationSettingsOpen && (
        <DurationSettingsModal
          token={token}
          activityType="session_type"
          onClose={() => setDurationSettingsOpen(false)}
        />
      )}

      {/* Створення та редагування */}

      <Modal
        open={modalOpen}
        title={
          editingSession
            ? 'Редагування навчальної сесії'
            : 'Нова навчальна сесія'
        }
        description="Заплануйте час для навчальної діяльності."
        onClose={closeModal}
        busy={saving}
        wide
      >

        <form
          className="resource-form"
          onSubmit={handleSubmit}
        >

          {formError && (
            <div
              className="alert alert-error"
              role="alert"
            >
              {formError}
            </div>
          )}

          <div className="resource-form-grid">

            <label className="form-field resource-field-wide">

              <span>
                Назва сесії
                <span className="required-mark"> *</span>
              </span>

              <input
                name="title"
                value={form.title}
                onChange={handleChange}
                maxLength={255}
                placeholder="Наприклад, підготовка до захисту"
                required
                disabled={saving}
              />

            </label>

            <label className="form-field">

              <span>
                Тип сесії
                <span className="required-mark"> *</span>
              </span>

              <select
                name="session_type"
                value={form.session_type}
                onChange={handleChange}
                required
                disabled={saving}
              >

                <option value="">
                  Оберіть тип сесії
                </option>

                {sessionTypes.map((item) => (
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
                disabled={saving || Boolean(editingSession)}
              >
                <option value="plan">
                  Загальна сесія плану
                </option>

                <option value="subject">
                  Навчальна дисципліна
                </option>

                <option value="task">
                  Навчальне завдання
                </option>
              </select>

            </label>

            {form.context === 'subject' && (

              <label className="form-field resource-field-wide">

                <span>
                  Дисципліна
                  <span className="required-mark"> *</span>
                </span>

                <select
                  name="subject_id"
                  value={form.subject_id}
                  onChange={handleChange}
                  required
                  disabled={
                    saving || Boolean(editingSession)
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

                {subjects.length === 0 && (
                  <small className="structure-caption">
                    Спочатку додайте дисципліну до плану.
                  </small>
                )}

              </label>

            )}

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
                    saving || Boolean(editingSession)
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

                {tasks.length === 0 && (
                  <small className="structure-caption">
                    Спочатку створіть навчальне завдання.
                  </small>
                )}

              </label>

            )}

            <label className="form-field">

              <span>
                Початок сесії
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

              <span>
                Завершення сесії
                <span className="required-mark"> *</span>
              </span>

              <input
                type="datetime-local"
                name="end_at"
                value={form.end_at}
                onChange={handleChange}
                min={form.start_at || undefined}
                required
                disabled={saving}
              />

              {formDuration !== null && (
                <small>
                  Тривалість сесії: {formDuration} хв
                </small>
              )}

            </label>

            <label className="form-field resource-field-wide">

              <span>Опис та примітки</span>

              <textarea
                name="description"
                value={form.description}
                onChange={handleChange}
                placeholder="Що необхідно опрацювати під час сесії"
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
                : editingSession
                  ? 'Зберегти зміни'
                  : 'Створити сесію'}

            </button>

          </div>

        </form>

      </Modal>

      {/* Підтвердження видалення */}

      <ConfirmDialog
        open={Boolean(deletingSession)}
        title="Видалення навчальної сесії"
        description={
          `Видалити сесію «${deletingSession?.title ?? ''}»?`
        }
        onClose={closeDeleteDialog}
        onConfirm={handleDelete}
        busy={deleting}
        error={deleteError}
      />

    </section>
  )
}