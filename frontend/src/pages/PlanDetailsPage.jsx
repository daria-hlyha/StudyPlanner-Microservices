import { useEffect, useState } from 'react'

import {
  ArrowLeft,
  BookOpen,
  Layers,
  CalendarClock,
  CalendarDays,
  Save,
  RotateCcw,
  ClipboardList,
  ChartNoAxesCombined,
} from 'lucide-react'

import {
  Link,
  useParams,
} from 'react-router-dom'

import { useAuth } from '../context/useAuth.js'
import { studyPlanApi } from '../api/studyPlan.js'

import Modal from '../components/Modal.jsx'
import ConfirmDialog from '../components/ConfirmDialog.jsx'

import PlanStructure from
  '../components/study-plan/PlanStructure.jsx'
import usePersistentState from '../hooks/usePersistentState.js'
import SessionsTab from '../components/study-plan/SessionsTab.jsx'
import EventsTab from '../components/study-plan/EventsTab.jsx'
import ProgressSyncProvider from '../components/progress/ProgressSyncProvider.jsx'
import PlanProgress from '../components/progress/PlanProgress.jsx'




const TABS = [
  {
    key: 'structure',
    label: 'Структура плану',
    icon: Layers,
  },
  {
    key: 'sessions',
    label: 'Навчальні сесії',
    icon: CalendarClock,
  },
  {
    key: 'events',
    label: 'Важливі події',
    icon: CalendarDays,
  },
  {
    key: 'progress',
    label: 'Прогрес',
    icon: ChartNoAxesCombined,
  },
]

function formatDate(value) {
  if (!value) {
    return 'Не визначено'
  }

  const [year, month, day] = value.split('-')

  return `${day}.${month}.${year}`
}

