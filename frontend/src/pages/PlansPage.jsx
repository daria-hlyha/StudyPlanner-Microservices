import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'

import {
  ClipboardList,
  Plus,
  Search,
  Pencil,
  Trash2,
  CalendarDays,
  RotateCcw,
  Save,
  ArrowRight,
  Users,
  Eye,
} from 'lucide-react'

import { useAuth } from '../context/useAuth.js'
import { studyPlanApi } from '../api/studyPlan.js'
import { useAutoFilters } from '../hooks/useAutoFilters.js'

import Modal from '../components/Modal.jsx'
import ConfirmDialog from '../components/ConfirmDialog.jsx'
import EmptyState from '../components/EmptyState.jsx'
import Pagination from '../components/Pagination.jsx'

const PAGE_SIZE = 6

const EMPTY_FILTERS = {
  search: '',
  plan_type: '',
}

function buildForm(plan = {}) {
  return {
    title: plan.title ?? '',
    plan_type: plan.plan_type ?? '',
    description: plan.description ?? '',
    start_date: plan.start_date ?? '',
    end_date: plan.end_date ?? '',
  }
}

function formatDate(value) {
  if (!value) {
    return 'Не визначено'
  }

  const [year, month, day] = value.split('-')

  return `${day}.${month}.${year}`
}

