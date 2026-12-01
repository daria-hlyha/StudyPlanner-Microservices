import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import {
  ArrowRight,
  ChevronDown,
  ChevronRight,
  CircleCheckBig,
  ClipboardList,
  ListTodo,
  RotateCcw,
  Target,
  TrendingUp,
} from 'lucide-react'

import { useAuth } from '../context/useAuth.js'
import { studyPlanApi } from '../api/studyPlan.js'
import { progressApi } from '../api/progress.js'

import EmptyState from '../components/EmptyState.jsx'
import usePersistentState from '../hooks/usePersistentState.js'

import GoalsList from '../components/progress/GoalsList.jsx'
import ModuleProgress from '../components/progress/ModuleProgress.jsx'
import ProgressBar from '../components/progress/ProgressBar.jsx'
import ProgressStats from '../components/progress/ProgressStats.jsx'
import { reconcileOrphanedTasks, syncPlanTasks } from '../components/progress/progressSync.js'

import '../styles/progress.css'

async function loadAllPlans(token) {
  const items = []
  const limit = 100
  let offset = 0

  while (true) {
    const response = await studyPlanApi.getPlans(token, { limit, offset })

    items.push(...response.items)
    offset += response.items.length

    if (response.items.length === 0 || offset >= response.total) {
      return items
    }
  }
}

// Завантаження даних сторінки: навчальні плани зі Study Plan Service,
// синхронізація їхніх завдань і показники Progress Service
async function loadProgressData(token) {
  const plans = await loadAllPlans(token)

  const structures = await Promise.allSettled(
    plans.map((plan) => studyPlanApi.getPlanStructure(token, plan.id))
  )

  const loadedStructures = structures
    .filter((result) => result.status === 'fulfilled')
    .map((result) => result.value)

  const syncResults = await Promise.allSettled(
    loadedStructures.map((structure) => syncPlanTasks(token, structure))
  )

  // Очищення записів видалених завдань, навіть якщо їхній план уже відсутній.
  const [orphanResult] = await Promise.allSettled([reconcileOrphanedTasks(token)])

  const syncFailed =
    orphanResult.status === 'rejected' ||
    structures.some((result) => result.status === 'rejected')
    || syncResults.some((result) => result.status === 'rejected')

  const [summary, goals] = await Promise.all([
    progressApi.getMySummary(token),
    progressApi.getGoals(token),
  ])

  const modulesProgress = await Promise.all(
    plans.map((plan) =>
      progressApi.getPlanModulesProgress(token, plan.id).catch(() => [])
    )
  )

  const modulesByPlan = {}
  loadedStructures.forEach((structure) => {
    modulesByPlan[structure.plan.id] = structure.modules
  })

  const moduleProgressByPlan = {}
  plans.forEach((plan, index) => {
    moduleProgressByPlan[plan.id] = new Map(
      modulesProgress[index].map((item) => [item.scope_id, item])
    )
  })

  return {
    plans,
    modulesByPlan,
    moduleProgressByPlan,
    summary,
    goals,
    syncFailed,
  }
}

