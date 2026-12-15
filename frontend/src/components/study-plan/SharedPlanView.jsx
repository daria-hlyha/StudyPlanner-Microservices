
import { useState } from 'react'
import { Link } from 'react-router-dom'

import {
  ArrowLeft,
  ClipboardList,
  CalendarDays,
  CalendarClock,
  BookOpen,
  Layers,
  FolderOpen,
  Eye,
  RotateCcw,
  FileText,
  ChartNoAxesCombined,
} from 'lucide-react'

import SharedPlanProgress from './SharedPlanProgress.jsx'


// ==========================================================
// 1. ДОПОМІЖНІ ФУНКЦІЇ
// ==========================================================

function formatDate(value) {
  if (!value) {
    return 'Не визначено'
  }

  const [year, month, day] = value.split('-')

  return `${day}.${month}.${year}`
}

function formatDateTime(value) {
  if (!value) {
    return 'Не визначено'
  }

  return new Date(value).toLocaleString('uk-UA', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    timeZone: 'Europe/Kyiv',
  })
}

function formatPeriod(start, end) {
  if (!start) {
    return 'Не визначено'
  }

  return end
    ? `${formatDateTime(start)} — ${formatDateTime(end)}`
    : formatDateTime(start)
}


// ==========================================================
// 2. ПЕРЕГЛЯД НАВЧАЛЬНИХ ЗАВДАНЬ
// ==========================================================

function SharedTasks({ tasks, getLabel }) {
  if (tasks.length === 0) {
    return (
      <p className="structure-empty">
        Навчальних завдань поки немає.
      </p>
    )
  }

  return (
    <div className="shared-resource-list">

      {tasks.map((task) => (
        <article
          key={task.id}
          className="shared-resource-card"
        >

          <div className="shared-resource-icon">
            <FileText size={19} />
          </div>

          <div className="shared-resource-content">

            <span className="structure-caption">
              {getLabel('task_type', task.task_type)}

              {task.task_number != null
                ? ` №${task.task_number}`
                : ''}
            </span>

            <h4>{task.title}</h4>

            {task.description && (
              <p>{task.description}</p>
            )}

          </div>

        </article>
      ))}

    </div>
  )
}


// ==========================================================
// 3. ПЕРЕГЛЯД СТРУКТУРИ НАВЧАЛЬНОГО ПЛАНУ
// ==========================================================

