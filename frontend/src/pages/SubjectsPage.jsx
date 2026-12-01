import { useEffect, useState } from 'react'

import {
  BookOpen,
  Plus,
  Search,
  Pencil,
  Trash2,
  GraduationCap,
  CalendarDays,
  RotateCcw,
  Save,
} from 'lucide-react'

import { useAuth } from '../context/useAuth.js'
import { studyPlanApi } from '../api/studyPlan.js'
import { useAutoFilters } from '../hooks/useAutoFilters.js'

import Modal from '../components/Modal.jsx'
import ConfirmDialog from '../components/ConfirmDialog.jsx'
import EmptyState from '../components/EmptyState.jsx'
import Pagination from '../components/Pagination.jsx'

const PAGE_SIZE = 9

const EMPTY_FILTERS = {
  search: '',
  academic_year: '',
  semester: '',
  assessment_type: '',
}

function buildForm(subject = {}) {
  return {
    name: subject.name ?? '',
    short_name: subject.short_name ?? '',
    description: subject.description ?? '',
    academic_year: subject.academic_year ?? '',
    semester: subject.semester ?? '',
    assessment_type: subject.assessment_type ?? '',
  }
}

export default function SubjectsPage() {
  const { token } = useAuth()

  const [subjects, setSubjects] = useState([])
  const [assessmentTypes, setAssessmentTypes] = useState([])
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

  const validYear = filters.academic_year === '' ||
    /^[0-9]{4}\/[0-9]{4}$/.test(filters.academic_year)

  const validSemester = filters.semester === '' || (
    /^[0-9]+$/.test(filters.semester) &&
    Number(filters.semester) >= 1 &&
    Number(filters.semester) <= 32767
  )

  const [modalOpen, setModalOpen] = useState(false)
  const [editingSubject, setEditingSubject] = useState(null)
  const [form, setForm] = useState(buildForm())
  const [formError, setFormError] = useState('')
  const [saving, setSaving] = useState(false)

  const [deletingSubject, setDeletingSubject] = useState(null)
  const [deleting, setDeleting] = useState(false)
  const [deleteError, setDeleteError] = useState('')

  // Отримання дисциплін і довідника

  useEffect(() => {
    let active = true

    async function loadSubjects() {
      try {
        const [response, dictionary] = await Promise.all([
          studyPlanApi.getSubjects(token, {
            ...appliedFilters,
            limit: PAGE_SIZE,
            offset,
          }),
          studyPlanApi.getDictionary('assessment_type'),
        ])

        if (!active) {
          return
        }

        setSubjects(response.items)
        setTotal(response.total)
        setAssessmentTypes(dictionary)
        setHasLoaded(true)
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

    loadSubjects()

    return () => {
      active = false
    }
  }, [token, appliedFilters, offset, revision])

  // Повторне завантаження

  function reloadSubjects() {
    setLoading(true)
    setError('')
    setRevision((previous) => previous + 1)
  }

  // Робота з фільтрами

  function changePage(newOffset) {
    setLoading(true)
    setError('')
    setOffset(newOffset)
  }

  const hasFilters = Object.values(
    appliedFilters
  ).some(Boolean)

  // Отримання української назви типу контролю

  function getAssessmentLabel(code) {
    if (!code) {
      return 'Не визначено'
    }

    return assessmentTypes.find(
      (item) => item.code === code
    )?.label ?? code
  }

  // Відкриття форми створення

  function openCreateModal() {
    setEditingSubject(null)
    setForm(buildForm())
    setFormError('')
    setModalOpen(true)
  }

  // Відкриття форми редагування

  function openEditModal(subject) {
    setEditingSubject(subject)
    setForm(buildForm(subject))
    setFormError('')
    setModalOpen(true)
  }

  function closeModal() {
    if (!saving) {
      setModalOpen(false)
      setFormError('')
    }
  }

  function handleFormChange(event) {
    const { name, value } = event.target

    setForm((previous) => ({
      ...previous,
      [name]: value,
    }))

    setFormError('')
  }

  // Створення та оновлення дисципліни

  async function handleSubmit(event) {
    event.preventDefault()

    setFormError('')
    setMessage('')

    if (!form.name.trim()) {
      setFormError('Введіть назву дисципліни.')
      return
    }

    const data = {
      name: form.name.trim(),

      short_name:
        form.short_name.trim() || null,

      description:
        form.description.trim() || null,

      academic_year:
        form.academic_year.trim() || null,

      semester:
        form.semester === ''
          ? null
          : Number(form.semester),

      assessment_type:
        form.assessment_type || null,
    }

    setSaving(true)

    try {
      if (editingSubject) {
        await studyPlanApi.updateSubject(
          token,
          editingSubject.id,
          data
        )

        setMessage('Дисципліну успішно оновлено.')
      } else {
        await studyPlanApi.createSubject(
          token,
          data
        )

        setOffset(0)

        setMessage('Дисципліну успішно створено.')
      }

      setModalOpen(false)
      reloadSubjects()
    } catch (requestError) {
      setFormError(requestError.message)
    } finally {
      setSaving(false)
    }
  }

  // Видалення дисципліни

  function openDeleteDialog(subject) {
    setDeletingSubject(subject)
    setDeleteError('')
  }

  function closeDeleteDialog() {
    if (!deleting) {
      setDeletingSubject(null)
      setDeleteError('')
    }
  }

  async function handleDelete() {
    if (!deletingSubject) {
      return
    }

    setDeleting(true)
    setDeleteError('')
    setMessage('')

    try {
      await studyPlanApi.deleteSubject(
        token,
        deletingSubject.id
      )

      setDeletingSubject(null)

      setMessage('Дисципліну успішно видалено.')

      if (subjects.length === 1 && offset > 0) {
        setOffset(
          Math.max(0, offset - PAGE_SIZE)
        )
      }

      reloadSubjects()
    } catch (requestError) {
      if (requestError.status === 409) {
        setDeleteError(
          'Неможливо видалити дисципліну, оскільки вона має пов’язані навчальні записи.'
        )
      } else {
        setDeleteError(requestError.message)
      }
    } finally {
      setDeleting(false)
    }
  }

  return (
    <div className="page-stack">

      {/* Верхня панель сторінки */}

      <section className="resource-toolbar glass-panel">

        <div className="resource-toolbar-info">

          <div className="resource-main-icon">
            <BookOpen size={25} />
          </div>

          <div>
            <h2>Мої дисципліни</h2>

            <p>
              {loading
                ? 'Оновлення дисциплін...'
                : error
                  ? 'Управління навчальними дисциплінами'
                  : `${hasFilters ? 'Знайдено' : 'Усього дисциплін'}: ${total}`}
            </p>
          </div>

        </div>

        <button
          type="button"
          className="button button-primary"
          onClick={openCreateModal}
          disabled={loading || Boolean(error)}
        >
          <Plus size={18} />
          Додати дисципліну
        </button>

      </section>

      {/* Повідомлення */}

      {message && (
        <div
          className="alert alert-success"
          role="status"
        >
          {message}
        </div>
      )}

      {/* Пошук та фільтри */}

      <form
        className="resource-filters glass-panel"
        onSubmit={(event) => event.preventDefault()}
      >

        <div className="resource-search">

          <Search size={17} />

          <input
            type="search"
            name="search"
            aria-label="Пошук дисципліни"
            value={filters.search}
            onChange={handleFilterChange}
            placeholder="Пошук дисципліни..."
            maxLength={255}
          />

        </div>

        <input
          type="text"
          name="academic_year"
          aria-label="Навчальний рік"
          aria-invalid={!validYear}
          value={filters.academic_year}
          onChange={handleFilterChange}
          placeholder="2026/2027"
          pattern="[0-9]{4}/[0-9]{4}"
          maxLength={9}
          title="Формат: 2026/2027"
        />

        <input
          type="number"
          name="semester"
          aria-label="Семестр"
          aria-invalid={!validSemester}
          value={filters.semester}
          onChange={handleFilterChange}
          placeholder="Семестр"
          min={1}
          max={32767}
          step={1}
        />

        <select
          name="assessment_type"
          aria-label="Тип підсумкового контролю"
          value={filters.assessment_type}
          onChange={handleFilterChange}
        >
          <option value="">
            Усі типи контролю
          </option>

          {assessmentTypes.map((item) => (
            <option
              key={item.code}
              value={item.code}
            >
              {item.label}
            </option>
          ))}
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

      {(!validYear || !validSemester) && (
        <div className="account-hint" role="status">
          {!validYear && 'Вкажіть навчальний рік у форматі 2026/2027. '}
          {!validSemester && 'Вкажіть цілий номер семестру від 1 до 32767. '}
          До виправлення діє останнє коректне значення відповідного фільтра.
        </div>
      )}

      {/* Завантаження */}

      {loading && !hasLoaded ? (
        <div className="resource-loading glass-panel">
          <div
            className="resource-spinner"
            aria-hidden="true"
          />

          <p role="status">
            Завантаження дисциплін...
          </p>
        </div>

      ) : error ? (

        <section className="resource-loading glass-panel">

          <div
            className="alert alert-error"
            role="alert"
          >
            {error}
          </div>

          <button
            type="button"
            className="button button-secondary"
            onClick={reloadSubjects}
          >
            <RotateCcw size={17} />
            Повторити спробу
          </button>

        </section>

      ) : subjects.length === 0 ? (

        <EmptyState
          icon={BookOpen}
          title={
            hasFilters
              ? 'Дисциплін не знайдено'
              : 'У вас ще немає дисциплін'
          }
          description={
            hasFilters
              ? 'Спробуйте змінити параметри пошуку.'
              : 'Додайте першу навчальну дисципліну, щоб організувати свій навчальний процес.'
          }
          actionLabel={
            hasFilters
              ? undefined
              : 'Додати дисципліну'
          }
          onAction={openCreateModal}
        />

      ) : (

        <>
          {/* Картки дисциплін */}

          <section className="subject-grid" aria-busy={loading}>

            {subjects.map((subject) => (

              <article
                key={subject.id}
                className="subject-card glass-panel"
              >

                <div className="subject-card-header">

                  <div className="subject-icon">
                    <BookOpen size={21} />
                  </div>

                  {subject.short_name && (
                    <span className="subject-short-name">
                      {subject.short_name}
                    </span>
                  )}

                </div>

                <h3>{subject.name}</h3>

                {subject.description && (
                  <p className="subject-description">
                    {subject.description}
                  </p>
                )}

                <div className="subject-meta">

                  {subject.academic_year && (
                    <span>
                      <CalendarDays size={15} />
                      {subject.academic_year}
                    </span>
                  )}

                  {subject.semester && (
                    <span>
                      <GraduationCap size={16} />
                      {subject.semester} семестр
                    </span>
                  )}

                </div>

                <div className="subject-card-footer">

                  <span className="subject-assessment">
                    {getAssessmentLabel(
                      subject.assessment_type
                    )}
                  </span>

                  <div className="resource-card-actions">

                    <button
                      type="button"
                      className="icon-button"
                      title="Редагувати дисципліну"
                      aria-label={`Редагувати ${subject.name}`}
                      onClick={() => {
                        openEditModal(subject)
                      }}
                    >
                      <Pencil size={16} />
                    </button>

                    <button
                      type="button"
                      className="icon-button icon-button-danger"
                      title="Видалити дисципліну"
                      aria-label={`Видалити ${subject.name}`}
                      onClick={() => {
                        openDeleteDialog(subject)
                      }}
                    >
                      <Trash2 size={16} />
                    </button>

                  </div>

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

      {/* Створення та редагування */}

      <Modal
        open={modalOpen}
        title={
          editingSubject
            ? 'Редагування дисципліни'
            : 'Нова навчальна дисципліна'
        }
        description="Вкажіть основну інформацію про дисципліну."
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

            <div className="form-field resource-field-wide">

              <label htmlFor="subject-name">
                Назва дисципліни{' '}
                <span className="required-mark">*</span>
              </label>

              <input
                id="subject-name"
                name="name"
                type="text"
                value={form.name}
                onChange={handleFormChange}
                placeholder="Повна назва дисципліни"
                maxLength={255}
                required
                disabled={saving}
              />

            </div>

            <div className="form-field">

              <label htmlFor="subject-short-name">
                Скорочена назва
              </label>

              <input
                id="subject-short-name"
                name="short_name"
                type="text"
                value={form.short_name}
                onChange={handleFormChange}
                placeholder="Наприклад, МАтРС"
                maxLength={50}
                disabled={saving}
              />

            </div>

            <div className="form-field">

              <label htmlFor="subject-academic-year">
                Навчальний рік
              </label>

              <input
                id="subject-academic-year"
                name="academic_year"
                type="text"
                value={form.academic_year}
                onChange={handleFormChange}
                placeholder="2026/2027"
                pattern="[0-9]{4}/[0-9]{4}"
                maxLength={9}
                title="Формат: 2026/2027"
                disabled={saving}
              />

            </div>

            <div className="form-field">

              <label htmlFor="subject-semester">
                Семестр
              </label>

              <input
                id="subject-semester"
                name="semester"
                type="number"
                value={form.semester}
                onChange={handleFormChange}
                placeholder="Наприклад, 7"
                min={1}
                max={32767}
                step={1}
                disabled={saving}
              />

            </div>

            <div className="form-field">

              <label htmlFor="subject-assessment">
                Тип підсумкового контролю
              </label>

              <select
                id="subject-assessment"
                name="assessment_type"
                value={form.assessment_type}
                onChange={handleFormChange}
                disabled={saving}
              >

                <option value="">
                  Не визначено
                </option>

                {assessmentTypes.map((item) => (
                  <option
                    key={item.code}
                    value={item.code}
                  >
                    {item.label}
                  </option>
                ))}

              </select>

            </div>

            <div className="form-field resource-field-wide">

              <label htmlFor="subject-description">
                Опис дисципліни
              </label>

              <textarea
                id="subject-description"
                name="description"
                value={form.description}
                onChange={handleFormChange}
                placeholder="Коротка інформація про дисципліну"
                rows={3}
                disabled={saving}
              />

            </div>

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
                : editingSubject
                  ? 'Зберегти зміни'
                  : 'Створити дисципліну'}
            </button>

          </div>

        </form>

      </Modal>

      {/* Підтвердження видалення */}

      <ConfirmDialog
        open={Boolean(deletingSubject)}
        title="Видалення дисципліни"
        description={
          `Видалити дисципліну «${deletingSubject?.name ?? ''}»? Буде видалено її модулі, завдання, заняття, сесії та події. Навчальні плани залишаться.`
        }
        onClose={closeDeleteDialog}
        onConfirm={handleDelete}
        busy={deleting}
        error={deleteError}
      />

    </div>
  )
}