export default function ProgressPage() {
  const { token, user } = useAuth()
  const navigate = useNavigate()

  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [revision, setRevision] = useState(0)

  const [expandedPlans, setExpandedPlans] = usePersistentState(
    `studyplanner:${user.user_id}:progress:expanded-plans`,
    []
  )

  useEffect(() => {
    let active = true

    loadProgressData(token)
      .then((result) => {
        if (active) {
          setData(result)
          setError('')
        }
      })
      .catch((requestError) => {
        if (active) {
          setError(`Не вдалося отримати навчальний прогрес. ${requestError.message}`)
        }
      })
      .finally(() => {
        if (active) {
          setLoading(false)
        }
      })

    return () => {
      active = false
    }
  }, [token, revision])

  function reload() {
    setLoading(true)
    setError('')
    setRevision((previous) => previous + 1)
  }

  function handleGoalsChanged(text) {
    setMessage(text)
    reload()
  }

  function togglePlan(planId) {
    setExpandedPlans((previous) =>
      previous.includes(planId)
        ? previous.filter((item) => item !== planId)
        : [...previous, planId]
    )
  }

  if (loading && !data) {
    return (
      <div className="resource-loading glass-panel">
        <div className="resource-spinner" aria-hidden="true" />
        <p role="status">Синхронізація та завантаження навчального прогресу...</p>
      </div>
    )
  }

  if (error && !data) {
    return (
      <section className="resource-loading glass-panel">
        <div className="alert alert-error" role="alert">{error}</div>

        <button type="button" className="button button-secondary" onClick={reload}>
          <RotateCcw size={17} />
          Повторити спробу
        </button>
      </section>
    )
  }

  const { plans, modulesByPlan, moduleProgressByPlan, summary, goals, syncFailed } = data
  const overall = summary.overall
  const progressByPlan = new Map(summary.plans.map((item) => [item.scope_id, item]))
  const activeGoals = goals.filter((goal) => goal.goal_status === 'in_progress').length

  return (
    <div className="page-stack progress-page">

      {syncFailed && (
        <div className="alert alert-error progress-alert" role="alert">
          <span>
            Частину завдань не вдалося синхронізувати. Показники можуть бути неповними.
          </span>

          <button type="button" className="button button-secondary" onClick={reload}>
            <RotateCcw size={16} />
            Синхронізувати ще раз
          </button>
        </div>
      )}

      {error && (
        <div className="alert alert-error" role="alert">{error}</div>
      )}

      {message && (
        <div className="alert alert-success" role="status">{message}</div>
      )}

      {loading && (
        <p className="structure-caption" role="status">Оновлення показників...</p>
      )}

      <ProgressStats
        items={[
          { label: 'Усього завдань', value: overall.total_tasks, icon: ListTodo },
          { label: 'Виконано', value: overall.completed, icon: CircleCheckBig, tone: 'success' },
          { label: 'Загальний прогрес', value: `${overall.progress_percent}%`, icon: TrendingUp, tone: 'accent' },
          { label: 'Активні цілі', value: activeGoals, icon: Target, tone: 'warning' },
        ]}
      />

      <section className="plan-section glass-panel">
        <div className="plan-section-header">
          <div>
            <h3>Прогрес навчальних планів</h3>
            <p>
              У процесі: {overall.in_progress}
              {' · '}Відкладено: {overall.postponed}
              {' · '}Не розпочато: {overall.not_started}
            </p>
          </div>
        </div>

        {plans.length === 0 ? (
          <EmptyState
            icon={ClipboardList}
            title="Навчальних планів поки немає"
            description="Створіть навчальний план і завдання, щоб відстежувати їх виконання."
            actionLabel="Перейти до планів"
            onAction={() => navigate('/plans')}
          />
        ) : (
          <div className="progress-plan-list">
            {plans.map((plan) => {
              const planProgress = progressByPlan.get(plan.id)
              const total = planProgress?.total_tasks ?? 0
              const completed = planProgress?.completed ?? 0
              const modules = modulesByPlan[plan.id] ?? []
              const expanded = expandedPlans.includes(plan.id)

              return (
                <article key={plan.id} className="progress-plan-row">

                  <div className="progress-plan-row-main">
                    <button
                      type="button"
                      className="icon-button"
                      onClick={() => togglePlan(plan.id)}
                      aria-expanded={expanded}
                      aria-label={expanded ? 'Сховати модулі' : 'Показати модулі'}
                      disabled={modules.length === 0}
                    >
                      {expanded ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
                    </button>

                    <ProgressBar
                      value={planProgress?.progress_percent ?? 0}
                      title={plan.title}
                      caption={
                        total === 0
                          ? 'Завдань поки немає'
                          : `Виконано ${completed} із ${total} · модулів: ${modules.length}`
                      }
                    />

                    <Link
                      to={`/plans/${plan.id}`}
                      className="icon-button"
                      title="Відкрити навчальний план"
                      aria-label="Відкрити навчальний план"
                    >
                      <ArrowRight size={16} />
                    </Link>
                  </div>

                  {expanded && modules.length > 0 && (
                    <div className="progress-module-list progress-plan-modules">
                      {[...modules]
                        .sort((first, second) => first.position - second.position)
                        .map((module) => (
                          <ModuleProgress
                            key={module.id}
                            title={module.title}
                            progress={moduleProgressByPlan[plan.id]?.get(module.id)}
                          />
                        ))}
                    </div>
                  )}

                </article>
              )
            })}
          </div>
        )}
      </section>

      <GoalsList
        goals={goals}
        plans={plans}
        modulesByPlan={modulesByPlan}
        onChanged={handleGoalsChanged}
      />

    </div>
  )
}