export default function PlansPage() {
  const { token } = useAuth()
  const navigate = useNavigate()
  const [planScope, setPlanScope] = useState('own')

  const isShared = planScope === 'shared'

  const [plans, setPlans] = useState([])
  const [planTypes, setPlanTypes] = useState([])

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
  const [editingPlan, setEditingPlan] = useState(null)

  const [form, setForm] = useState(buildForm())
  const [formError, setFormError] = useState('')
  const [saving, setSaving] = useState(false)

  const [deletingPlan, setDeletingPlan] = useState(null)
  const [deleting, setDeleting] = useState(false)
  const [deleteError, setDeleteError] = useState('')

  const [viewingPlan, setViewingPlan] = useState(null)
  const [structure, setStructure] = useState(null)
  const [structureLoading, setStructureLoading] = useState(false)
  const [structureError, setStructureError] = useState('')

  // Завантаження навчальних планів

  useEffect(() => {
    let active = true

    async function loadPlans() {
      try {
        const [response, dictionary] = await Promise.all([
      (
        isShared
        ? studyPlanApi.getSharedPlans
        : studyPlanApi.getPlans
      )(token, {
        ...appliedFilters,
        limit: PAGE_SIZE,
        offset,
      }),

          studyPlanApi.getDictionary('plan_type'),
        ])

        if (!active) {
          return
        }

        setPlans(response.items)
        setTotal(response.total)
        setHasLoaded(true)
        setPlanTypes(dictionary)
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

    loadPlans()

    return () => {
      active = false
    }
  }, [token, appliedFilters, offset, revision, isShared])

  // Завантаження структури вибраного плану

  useEffect(() => {
    if (!viewingPlan) {
      return
    }

    let active = true

    async function loadStructure() {
      try {
        const response =
          await studyPlanApi.getPlanStructure(
            token,
            viewingPlan.id
          )

        if (active) {
          setStructure(response)
        }
      } catch (requestError) {
        if (active) {
          setStructureError(requestError.message)
        }
      } finally {
        if (active) {
          setStructureLoading(false)
        }
      }
    }

    loadStructure()

    return () => {
      active = false
    }
  }, [token, viewingPlan])


// Перемикання власних та спільних планів

function changePlanScope(scope) {
  if (scope === planScope || saving || deleting) {
    return
  }

  setPlanScope(scope)
  setPlans([])
  setTotal(0)
  setOffset(0)

  setLoading(true)
  setHasLoaded(false)

  setError('')
  setMessage('')

  setModalOpen(false)
  setEditingPlan(null)
  setDeletingPlan(null)

  resetFilters()
}


  function reloadPlans() {
    setLoading(true)
    setError('')
    setRevision((previous) => previous + 1)
  }

  function getPlanTypeLabel(code) {
    return planTypes.find(
      (item) => item.code === code
    )?.label ?? code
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

  function openCreateModal() {
    if (isShared) return
    setEditingPlan(null)
    setForm(buildForm())
    setFormError('')
    setModalOpen(true)
  }

  function openEditModal(plan) {
    if (isShared) return
    setEditingPlan(plan)
    setForm(buildForm(plan))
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

  async function handleSubmit(event) {
    event.preventDefault()
    if (isShared) return
    setFormError('')
    setMessage('')

    if (!form.title.trim()) {
      setFormError('Введіть назву навчального плану.')
      return
    }

    if (!form.plan_type) {
      setFormError('Оберіть тип навчального плану.')
      return
    }

    if (
      form.start_date &&
      form.end_date &&
      form.start_date > form.end_date
    ) {
      setFormError(
        'Дата завершення не може бути раніше дати початку.'
      )

      return
    }

    const data = {
      title: form.title.trim(),
      plan_type: form.plan_type,
      description: form.description.trim() || null,
      start_date: form.start_date || null,
      end_date: form.end_date || null,
    }

    setSaving(true)

    try {
      if (editingPlan) {
        await studyPlanApi.updatePlan(
          token,
          editingPlan.id,
          data
        )

        setMessage('Навчальний план успішно оновлено.')
      } else {
        await studyPlanApi.createPlan(token, data)

        setOffset(0)

        setMessage('Навчальний план успішно створено.')
      }

      setModalOpen(false)
      reloadPlans()
    } catch (requestError) {
      setFormError(requestError.message)
    } finally {
      setSaving(false)
    }
  }

  // Видалення навчального плану

  function openDeleteDialog(plan) {
    if (isShared) return
    setDeletingPlan(plan)
    setDeleteError('')
  }

  function closeDeleteDialog() {
    if (!deleting) {
      setDeletingPlan(null)
      setDeleteError('')
    }
  }

  async function handleDelete() {
    if (isShared) return
    if (!deletingPlan) {
      return
    }

    setDeleting(true)
    setDeleteError('')
    setMessage('')

    try {
      await studyPlanApi.deletePlan(
        token,
        deletingPlan.id
      )

      setDeletingPlan(null)

      setMessage('Навчальний план успішно видалено.')

      if (plans.length === 1 && offset > 0) {
        setOffset(Math.max(0, offset - PAGE_SIZE))
      }

      reloadPlans()
    } catch (requestError) {
      if (requestError.status === 409) {
        setDeleteError(
          'Неможливо видалити план, оскільки він містить пов’язані навчальні записи.'
        )
      } else {
        setDeleteError(requestError.message)
      }
    } finally {
      setDeleting(false)
    }
  }

  // Перегляд структури навчального плану

function openPlanStructure(plan) {
  navigate(`/plans/${plan.id}`)
}

  function closePlanStructure() {
    setViewingPlan(null)
    setStructure(null)
    setStructureError('')
  }

  return (
    <div className="page-stack">

      <section className="resource-toolbar glass-panel">

        <div className="resource-toolbar-info">

          <div className="resource-main-icon">
            <ClipboardList size={25} />
          </div>

          <div>
            <h2>
              {isShared
                ? 'Спільні навчальні плани'
                : 'Мої навчальні плани'}
            </h2>

            <p>
              {loading && hasLoaded
                ? 'Оновлення результатів...'
                : loading || error
                ? (
                  isShared
                    ? 'Плани, до яких вам надано доступ'
                    : 'Плануйте та організовуйте навчання'
                )
                : `${hasFilters ? 'Знайдено' : 'Усього планів'}: ${total}`}
            </p>
          </div>

        </div>


      {!isShared && (
        <button
          type="button"
          className="button button-primary"
          onClick={openCreateModal}
          disabled={loading || Boolean(error)}
        >
          <Plus size={18} />
          Створити план
        </button>
      )}


      </section>



{/* Власні та спільні навчальні плани */}

  <nav
    className="plan-tabs glass-panel plan-scope-tabs"
    aria-label="Доступ до навчальних планів"
  >
    <button
      type="button"
      className={
        `plan-tab${!isShared ? ' plan-tab-active' : ''}`
      }
      aria-pressed={!isShared}
      disabled={saving || deleting}
      onClick={() => changePlanScope('own')}
    >
      <ClipboardList size={18} />
      <span>Мої плани</span>
    </button>

    <button
      type="button"
      className={
        `plan-tab${isShared ? ' plan-tab-active' : ''}`
      }
      aria-pressed={isShared}
      disabled={saving || deleting}
      onClick={() => changePlanScope('shared')}
    >
      <Users size={18} />
      <span>Спільні плани</span>
    </button>
  </nav>

      {message && (
        <div className="alert alert-success" role="status">
          {message}
        </div>
      )}

      {/* Пошук і фільтрація */}

      <form
        className="resource-filters plan-filters glass-panel"
        onSubmit={(event) => event.preventDefault()}
      >

        <div className="resource-search">

          <Search size={17} />

          <input
            type="search"
            name="search"
            aria-label="Пошук навчального плану"
            value={filters.search}
            onChange={handleFilterChange}
            placeholder="Пошук навчального плану..."
            maxLength={255}
          />

        </div>

        <select
          name="plan_type"
          aria-label="Тип навчального плану"
          value={filters.plan_type}
          onChange={handleFilterChange}
        >

          <option value="">Усі типи планів</option>

          {planTypes.map((item) => (
            <option key={item.code} value={item.code}>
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

      {/* Список навчальних планів */}

      {loading && !hasLoaded ? (

        <div className="resource-loading glass-panel">
          <div
            className="resource-spinner"
            aria-hidden="true"
          />

          <p role="status">
            Завантаження навчальних планів...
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
            onClick={reloadPlans}
          >
            <RotateCcw size={17} />
            Повторити спробу
          </button>

        </section>

      ) : plans.length === 0 ? (


      <EmptyState
        icon={isShared ? Users : ClipboardList}
        title={
          hasFilters
            ? 'Навчальних планів не знайдено'
            : isShared
              ? 'У вас ще немає спільних планів'
              : 'У вас ще немає навчальних планів'
        }
        description={
          hasFilters
            ? 'Спробуйте змінити параметри пошуку.'
            : isShared
              ? 'Тут відображатимуться навчальні плани, до яких інші користувачі надали вам доступ.'
              : 'Створіть навчальний план для організації занять, завдань та підготовки до іспитів.'
        }
        actionLabel={
          !isShared && !hasFilters
            ? 'Створити план'
            : undefined
        }
        onAction={
          isShared
            ? undefined
            : openCreateModal
        }
      />


      ) : (

        <>
          <section className="plan-grid">

            {plans.map((plan) => (

              <article
                key={plan.id}
                className="plan-card glass-panel"
              >

                <div className="plan-card-header">

                  <div className="plan-card-icon">
                    <ClipboardList size={23} />
                  </div>

                  <span className="plan-type-label">
                    {getPlanTypeLabel(plan.plan_type)}
                  </span>

                </div>

                <h3>{plan.title}</h3>

                {isShared && (
                  <div className="shared-plan-access">
                    <Eye size={15} />

                    <span>
                      {plan.permissions?.role === 'commenter'
                        ? 'Commenter — Коментатор'
                        : plan.permissions?.role === 'viewer'
                          ? 'Viewer — Переглядач'
                          : 'Спільний доступ'}
                    </span>
                  </div>
                )}


                {plan.description && (
                  <p className="plan-description">
                    {plan.description}
                  </p>
                )}

                <div className="plan-period">

                  <CalendarDays size={18} />

                  <div>
                    <span>Період навчання</span>

                    <strong>
                      {formatDate(plan.start_date)}
                      {' — '}
                      {formatDate(plan.end_date)}
                    </strong>
                  </div>

                </div>

                <div className="plan-card-footer">

                  <button
                    type="button"
                    className="button button-secondary"
                    onClick={() => openPlanStructure(plan)}
                  >
                    Відкрити план
                    <ArrowRight size={16} />
                  </button>


              {!isShared && (
                <div className="resource-card-actions">

                  <button
                    type="button"
                    className="icon-button"
                    title="Редагувати план"
                    aria-label={`Редагувати ${plan.title}`}
                    disabled={loading}
                    onClick={() => openEditModal(plan)}
                  >
                    <Pencil size={16} />
                  </button>

                  <button
                    type="button"
                    className="icon-button icon-button-danger"
                    title="Видалити план"
                    aria-label={`Видалити ${plan.title}`}
                    disabled={loading}
                    onClick={() => openDeleteDialog(plan)}
                  >
                    <Trash2 size={16} />
                  </button>

                </div>
              )}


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
          editingPlan
            ? 'Редагування навчального плану'
            : 'Новий навчальний план'
        }
        description="Вкажіть назву, тип та період навчання."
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

            <div className="form-field resource-field-wide">

              <label htmlFor="plan-title">
                Назва навчального плану{' '}
                <span className="required-mark">*</span>
              </label>

              <input
                id="plan-title"
                name="title"
                type="text"
                value={form.title}
                onChange={handleFormChange}
                placeholder="Наприклад, підготовка до сесії"
                maxLength={255}
                required
                disabled={saving}
              />

            </div>

            <div className="form-field resource-field-wide">

              <label htmlFor="plan-type">
                Тип навчального плану{' '}
                <span className="required-mark">*</span>
              </label>

              <select
                id="plan-type"
                name="plan_type"
                value={form.plan_type}
                onChange={handleFormChange}
                required
                disabled={saving}
              >

                <option value="">
                  Оберіть тип плану
                </option>

                {planTypes.map((item) => (
                  <option key={item.code} value={item.code}>
                    {item.label}
                  </option>
                ))}

              </select>

            </div>

            <div className="form-field">

              <label htmlFor="plan-start-date">
                Дата початку
              </label>

              <input
                id="plan-start-date"
                name="start_date"
                type="date"
                value={form.start_date}
                onChange={handleFormChange}
                max={form.end_date || undefined}
                disabled={saving}
              />

            </div>

            <div className="form-field">

              <label htmlFor="plan-end-date">
                Дата завершення
              </label>

              <input
                id="plan-end-date"
                name="end_date"
                type="date"
                value={form.end_date}
                onChange={handleFormChange}
                min={form.start_date || undefined}
                disabled={saving}
              />

            </div>

            <div className="form-field resource-field-wide">

              <label htmlFor="plan-description">
                Опис навчального плану
              </label>

              <textarea
                id="plan-description"
                name="description"
                value={form.description}
                onChange={handleFormChange}
                placeholder="Основна мета та зміст плану"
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
                : editingPlan
                  ? 'Зберегти зміни'
                  : 'Створити план'}
            </button>

          </div>

        </form>

      </Modal>

      {/* Перегляд структури */}

      <Modal
        open={Boolean(viewingPlan)}
        title={viewingPlan?.title ?? 'Навчальний план'}
        description="Загальна інформація та структура плану"
        onClose={closePlanStructure}
        wide
      >

        {structureLoading ? (

          <div className="resource-loading">
            <div className="resource-spinner" />
            <p role="status">Завантаження структури...</p>
          </div>

        ) : structureError ? (

          <div className="alert alert-error" role="alert">
            {structureError}
          </div>

        ) : structure ? (

          <>

            <div className="plan-overview">

              <span className="plan-type-label">
                {getPlanTypeLabel(structure.plan.plan_type)}
              </span>

              <p>
                {structure.plan.description ||
                  'Опис плану не додано.'}
              </p>

              <div className="plan-period">

                <CalendarDays size={18} />

                <div>
                  <span>Період навчання</span>

                  <strong>
                    {formatDate(structure.plan.start_date)}
                    {' — '}
                    {formatDate(structure.plan.end_date)}
                  </strong>
                </div>

              </div>

            </div>

            <div className="plan-structure-grid">

              {[
                {
                  label: 'Дисципліни',
                  count: structure.subjects.length,
                },
                {
                  label: 'Навчальні модулі',
                  count: structure.modules.length,
                },
                {
                  label: 'Навчальні завдання',
                  count: structure.tasks.length,
                },
                {
                  label: 'Навчальні сесії',
                  count: structure.sessions.length,
                },
                {
                  label: 'Важливі події',
                  count: structure.events.length,
                },
              ].map((item) => (

                <div
                  key={item.label}
                  className="plan-structure-item"
                >
                  <span>{item.label}</span>
                  <strong>{item.count}</strong>
                </div>

              ))}

            </div>

          </>

        ) : null}

        <div className="modal-actions">

          <button
            type="button"
            className="button button-secondary"
            onClick={closePlanStructure}
          >
            Закрити
          </button>

        </div>

      </Modal>

      {/* Видалення */}

      <ConfirmDialog
        open={Boolean(deletingPlan)}
        title="Видалення навчального плану"
        description={
          `Ви дійсно бажаєте видалити план «${deletingPlan?.title ?? ''}»? Разом із планом буде видалено його модулі, завдання, сесії та події, зокрема пов’язані із завданнями. Дисципліни та незалежні заняття залишаться. Цю дію неможливо скасувати.`
        }
        onClose={closeDeleteDialog}
        onConfirm={handleDelete}
        busy={deleting}
        error={deleteError}
      />

    </div>
  )
}