import { useEffect, useState } from 'react'
import {
  CircleCheckBig,
  CircleDashed,
  ListTodo,
  RotateCcw,
  TrendingUp,
} from 'lucide-react'

import { useAuth } from '../../context/useAuth.js'
import { progressApi } from '../../api/progress.js'

import { usePlanProgress } from './progressContext.js'
import GoalsList from './GoalsList.jsx'
import ModuleProgress from './ModuleProgress.jsx'
import ProgressBar from './ProgressBar.jsx'
import ProgressStats from './ProgressStats.jsx'

import '../../styles/progress.css'

// Вкладка «Прогрес» навчального плану: показники плану,
// прогрес модулів і навчальні цілі плану (дані Progress Service)
export default function PlanProgress({ structure }) {
  const { token } = useAuth()
  const progress = usePlanProgress()

  const plan = structure.plan
  const version = progress?.version ?? 0
  const syncing = progress?.syncing ?? false

  const [planProgress, setPlanProgress] = useState(null)
  const [modulesProgress, setModulesProgress] = useState([])
  const [goals, setGoals] = useState([])

  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [revision, setRevision] = useState(0)

  useEffect(() => {
    // Показники завантажуються після синхронізації завдань плану
    if (syncing) {
      return undefined
    }

    let active = true

    Promise.all([
      progressApi.getPlanProgress(token, plan.id),
      progressApi.getPlanModulesProgress(token, plan.id),
      progressApi.getGoals(token),
    ])
      .then(([planData, modulesData, goalsData]) => {
        if (active) {
          setPlanProgress(planData)
          setModulesProgress(modulesData)
          setGoals(goalsData.filter((goal) => goal.plan_id === plan.id))
          setError('')
        }
      })
      .catch((requestError) => {
        if (active) {
          setError(`Не вдалося отримати прогрес плану. ${requestError.message}`)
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
  }, [token, plan.id, version, syncing, revision])

  function reload() {
    setLoading(true)
    setError('')
    setRevision((previous) => previous + 1)
  }

  function handleGoalsChanged(text) {
    setMessage(text)
    reload()
  }

  const subjectsById = new Map(
    structure.subjects.map((subject) => [subject.id, subject])
  )

  const progressByModule = new Map(
    modulesProgress.map((item) => [item.scope_id, item])
  )

  const modules = [...structure.modules].sort(
    (first, second) =>
      String(first.subject_id ?? '').localeCompare(String(second.subject_id ?? ''))
      || first.position - second.position
  )

  // Завдання без модуля (за даними Progress Service)
  const tasksWithoutModule = [...(progress?.trackedTasks.values() ?? [])]
    .filter((task) => !task.module_id)

  const withoutModuleProgress = {
    total_tasks: tasksWithoutModule.length,
    completed: tasksWithoutModule.filter((task) => task.status === 'completed').length,
  }
  withoutModuleProgress.progress_percent = withoutModuleProgress.total_tasks
    ? Math.round(withoutModuleProgress.completed / withoutModuleProgress.total_tasks * 10000) / 100
    : 0

  const total = planProgress?.total_tasks ?? 0
  const completed = planProgress?.completed ?? 0

  return (
    <div className="progress-plan">

      {progress?.error && (
        <div className="alert alert-error progress-alert" role="alert">
          <span>{progress.error}</span>

          <button
            type="button"
            className="button button-secondary"
            onClick={progress.retry}
          >
            <RotateCcw size={16} />
            Повторити синхронізацію
          </button>
        </div>
      )}

      {error && (
        <div className="alert alert-error progress-alert" role="alert">
          <span>{error}</span>

          <button
            type="button"
            className="button button-secondary"
            onClick={reload}
          >
            <RotateCcw size={16} />
            Повторити спробу
          </button>
        </div>
      )}

      {message && (
        <div className="alert alert-success progress-alert" role="status">
          {message}
        </div>
      )}

      {(syncing || loading) && !planProgress ? (
        <div className="resource-loading glass-panel">
          <div className="resource-spinner" aria-hidden="true" />
          <p role="status">
            {syncing
              ? 'Синхронізація завдань з Progress Service...'
              : 'Завантаження прогресу...'}
          </p>
        </div>
      ) : planProgress && (
        <>
          <ProgressStats
            items={[
              { label: 'Усього завдань', value: total, icon: ListTodo },
              { label: 'Виконано', value: completed, icon: CircleCheckBig, tone: 'success' },
              { label: 'Не виконано', value: total - completed, icon: CircleDashed, tone: 'warning' },
              { label: 'Прогрес плану', value: `${planProgress.progress_percent}%`, icon: TrendingUp, tone: 'accent' },
            ]}
          />

          <section className="plan-section glass-panel">
            <div className="plan-section-header">
              <div>
                <h3>Виконання навчального плану</h3>
                <p>Враховуються всі завдання плану: у модулях і без модуля</p>
              </div>
            </div>

            <ProgressBar
              value={planProgress.progress_percent}
              title={plan.title}
              caption={`Виконано ${completed} із ${total} завдань`}
            />

            <div className="progress-status-summary">
              <span className="progress-status-pill progress-status-not_started">
                Не розпочато: {planProgress.not_started}
              </span>
              <span className="progress-status-pill progress-status-in_progress">
                У процесі: {planProgress.in_progress}
              </span>
              <span className="progress-status-pill progress-status-completed">
                Виконано: {planProgress.completed}
              </span>
              <span className="progress-status-pill progress-status-postponed">
                Відкладено: {planProgress.postponed}
              </span>
            </div>
          </section>

          <section className="plan-section glass-panel">
            <div className="plan-section-header">
              <div>
                <h3>Прогрес навчальних модулів</h3>
                <p>Статуси завдань змінюються у вкладці «Структура плану»</p>
              </div>
            </div>

            {modules.length === 0 && tasksWithoutModule.length === 0 ? (
              <p className="structure-empty">
                У плані поки немає модулів і завдань.
              </p>
            ) : (
              <div className="progress-module-list">
                {modules.map((module) => (
                  <ModuleProgress
                    key={module.id}
                    title={module.title}
                    caption={
                      subjectsById.get(module.subject_id)?.name
                      ?? 'Загальні матеріали плану'
                    }
                    progress={progressByModule.get(module.id)}
                  />
                ))}

                {tasksWithoutModule.length > 0 && (
                  <ModuleProgress
                    title="Завдання без модуля"
                    progress={withoutModuleProgress}
                  />
                )}
              </div>
            )}
          </section>

          <GoalsList
            goals={goals}
            plans={[plan]}
            modulesByPlan={{ [plan.id]: structure.modules }}
            fixedPlanId={plan.id}
            onChanged={handleGoalsChanged}
            title="Навчальні цілі плану"
          />
        </>
      )}

    </div>
  )
}
