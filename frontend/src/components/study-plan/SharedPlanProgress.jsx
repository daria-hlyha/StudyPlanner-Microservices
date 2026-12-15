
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

import ProgressBar from '../progress/ProgressBar.jsx'
import ProgressStats from '../progress/ProgressStats.jsx'
import ModuleProgress from '../progress/ModuleProgress.jsx'

import '../../styles/progress.css'


// ==========================================================
// ПЕРЕГЛЯД ПРОГРЕСУ СПІЛЬНОГО НАВЧАЛЬНОГО ПЛАНУ
// ==========================================================

export default function SharedPlanProgress({ structure }) {

  const { token } = useAuth()

  const plan = structure.plan

  const [planProgress, setPlanProgress] = useState(null)
  const [modulesProgress, setModulesProgress] = useState([])

  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [revision, setRevision] = useState(0)


  // ========================================================
  // 1. ЗАВАНТАЖЕННЯ ПРОГРЕСУ
  // ========================================================

  useEffect(() => {
    let active = true

    async function loadProgress() {
      try {

        // Виключно операції читання
        const [
          planData,
          modulesData,
        ] = await Promise.all([
          progressApi.getPlanProgress(
            token,
            plan.id
          ),

          progressApi.getPlanModulesProgress(
            token,
            plan.id
          ),
        ])

        if (!active) {
          return
        }

        setPlanProgress(planData)
        setModulesProgress(modulesData)
        setError('')

      } catch (requestError) {

        if (active) {
          setPlanProgress(null)
          setModulesProgress([])

          if (
            requestError.status === 403 ||
            requestError.status === 404
          ) {

            setError(
              'Прогрес навчального плану недоступний.'
            )

          } else {

            setError(
              `Не вдалося отримати прогрес плану. ${requestError.message}`
            )

          }
        }

      } finally {

        if (active) {
          setLoading(false)
        }

      }
    }

    loadProgress()

    return () => {
      active = false
    }

  }, [token, plan.id, revision])


  function reload() {
    setLoading(true)
    setError('')
    setPlanProgress(null)
    setModulesProgress([])
    setRevision((previous) => previous + 1)
  }


  // ========================================================
  // 2. ЗАВАНТАЖЕННЯ ТА ОБРОБКА ПОМИЛОК
  // ========================================================

  if (loading) {
    return (
      <div className="resource-loading glass-panel">

        <div
          className="resource-spinner"
          aria-hidden="true"
        />

        <p role="status">
          Завантаження прогресу...
        </p>

      </div>
    )
  }

  if (error || !planProgress) {
    return (
      <section className="resource-loading glass-panel">

        <div className="alert alert-error" role="alert">
          {error || 'Не вдалося отримати прогрес плану.'}
        </div>

        <button
          type="button"
          className="button button-secondary"
          onClick={reload}
        >
          <RotateCcw size={16} />
          Повторити спробу
        </button>

      </section>
    )
  }


  // ========================================================
  // 3. ПІДГОТОВКА ДАНИХ
  // ========================================================

  const subjectsById = new Map(
    structure.subjects.map(
      (subject) => [subject.id, subject.name]
    )
  )

  const progressByModule = new Map(
    modulesProgress.map(
      (item) => [item.scope_id, item]
    )
  )

  const modules = [...structure.modules].sort(
    (first, second) =>
      String(first.subject_id ?? '').localeCompare(
        String(second.subject_id ?? '')
      ) || first.position - second.position
  )

  const total = planProgress.total_tasks
  const completed = planProgress.completed


  // ========================================================
  // 4. ІНТЕРФЕЙС ПЕРЕГЛЯДУ ПРОГРЕСУ
  // ========================================================

  return (
    <div className="progress-plan">

      <ProgressStats
        items={[
          {
            label: 'Усього завдань',
            value: total,
            icon: ListTodo,
          },
          {
            label: 'Виконано',
            value: completed,
            icon: CircleCheckBig,
            tone: 'success',
          },
          {
            label: 'Не виконано',
            value: total - completed,
            icon: CircleDashed,
            tone: 'warning',
          },
          {
            label: 'Прогрес плану',
            value: `${planProgress.progress_percent}%`,
            icon: TrendingUp,
            tone: 'accent',
          },
        ]}
      />

      {/* Загальний прогрес навчального плану */}

      <section className="plan-section glass-panel">

        <div className="plan-section-header">

          <div>
            <h3>Виконання навчального плану</h3>

            <p>
              Перегляд прогресу спільного плану
            </p>
          </div>

          <button
            type="button"
            className="button button-secondary"
            onClick={reload}
          >
            <RotateCcw size={16} />
            Оновити
          </button>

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

      {/* Прогрес навчальних модулів */}

      <section className="plan-section glass-panel">

        <div className="plan-section-header">

          <div>
            <h3>Прогрес навчальних модулів</h3>

            <p>
              Поточний стан виконання завдань
            </p>
          </div>

        </div>

        {modules.length === 0 ? (

          <p className="structure-empty">
            У плані поки немає навчальних модулів.
          </p>

        ) : (

          <div className="progress-module-list">

            {modules.map((module) => (
              <ModuleProgress
                key={module.id}
                title={module.title}
                caption={
                  subjectsById.get(module.subject_id)
                  ?? 'Загальні матеріали плану'
                }
                progress={progressByModule.get(module.id)}
              />
            ))}

          </div>

        )}

      </section>

    </div>
  )
}
