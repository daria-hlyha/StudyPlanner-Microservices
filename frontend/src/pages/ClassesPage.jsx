import { useEffect, useState } from 'react'

import {
  CalendarDays,
  CalendarClock,
  Clock,
  Plus,
  Search,
  Pencil,
  Trash2,
  Save,
  RotateCcw,
  Video,
  MapPin,
  UserRound,
  Settings,
} from 'lucide-react'

import { Link } from 'react-router-dom'

import { useAuth } from '../context/useAuth.js'
import { studyPlanApi } from '../api/studyPlan.js'
import { useAutoFilters } from '../hooks/useAutoFilters.js'

import Modal from '../components/Modal.jsx'
import ConfirmDialog from '../components/ConfirmDialog.jsx'
import EmptyState from '../components/EmptyState.jsx'
import Pagination from '../components/Pagination.jsx'
import DurationSettingsModal from '../components/study-plan/DurationSettingsModal.jsx'

import {
  getActivityDuration,
  calculateEndTime,
  calculateDuration,
} from '../utils/duration.js'





const PAGE_SIZE = 8

const EMPTY_FILTERS = {
  search: '',
  subject_id: '',
  class_type: '',
  education_format: '',
}

// Перетворення серверного часу
// на локальний час браузера

function toLocalInput(value) {
  if (!value) return ''

  const date = new Date(value)

  if (Number.isNaN(date.getTime())) {
    return ''
  }

  const localDate = new Date(
    date.getTime() -
    date.getTimezoneOffset() * 60000
  )

  return localDate.toISOString().slice(0, 16)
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
    subject_id: item.subject_id ?? '',
    class_type: item.class_type ?? '',
    class_number: item.class_number ?? '',
    education_format: item.education_format ?? '',
    start_at: toLocalInput(item.start_at),
    end_at: toLocalInput(item.end_at),
    teacher: item.teacher ?? '',
    classroom: item.classroom ?? '',
    meeting_url: item.meeting_url ?? '',
    description: item.description ?? '',
  }
}

// Завантаження всіх дисциплін