function SharedStructure({ structure, getLabel }) {

  const groups = [
    ...structure.subjects.map((subject) => ({
      key: subject.id,
      subject,
      title: subject.name,
      subjectId: subject.id,
    })),

    {
      key: 'general',
      subject: null,
      title: 'Загальні матеріали плану',
      subjectId: null,
    },
  ]

  return (
    <section className="plan-section glass-panel">

      <div className="plan-section-header">
        <div>
          <h3>Структура навчального плану</h3>
          <p>Дисципліни, модулі та навчальні завдання</p>
        </div>
      </div>

      <div className="structure-groups">

        {groups.map((group) => {

          const modules = structure.modules
            .filter(
              (module) =>
                (module.subject_id ?? null) === group.subjectId
            )
            .sort(
              (first, second) =>
                first.position - second.position
            )

          const directTasks = structure.tasks.filter(
            (task) =>
              !task.module_id &&
              (task.subject_id ?? null) === group.subjectId
          )

          const moduleIds = new Set(
            modules.map((module) => module.id)
          )

          const taskCount =
            directTasks.length +
            structure.tasks.filter(
              (task) => moduleIds.has(task.module_id)
            ).length

          const GroupIcon = group.subject
            ? BookOpen
            : FolderOpen

          return (
            <details
              key={group.key}
              className="structure-group shared-group"
            >

              <summary className="shared-group-summary">

                <div className="structure-group-icon">
                  <GroupIcon size={22} />
                </div>

                <div className="structure-copy">

                  {group.subject?.short_name && (
                    <span className="structure-caption">
                      {group.subject.short_name}
                    </span>
                  )}

                  <h3>{group.title}</h3>

                  <span className="structure-caption">
                    Модулів: {modules.length}
                    {' · '}
                    Завдань: {taskCount}
                  </span>

                </div>

              </summary>

              <div className="structure-group-content">

                <div className="structure-content-heading">
                  <h4>Навчальні модулі</h4>
                </div>

                {modules.length === 0 && (
                  <p className="structure-empty">
                    Навчальних модулів поки немає.
                  </p>
                )}

                {modules.map((module) => (
                  <details
                    key={module.id}
                    className="structure-module shared-group"
                  >

                    <summary className="shared-group-summary">

                      <div className="structure-module-icon">
                        <Layers size={19} />
                      </div>

                      <div className="structure-copy">

                        <span className="structure-caption">
                          Модуль {module.position}
                        </span>

                        <h4>{module.title}</h4>

                      </div>

                    </summary>

                    <div className="structure-module-content">

                      {module.description && (
                        <p className="structure-description">
                          {module.description}
                        </p>
                      )}

                      <SharedTasks
                        tasks={structure.tasks.filter(
                          (task) => task.module_id === module.id
                        )}
                        getLabel={getLabel}
                      />

                    </div>

                  </details>
                ))}

                <div className="structure-content-heading">
                  <h4>Завдання без модуля</h4>
                </div>

                <SharedTasks
                  tasks={directTasks}
                  getLabel={getLabel}
                />

              </div>

            </details>
          )
        })}

      </div>

    </section>
  )
}


// ==========================================================
// 4. ПЕРЕГЛЯД НАВЧАЛЬНИХ СЕСІЙ
// ==========================================================

function SharedSessions({ structure, getLabel }) {

  const subjects = new Map(
    structure.subjects.map(
      (subject) => [subject.id, subject.name]
    )
  )

  const tasks = new Map(
    structure.tasks.map(
      (task) => [task.id, task.title]
    )
  )

  const sessions = [...structure.sessions].sort(
    (first, second) =>
      new Date(first.start_at) - new Date(second.start_at)
  )

  return (
    <section className="plan-section glass-panel">

      <div className="plan-section-header">
        <div>
          <h3>Навчальні сесії</h3>
          <p>Запланований час самостійної підготовки</p>
        </div>
      </div>

      {sessions.length === 0 ? (

        <p className="structure-empty">
          Навчальних сесій поки немає.
        </p>

      ) : (

        <div className="shared-resource-list">

          {sessions.map((session) => (
            <article
              key={session.id}
              className="shared-resource-card"
            >

              <div className="shared-resource-icon">
                <CalendarClock size={20} />
              </div>

              <div className="shared-resource-content">

                <span className="structure-caption">
                  {getLabel(
                    'session_type',
                    session.session_type
                  )}
                </span>

                <h4>{session.title}</h4>

                {session.subject_id && (
                  <p>
                    Дисципліна:{' '}
                    {subjects.get(session.subject_id)
                      ?? 'Навчальна дисципліна'}
                  </p>
                )}

                {session.task_id && (
                  <p>
                    Завдання:{' '}
                    {tasks.get(session.task_id)
                      ?? 'Навчальне завдання'}
                  </p>
                )}

                <p>
                  {formatPeriod(
                    session.start_at,
                    session.end_at
                  )}
                </p>

                {session.description && (
                  <p>{session.description}</p>
                )}

              </div>

            </article>
          ))}

        </div>
      )}

    </section>
  )
}


// ==========================================================
// 5. ПЕРЕГЛЯД ВАЖЛИВИХ ПОДІЙ
// ==========================================================