async function loadAllSubjects(token) {
  const items = []
  const limit = 100

  let offset = 0

  while (true) {
    const response = await studyPlanApi.getSubjects(
      token,
      { limit, offset }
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

export default function PlanDetailsPage() {
  const { planId } = useParams()
  const { user } = useAuth()

  return (
    <PlanDetailsContent
      key={`${user.user_id}:${planId}`}
    />
  )
}

function PlanDetailsContent() {
  const { planId } = useParams()
const { token, user } = useAuth()

  const [structure, setStructure] = useState(null)
  const [subjects, setSubjects] = useState([])
  const [dictionaries, setDictionaries] = useState({})

const [savedTab, setActiveTab] =
  usePersistentState(
    `studyplanner:${user.user_id}:${planId}:active-tab`,
    'structure'
  )

const activeTab = TABS.some(
  (tab) => tab.key === savedTab
)
  ? savedTab
  : 'structure'

  const [loading, setLoading] = useState(true)
  const [revision, setRevision] = useState(0)

  const [error, setError] = useState('')
  const [message, setMessage] = useState('')

  const [addModalOpen, setAddModalOpen] = useState(false)
  const [selectedSubject, setSelectedSubject] = useState('')
  const [saving, setSaving] = useState(false)
  const [formError, setFormError] = useState('')

  const [removingSubject, setRemovingSubject] = useState(null)
  const [removing, setRemoving] = useState(false)
  const [removeError, setRemoveError] = useState('')

  // Завантаження структури плану

  useEffect(() => {
    let active = true

    async function loadData() {
      try {
        const [
          planStructure,
          allSubjects,
          allDictionaries,
        ] = await Promise.all([
          studyPlanApi.getPlanStructure(token, planId),
          loadAllSubjects(token),
          studyPlanApi.getDictionaries(),
        ])

        if (!active) {
          return
        }

        setStructure(planStructure)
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
  }, [token, planId, revision])

  function reloadData() {
    setLoading(true)
    setError('')
    setRevision((previous) => previous + 1)
  }

  function handleStructureChanged(text) {
    setMessage(text)
    reloadData()
  }

  function getLabel(category, code) {
    return dictionaries[category]?.find(
      (item) => item.code === code
    )?.label ?? code ?? 'Не визначено'
  }

  const linkedIds = new Set(
    structure?.subjects.map(
      (subject) => subject.id
    ) ?? []
  )

  const availableSubjects = subjects.filter(
    (subject) => !linkedIds.has(subject.id)
  )

  // Додавання дисципліни до плану

  function openAddModal() {
    setSelectedSubject('')
    setFormError('')
    setAddModalOpen(true)
  }

  function closeAddModal() {
    if (!saving) {
      setAddModalOpen(false)
      setFormError('')
    }
  }

  async function handleAddSubject(event) {
    event.preventDefault()

    setFormError('')
    setMessage('')

    if (!selectedSubject) {
      setFormError('Оберіть навчальну дисципліну.')
      return
    }

    setSaving(true)

    try {
      await studyPlanApi.addPlanSubject(
        token,
        planId,
        selectedSubject
      )

      setAddModalOpen(false)

      handleStructureChanged(
        'Дисципліну успішно додано до плану.'
      )
    } catch (requestError) {
      setFormError(
        requestError.status === 409
          ? 'Цю дисципліну вже додано до плану.'
          : requestError.message
      )
    } finally {
      setSaving(false)
    }
  }

  // Від'єднання дисципліни

  function openRemoveDialog(subject) {
    setRemovingSubject(subject)
    setRemoveError('')
  }

  function closeRemoveDialog() {
    if (!removing) {
      setRemovingSubject(null)
      setRemoveError('')
    }
  }

  async function handleRemoveSubject() {
    if (!removingSubject) {
      return
    }

    setRemoving(true)
    setRemoveError('')
    setMessage('')

    try {
      await studyPlanApi.removePlanSubject(
        token,
        planId,
        removingSubject.id
      )

      setRemovingSubject(null)

      handleStructureChanged(
        'Дисципліну успішно від’єднано від плану.'
      )
    } catch (requestError) {
      setRemoveError(
        requestError.status === 409
          ? 'Дисципліна має пов’язані навчальні записи.'
          : requestError.message
      )
    } finally {
      setRemoving(false)
    }
  }

  if (loading && !structure) {
    return (
      <div className="resource-loading glass-panel">

        <div
          className="resource-spinner"
          aria-hidden="true"
        />

        <p role="status">
          Завантаження навчального плану...
        </p>

      </div>
    )
  }

  if (error || !structure) {
    return (
      <div className="page-stack">

        <Link to="/plans" className="plan-back-link">
          <ArrowLeft size={17} />
          До навчальних планів
        </Link>

        <section className="resource-loading glass-panel">

          <div className="alert alert-error" role="alert">
            {error || 'Не вдалося отримати навчальний план.'}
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

      </div>
    )
  }

  const plan = structure.plan

  return (
    <div className="page-stack">

      <Link to="/plans" className="plan-back-link">
        <ArrowLeft size={17} />
        До навчальних планів
      </Link>

      {/* Загальна інформація */}

      <section className="plan-details-hero">

        <div className="plan-details-hero-content">

          <span className="plan-details-type">
            {getLabel('plan_type', plan.plan_type)}
          </span>

          <h2>{plan.title}</h2>

          {plan.description && (
            <p>{plan.description}</p>
          )}

          <div className="plan-details-period">

            <CalendarDays size={17} />

            {formatDate(plan.start_date)}
            {' — '}
            {formatDate(plan.end_date)}

          </div>

        </div>

        <div className="plan-details-hero-icon">
          <ClipboardList size={46} />
        </div>

      </section>

      {message && (
        <div className="alert alert-success" role="status">
          {message}
        </div>
      )}

      {loading && (
        <p className="structure-caption" role="status">
          Оновлення навчального плану...
        </p>
      )}

      {/* Навігація */}

      <nav
        className="plan-tabs plan-tabs-compact plan-tabs-with-progress glass-panel"
        aria-label="Розділи навчального плану"
      >

        {TABS.map((tab) => {

          const Icon = tab.icon

          const count = tab.key === 'structure'
            ? structure.subjects.length
            : structure[tab.key]?.length

          return (
            <button
              key={tab.key}
              type="button"
              className={
                `plan-tab${activeTab === tab.key
                  ? ' plan-tab-active'
                  : ''}`
              }
              aria-pressed={activeTab === tab.key}
              onClick={() => setActiveTab(tab.key)}
            >

              <Icon size={17} />

              <span>{tab.label}</span>

              {count !== undefined && (
                <span className="plan-tab-count">
                  {count}
                </span>
              )}

            </button>
          )
        })}

      </nav>


{/* Статуси та прогрес завдань плану (Progress Service) */}

<ProgressSyncProvider structure={structure}>

{/* Ієрархічна структура */}

<div hidden={activeTab !== 'structure'}>
  <PlanStructure
    key={plan.id}
    structure={structure}
    dictionaries={dictionaries}
    getLabel={getLabel}
    onAddSubject={openAddModal}
    onRemoveSubject={openRemoveDialog}
    onChanged={handleStructureChanged}
  />
</div>

{/* Навчальні сесії */}

<div hidden={activeTab !== 'sessions'}>
  <SessionsTab
    key={plan.id}
    structure={structure}
    dictionaries={dictionaries}
    getLabel={getLabel}
    onChanged={handleStructureChanged}
  />
</div>

{/* Важливі події */}

<div hidden={activeTab !== 'events'}>
  <EventsTab
    key={plan.id}
    structure={structure}
    dictionaries={dictionaries}
    getLabel={getLabel}
    onChanged={handleStructureChanged}
  />
</div>

{/* Прогрес навчального плану */}

<div hidden={activeTab !== 'progress'}>
  <PlanProgress structure={structure} />
</div>

</ProgressSyncProvider>

      {/* Додавання дисципліни */}

      <Modal
        open={addModalOpen}
        title="Додавання дисципліни"
        description="Оберіть одну зі своїх навчальних дисциплін."
        onClose={closeAddModal}
        busy={saving}
      >

        {availableSubjects.length === 0 ? (

          <div className="plan-no-subjects">

            <p>
              {subjects.length === 0
                ? 'Спочатку створіть навчальну дисципліну.'
                : 'Усі наявні дисципліни вже додано до плану.'}
            </p>

            <Link
              to="/subjects"
              className="button button-primary"
            >
              <BookOpen size={17} />
              Перейти до дисциплін
            </Link>

          </div>

        ) : (

          <form
            className="resource-form"
            onSubmit={handleAddSubject}
          >

            {formError && (
              <div className="alert alert-error" role="alert">
                {formError}
              </div>
            )}

            <div className="form-field">

              <label htmlFor="plan-subject">
                Навчальна дисципліна
                {' '}
                <span className="required-mark">*</span>
              </label>

              <select
                id="plan-subject"
                value={selectedSubject}
                onChange={(event) => {
                  setSelectedSubject(event.target.value)
                  setFormError('')
                }}
                required
                disabled={saving}
              >

                <option value="">
                  Оберіть дисципліну
                </option>

                {availableSubjects.map((subject) => (
                  <option
                    key={subject.id}
                    value={subject.id}
                  >
                    {subject.name}

                    {subject.short_name
                      ? ` (${subject.short_name})`
                      : ''}
                  </option>
                ))}

              </select>

            </div>

            <div className="modal-actions">

              <button
                type="button"
                className="button button-secondary"
                onClick={closeAddModal}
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
                  ? 'Додавання...'
                  : 'Додати до плану'}
              </button>

            </div>

          </form>

        )}

      </Modal>

      <ConfirmDialog
        open={Boolean(removingSubject)}
        title="Від’єднання дисципліни"
        description={
          `Від’єднати дисципліну «${removingSubject?.name ?? ''}»? Сама дисципліна залишиться у вашому списку.`
        }
        onClose={closeRemoveDialog}
        onConfirm={handleRemoveSubject}
        busy={removing}
        error={removeError}
      />

    </div>
  )
}