async function loadAllSubjects(token) {
  const items = []
  let offset = 0

  while (true) {
    const response = await studyPlanApi.getSubjects(
      token,
      {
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

function safeMeetingUrl(value) {
  try {
    const url = new URL(value)

    return ['https:', 'http:'].includes(url.protocol)
      ? url.href
      : null
  } catch {
    return null
  }
}

export default function ClassesPage() {
  const { token } = useAuth()

  const [durationSettingsOpen, setDurationSettingsOpen] =
  useState(false)

  const [durationSettings, setDurationSettings] =
    useState([])

  const [openingCreate, setOpeningCreate] =
    useState(false)

  const [timeChangeMode, setTimeChangeMode] =
    useState('keep_duration')

  const [classes, setClasses] = useState([])
  const [subjects, setSubjects] = useState([])
  const [dictionaries, setDictionaries] = useState({})

  const [total, setTotal] = useState(0)
  const [offset, setOffset] = useState(0)

  const [loading, setLoading] = useState(true)
  const [hasLoaded, setHasLoaded] = useState(false)
  const [revision, setRevision] = useState(0)

  const [error, setError] = useState('')
  const [message, setMessage] = useState('')

  const { filters, appliedFilters, handleFilterChange, resetFilters } =
    useAutoFilters(EMPTY_FILTERS, () => {
      setOffset(0)
      setLoading(true)
      setError('')
    })



  const [modalOpen, setModalOpen] = useState(false)
  const [editingClass, setEditingClass] = useState(null)

  const [form, setForm] = useState(buildForm())
  const [formError, setFormError] = useState('')
  const [saving, setSaving] = useState(false)

  const [deletingClass, setDeletingClass] = useState(null)
  const [deleting, setDeleting] = useState(false)
  const [deleteError, setDeleteError] = useState('')

  // Завантаження занять і довідників

  useEffect(() => {
    let active = true

    async function loadData() {
      try {
        const [
          response,
          allSubjects,
          allDictionaries,
        ] = await Promise.all([
          studyPlanApi.getClasses(token, {
            ...appliedFilters,
            limit: PAGE_SIZE,
            offset,
          }),

          loadAllSubjects(token),

          studyPlanApi.getDictionaries(),
        ])

        if (!active) return

        setClasses(response.items)
        setTotal(response.total)
        setHasLoaded(true)
        setSubjects(allSubjects)
        setDictionaries(allDictionaries)
        setError('')
      } catch (requestError) {
        if (active) {
          setError(requestError.message)
        }
      } finally {
        if (active) {
          setLoading(false)
        }
      }
    }

    loadData()

    return () => {
      active = false
    }
  }, [token, appliedFilters, offset, revision])

  function reloadData() {
    setLoading(true)
    setError('')
    setRevision((previous) => previous + 1)
  }

  function getLabel(category, code) {
    return dictionaries[category]?.find(
      (item) => item.code === code
    )?.label ?? code ?? 'Не визначено'
  }

  function getSubjectName(subjectId) {
    return subjects.find(
      (subject) => subject.id === subjectId
    )?.name ?? 'Навчальна дисципліна'
  }

  // Пошук і фільтрація

  function changePage(newOffset) {
    setOffset(newOffset)
    setLoading(true)
    setError('')
  }

  const hasFilters = Object.values(
    appliedFilters
  ).some(Boolean)

  // Створення та редагування

  // Створення навчального заняття

  async function openCreateModal() {
    if (openingCreate) return

    setOpeningCreate(true)
    setMessage('')
    setFormError('')

    try {
      const response =
        await studyPlanApi.getDurationSettings(token)

      setDurationSettings(response.items)

      setTimeChangeMode('keep_duration')

      setEditingClass(null)
      setForm(buildForm())
      setModalOpen(true)

    } catch (requestError) {
      setMessage(
        'Не вдалося завантажити налаштування тривалості: ' +
        requestError.message
      )

    } finally {
      setOpeningCreate(false)
    }
  }




  // Редагування навчального заняття

  async function openEditModal(item) {
    if (openingCreate) return

    setOpeningCreate(true)
    setMessage('')
    setFormError('')

    try {
      const response =
        await studyPlanApi.getDurationSettings(token)

      setDurationSettings(response.items)

      setTimeChangeMode('keep_duration')

      setEditingClass(item)
      setForm(buildForm(item))
      setModalOpen(true)

    } catch (requestError) {
      setMessage(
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



  function handleFormChange(event) {
    const { name, value } = event.target

    setForm((previous) => {
      const updated = {
        ...previous,
        [name]: value,
      }

      // 1. Зміна типу навчального заняття

      if (name === 'class_type') {

        const duration = getActivityDuration(
          durationSettings,
          'class_type',
          updated.class_type
        )

        updated.end_at = calculateEndTime(
          updated.start_at,
          duration
        )
      }

      // 2. Зміна часу початку заняття

      if (name === 'start_at') {

        // Режим збереження часу завершення

        if (
          timeChangeMode === 'keep_end' &&
          previous.end_at
        ) {
          return updated
        }

        // Режим збереження тривалості

        const previousDuration = calculateDuration(
          previous.start_at,
          previous.end_at
        )

        const configuredDuration = getActivityDuration(
          durationSettings,
          'class_type',
          updated.class_type
        )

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



  // Збереження заняття

  async function handleSubmit(event) {
    event.preventDefault()

    setFormError('')
    setMessage('')

    if (!form.subject_id || !form.class_type) {
      setFormError(
        'Оберіть дисципліну та тип заняття.'
      )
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

    if (
      form.meeting_url.trim() &&
      !safeMeetingUrl(form.meeting_url.trim())
    ) {
      setFormError(
        'Вкажіть коректне посилання HTTP або HTTPS.'
      )
      return
    }

    const data = {
      subject_id: form.subject_id,
      class_type: form.class_type,

      class_number:
        form.class_number === ''
          ? null
          : Number(form.class_number),

      education_format:
        form.education_format || null,

      start_at: start.toISOString(),
      end_at: end.toISOString(),

      teacher: form.teacher.trim() || null,
      classroom: form.classroom.trim() || null,
      meeting_url: form.meeting_url.trim() || null,
      description: form.description.trim() || null,
    }

    setSaving(true)

    try {
      if (editingClass) {
        await studyPlanApi.updateClass(
          token,
          editingClass.id,
          data
        )

        setMessage(
          'Навчальне заняття успішно оновлено.'
        )
      } else {
        await studyPlanApi.createClass(token, data)

        setOffset(0)

        setMessage(
          'Навчальне заняття успішно створено.'
        )
      }

      setModalOpen(false)
      reloadData()

    } catch (requestError) {
      setFormError(requestError.message)
    } finally {
      setSaving(false)
    }
  }

  // Видалення заняття

  function openDeleteDialog(item) {
    setDeletingClass(item)
    setDeleteError('')
  }

  function closeDeleteDialog() {
    if (!deleting) {
      setDeletingClass(null)
      setDeleteError('')
    }
  }

  async function handleDelete() {
    if (!deletingClass) return

    setDeleting(true)
    setDeleteError('')
    setMessage('')

    try {
      await studyPlanApi.deleteClass(
        token,
        deletingClass.id
      )

      setDeletingClass(null)

      setMessage(
        'Навчальне заняття успішно видалено.'
      )

      if (classes.length === 1 && offset > 0) {
        setOffset(Math.max(0, offset - PAGE_SIZE))
      }

      reloadData()


    } catch (requestError) {
      setDeleteError(requestError.message)
    } finally {
      setDeleting(false)
    }
  }

  // Розрахунок фактичної тривалості заняття

  const formDuration = calculateDuration(
    form.start_at,
    form.end_at
  )

  const configuredDuration = getActivityDuration(
    durationSettings,
    'class_type',
    form.class_type
  )

  return (
    <div className="page-stack">

      {/* Верхня панель */}


      <section className="resource-toolbar glass-panel">

        <div className="resource-toolbar-info">

          <div className="resource-main-icon">
            <CalendarDays size={25} />
          </div>

          <div>
            <h2>Мій навчальний розклад</h2>

            <p>
              {loading && hasLoaded
                ? 'Оновлення результатів...'
                : loading || error
                ? 'Планування навчальних занять'
                : `${hasFilters ? 'Знайдено' : 'Усього занять'}: ${total}`}
            </p>
          </div>

        </div>


        <div className="duration-toolbar-actions">

          <button
            type="button"
            className="button button-secondary"
            onClick={() => setDurationSettingsOpen(true)}
          >
            <Settings size={18} />
            Налаштування тривалості
          </button>

          <button
            type="button"
            className="button button-primary"
            onClick={openCreateModal}
            disabled={loading || Boolean(error) || openingCreate}
          >
            <Plus size={18} />
            Додати заняття
          </button>

        </div>


      </section>

      {message && (
        <div
          className="alert alert-success"
          role="status"
        >
          {message}
        </div>
      )}

      {/* Фільтри */}

      <form
        className="resource-filters class-filters glass-panel"
        onSubmit={(event) => event.preventDefault()}
      >

        <div className="resource-search">

          <Search size={17} />

          <input
            type="search"
            name="search"
            value={filters.search}
            onChange={handleFilterChange}
            placeholder="Пошук заняття..."
            aria-label="Пошук заняття"
            maxLength={255}
          />

        </div>

        <select
          name="subject_id"
          value={filters.subject_id}
          onChange={handleFilterChange}
          aria-label="Навчальна дисципліна"
        >
          <option value="">Усі дисципліни</option>

          {subjects.map((subject) => (
            <option
              key={subject.id}
              value={subject.id}
            >
              {subject.short_name || subject.name}
            </option>
          ))}
        </select>

        <select
          name="class_type"
          value={filters.class_type}
          onChange={handleFilterChange}
          aria-label="Тип заняття"
        >
          <option value="">Усі типи занять</option>

          {(dictionaries.class_type ?? []).map(
            (item) => (
              <option
                key={item.code}
                value={item.code}
              >
                {item.label}
              </option>
            )
          )}
        </select>

        <select
          name="education_format"
          value={filters.education_format}
          onChange={handleFilterChange}
          aria-label="Формат навчання"
        >
          <option value="">Усі формати</option>

          {(dictionaries.education_format ?? []).map(
            (item) => (
              <option
                key={item.code}
                value={item.code}
              >
                {item.label}
              </option>
            )
          )}
        </select>

        <button
          type="button"
          className="filter-reset-button"
          title="Скинути фільтри"
          aria-label="Скинути фільтри"
          onClick={resetFilters}
        >
          <RotateCcw size={16} />
          <span>Скинути</span>
        </button>

      </form>

      {/* Список занять */}

      {loading && !hasLoaded ? (

        <div className="resource-loading glass-panel">
          <div
            className="resource-spinner"
            aria-hidden="true"
          />

          <p role="status">
            Завантаження навчальних занять...
          </p>
        </div>

      ) : error ? (

        <section className="resource-loading glass-panel">

          <div className="alert alert-error" role="alert">
            {error}
          </div>

          <button
            type="button"
            className="button button-secondary"
            onClick={reloadData}
          >
            <RotateCcw size={17} />
            Повторити спробу
          </button>

        </section>

      ) : classes.length === 0 ? (

        <EmptyState
          icon={CalendarDays}
          title={
            hasFilters
              ? 'Занять не знайдено'
              : 'Навчальний розклад поки порожній'
          }
          description={
            hasFilters
              ? 'Спробуйте змінити параметри пошуку.'
              : 'Додайте лекції, практичні або інші навчальні заняття.'
          }
          actionLabel={
            hasFilters ? undefined : 'Додати заняття'
          }
          onAction={openCreateModal}
        />

      ) : (

        <>

          <section className="class-list">

            {classes.map((item) => (

              <article
                key={item.id}
                className="class-card glass-panel"
              >

                <div className="class-date-block">

                  <CalendarClock size={20} />

                  <strong>
                    {formatDate(item.start_at)}
                  </strong>

                  <span>
                    {formatTime(item.start_at)}
                    {' — '}
                    {formatTime(item.end_at)}
                  </span>

                  {formatDate(item.start_at) !==
                    formatDate(item.end_at) && (
                      <small>
                        До {formatDate(item.end_at)}
                      </small>
                    )}

                </div>

                <div className="class-card-copy">

                  <div className="class-type-row">

                    <span className="plan-type-label">
                      {getLabel(
                        'class_type',
                        item.class_type
                      )}

                      {item.class_number
                        ? ` №${item.class_number}`
                        : ''}
                    </span>

                    {item.education_format && (
                      <span className="class-format">
                        {getLabel(
                          'education_format',
                          item.education_format
                        )}
                      </span>
                    )}

                  </div>

                  <h3>
                    {getSubjectName(item.subject_id)}
                  </h3>

                  <div className="class-meta">

                    {item.teacher && (
                      <span>
                        <UserRound size={14} />
                        {item.teacher}
                      </span>
                    )}

                    {item.classroom && (
                      <span>
                        <MapPin size={14} />
                        {item.classroom}
                      </span>
                    )}

                    <span>
                      <Clock size={14} />

                      {Math.round(
                        (
                          new Date(item.end_at) -
                          new Date(item.start_at)
                        ) / 60000
                      )} хв
                    </span>

                  </div>

                  {item.description && (
                    <p className="class-description">
                      {item.description}
                    </p>
                  )}

                  {safeMeetingUrl(item.meeting_url) && (
                    <a
                      className="class-meeting-link"
                      href={safeMeetingUrl(item.meeting_url)}
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      <Video size={15} />
                      Перейти до заняття
                    </a>
                  )}

                </div>

                <div className="resource-card-actions">

                <button
                  type="button"
                  className="icon-button"
                  title="Редагувати заняття"
                  aria-label="Редагувати заняття"
                  onClick={() => openEditModal(item)}
                  disabled={openingCreate}
                >
                  <Pencil size={16} />
                </button>

                  <button
                    type="button"
                    className="icon-button icon-button-danger"
                    title="Видалити заняття"
                    aria-label="Видалити заняття"
                    onClick={() => openDeleteDialog(item)}
                  >
                    <Trash2 size={16} />
                  </button>

                </div>

              </article>

            ))}

          </section>

          <Pagination
            total={total}
            limit={PAGE_SIZE}
            offset={offset}
            onChange={changePage}
            disabled={loading}
          />

        </>

      )}


      {/* Налаштування тривалості */}

      {durationSettingsOpen && (
        <DurationSettingsModal
          token={token}
          activityType="class_type"
          onClose={() => setDurationSettingsOpen(false)}
        />
      )}


      {/* Створення та редагування */}

      <Modal
        open={modalOpen}
        title={
          editingClass
            ? 'Редагування навчального заняття'
            : 'Нове навчальне заняття'
        }
        description="Вкажіть дисципліну, дату, час та інформацію про заняття."
        onClose={closeModal}
        busy={saving}
        wide
      >

        {subjects.length === 0 ? (

          <div className="plan-no-subjects">

            <p>
              Спочатку створіть хоча б одну навчальну дисципліну.
            </p>

            <Link
              to="/subjects"
              className="button button-primary"
            >
              Перейти до дисциплін
            </Link>

          </div>

        ) : (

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
                  Навчальна дисципліна
                  <span className="required-mark"> *</span>
                </span>

                <select
                  name="subject_id"
                  value={form.subject_id}
                  onChange={handleFormChange}
                  required
                  disabled={saving}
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

              <label className="form-field">

                <span>
                  Тип заняття
                  <span className="required-mark"> *</span>
                </span>

                <select
                  name="class_type"
                  value={form.class_type}
                  onChange={handleFormChange}
                  required
                  disabled={saving}
                >
                  <option value="">
                    Оберіть тип заняття
                  </option>

                  {(dictionaries.class_type ?? []).map(
                    (item) => (
                      <option
                        key={item.code}
                        value={item.code}
                      >
                        {item.label}
                      </option>
                    )
                  )}

                </select>

              </label>

              <label className="form-field">

                <span>Номер заняття</span>

                <input
                  type="number"
                  name="class_number"
                  value={form.class_number}
                  onChange={handleFormChange}
                  min={1}
                  max={32767}
                  step={1}
                  placeholder="Наприклад, 5"
                  disabled={saving}
                />

              </label>


              {/* Режим перерахунку часу заняття */}

              <label className="form-field resource-field-wide">

                <span>При зміні початку заняття</span>

                <select
                  value={timeChangeMode}
                  onChange={(event) =>
                    setTimeChangeMode(event.target.value)
                  }
                  disabled={saving}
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

              </label>


              <label className="form-field">

                <span>
                  Початок заняття
                  <span className="required-mark"> *</span>
                </span>

                <input
                  type="datetime-local"
                  name="start_at"
                  value={form.start_at}
                  onChange={handleFormChange}
                  required
                  disabled={saving}
                />

              </label>


              <label className="form-field">

                <span>
                  Завершення заняття
                  <span className="required-mark"> *</span>
                </span>

                <input
                  type="datetime-local"
                  name="end_at"
                  value={form.end_at}
                  onChange={handleFormChange}
                  min={form.start_at || undefined}
                  required
                  disabled={saving}
                />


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


              </label>


              <label className="form-field">

                <span>Формат навчання</span>

                <select
                  name="education_format"
                  value={form.education_format}
                  onChange={handleFormChange}
                  disabled={saving}
                >
                  <option value="">Не визначено</option>

                  {(dictionaries.education_format ?? []).map(
                    (item) => (
                      <option
                        key={item.code}
                        value={item.code}
                      >
                        {item.label}
                      </option>
                    )
                  )}

                </select>

              </label>

              <label className="form-field">

                <span>Аудиторія</span>

                <input
                  name="classroom"
                  value={form.classroom}
                  onChange={handleFormChange}
                  maxLength={100}
                  placeholder="Номер аудиторії"
                  disabled={saving}
                />

              </label>

              <label className="form-field">

                <span>Викладач</span>

                <input
                  name="teacher"
                  value={form.teacher}
                  onChange={handleFormChange}
                  maxLength={255}
                  placeholder="Ім’я викладача"
                  disabled={saving}
                />

              </label>

              <label className="form-field">

                <span>Посилання на заняття</span>

                <input
                  type="url"
                  name="meeting_url"
                  value={form.meeting_url}
                  onChange={handleFormChange}
                  maxLength={2083}
                  placeholder="https://..."
                  disabled={saving}
                />

              </label>

              <label className="form-field resource-field-wide">

                <span>Примітки</span>

                <textarea
                  name="description"
                  value={form.description}
                  onChange={handleFormChange}
                  placeholder="Додаткова інформація про заняття"
                  rows={2}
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
                  : editingClass
                    ? 'Зберегти зміни'
                    : 'Створити заняття'}

              </button>

            </div>

          </form>

        )}

      </Modal>

      {/* Підтвердження видалення */}

      <ConfirmDialog
        open={Boolean(deletingClass)}
        title="Видалення навчального заняття"
        description={
          deletingClass
            ? `Видалити заняття з дисципліни «${getSubjectName(deletingClass.subject_id)}» разом із пов’язаними подіями?`
            : ''
        }
        onClose={closeDeleteDialog}
        onConfirm={handleDelete}
        busy={deleting}
        error={deleteError}
      />

    </div>
  )
}