function SharedEvents({ structure, getLabel }) {

  const subjects = new Map(
    structure.subjects.map(
      (subject) => [subject.id, subject.name]
    )
  )

  const tasks = new Map(
    structure.tasks.map(
      (task) => [task.id, task.title]
    )
  )

  const events = [...structure.events].sort(
    (first, second) =>
      String(first.event_date ?? first.start_at ?? '')
        .localeCompare(
          String(second.event_date ?? second.start_at ?? '')
        )
  )

  return (
    <section className="plan-section glass-panel">

      <div className="plan-section-header">
        <div>
          <h3>Важливі події</h3>
          <p>Дедлайни, захисти та інші навчальні події</p>
        </div>
      </div>

      {events.length === 0 ? (

        <p className="structure-empty">
          Важливих подій поки немає.
        </p>

      ) : (

        <div className="shared-resource-list">

          {events.map((event) => (
            <article
              key={event.id}
              className="shared-resource-card"
            >

              <div className="shared-resource-icon">
                <CalendarDays size={20} />
              </div>

              <div className="shared-resource-content">

                <span className="structure-caption">
                  {getLabel('event_type', event.event_type)}
                </span>

                <h4>{event.title}</h4>

                {event.subject_id && (
                  <p>
                    Дисципліна:{' '}
                    {subjects.get(event.subject_id)
                      ?? 'Навчальна дисципліна'}
                  </p>
                )}

                {event.task_id && (
                  <p>
                    Завдання:{' '}
                    {tasks.get(event.task_id)
                      ?? 'Навчальне завдання'}
                  </p>
                )}

                <p>
                  {event.event_date
                    ? formatDate(event.event_date)
                    : formatPeriod(
                        event.start_at,
                        event.end_at
                      )}
                </p>

                {event.description && (
                  <p>{event.description}</p>
                )}

              </div>

            </article>
          ))}

        </div>
      )}

    </section>
  )
}


// ==========================================================
// 6. ГОЛОВНИЙ КОМПОНЕНТ СПІЛЬНОГО ПЛАНУ
// ==========================================================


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


export default function SharedPlanView({
  structure,
  permissions,
  getLabel,
  loading,
  onReload,
}) {

  const [activeTab, setActiveTab] = useState('structure')

  const plan = structure.plan
  const roleLabel =
  permissions?.role === 'commenter'
    ? 'Commenter — Коментатор'
    : permissions?.role === 'viewer'
      ? 'Viewer — Переглядач'
      : 'Спільний доступ'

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

      {/* Інформація про режим доступу */}

      <section className="shared-access-banner glass-panel">

        <div className="shared-access-banner-icon">
          <Eye size={22} />
        </div>


        <div className="shared-access-copy">

          <strong>Спільний навчальний план</strong>

          <div className="shared-plan-access">
            <Eye size={15} />
            <span>{roleLabel}</span>
          </div>

          <p>
            {permissions?.can_comment
              ? 'Вам надано право перегляду та коментування. Функція додавання коментарів поки недоступна.'
              : 'Вам надано право перегляду навчального плану.'}
          </p>

          <p>
            Змінювати навчальні матеріали може лише власник.
          </p>

        </div>


        <button
          type="button"
          className="button button-secondary"
          onClick={onReload}
          disabled={loading}
        >
          <RotateCcw size={16} />

          {loading
            ? 'Оновлення...'
            : 'Оновити'}
        </button>

      </section>

      {/* Навігація */}

      <nav
        className="plan-tabs plan-tabs-compact glass-panel shared-plan-tabs"
        aria-label="Розділи спільного навчального плану"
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

      {/* Перегляд дозволених ресурсів */}

      {activeTab === 'structure' && (
        <SharedStructure
          structure={structure}
          getLabel={getLabel}
        />
      )}

      {activeTab === 'sessions' && (
        <SharedSessions
          structure={structure}
          getLabel={getLabel}
        />
      )}

      {activeTab === 'events' && (
        <SharedEvents
          structure={structure}
          getLabel={getLabel}
        />
      )}

      {activeTab === 'progress' && (
        <SharedPlanProgress
          structure={structure}
        />
      )}

    </div>
  )
}
