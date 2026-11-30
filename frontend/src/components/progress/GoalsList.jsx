import { useState } from 'react'
import {
  CalendarDays,
  Pencil,
  Plus,
  Target,
  Trash2,
} from 'lucide-react'

import { useAuth } from '../../context/useAuth.js'
import { progressApi, GOAL_STATUSES } from '../../api/progress.js'

import ConfirmDialog from '../ConfirmDialog.jsx'
import EmptyState from '../EmptyState.jsx'
import GoalForm from './GoalForm.jsx'
import ProgressBar from './ProgressBar.jsx'

const STATUS_ORDER = {
  in_progress: 0,
  achieved: 1,
  not_achieved: 2,
}

function formatDate(value) {
  if (!value) {
    return ''
  }

  const [year, month, day] = value.split('-')

  return `${day}.${month}.${year}`
}

// Перелік навчальних цілей з можливістю створення, редагування та видалення.
// Відсоток і стан цілі розраховує Progress Service.
export default function GoalsList({
  goals,
  plans = [],
  modulesByPlan = {},
  fixedPlanId = null,
  onChanged,
  title = 'Навчальні цілі',
  description = 'Кількість виконаних завдань за обраний період',
}) {
  const { token } = useAuth()

  const [formGoal, setFormGoal] = useState(null)
  const [formOpen, setFormOpen] = useState(false)
  const [formKey, setFormKey] = useState(0)

  const [deletingGoal, setDeletingGoal] = useState(null)
  const [deleting, setDeleting] = useState(false)
  const [deleteError, setDeleteError] = useState('')

  const plansById = new Map(plans.map((plan) => [plan.id, plan]))

  const sortedGoals = [...goals].sort(
    (first, second) =>
      STATUS_ORDER[first.goal_status] - STATUS_ORDER[second.goal_status]
      || first.end_date.localeCompare(second.end_date)
  )

  const activeCount = goals.filter((goal) => goal.goal_status === 'in_progress').length
  const achievedCount = goals.filter((goal) => goal.goal_status === 'achieved').length

  function openForm(goal = null) {
    setFormGoal(goal)
    setFormKey((previous) => previous + 1)
    setFormOpen(true)
  }

  function handleSaved(message) {
    setFormOpen(false)
    onChanged(message)
  }

  function getContext(goal) {
    const parts = []

    if (goal.plan_id && !fixedPlanId) {
      parts.push(plansById.get(goal.plan_id)?.title ?? 'Навчальний план')
    }

    if (goal.module_id) {
      const module = (modulesByPlan[goal.plan_id] ?? []).find(
        (item) => item.id === goal.module_id
      )
      parts.push(module ? `Модуль «${module.title}»` : 'Навчальний модуль')
    }

    if (!goal.plan_id) {
      parts.push('Усі навчальні плани')
    }

    return parts.join(' · ')
  }

  async function handleDelete() {
    if (!deletingGoal) {
      return
    }

    setDeleting(true)
    setDeleteError('')

    try {
      await progressApi.deleteGoal(token, deletingGoal.goal_id)
      setDeletingGoal(null)
      onChanged('Навчальну ціль успішно видалено.')
    } catch (requestError) {
      setDeleteError(requestError.message)
    } finally {
      setDeleting(false)
    }
  }

  return (
    <section className="plan-section glass-panel progress-goals">

      <div className="plan-section-header">
        <div>
          <h3>{title}</h3>
          <p>
            {description}
            {goals.length > 0 && ` · активні: ${activeCount} · досягнуті: ${achievedCount}`}
          </p>
        </div>

        <button
          type="button"
          className="button button-primary"
          onClick={() => openForm()}
        >
          <Plus size={17} />
          Додати
        </button>
      </div>

      {sortedGoals.length === 0 ? (
        <EmptyState
          icon={Target}
          title="Навчальних цілей поки немає"
          description="Поставте ціль, наприклад, виконати 10 завдань за тиждень."
        />
      ) : (
        <div className="progress-goal-list">
          {sortedGoals.map((goal) => (
            <article key={goal.goal_id} className="progress-goal">

              <div className="progress-goal-top">
                <div className="progress-goal-copy">
                  <h4>{goal.title}</h4>

                  <span className="structure-caption">
                    <CalendarDays size={13} />
                    {formatDate(goal.start_date)} — {formatDate(goal.end_date)}
                    {getContext(goal) && ` · ${getContext(goal)}`}
                  </span>
                </div>

                <span className={`progress-goal-status progress-goal-${goal.goal_status}`}>
                  {GOAL_STATUSES[goal.goal_status]}
                </span>

                <div className="resource-card-actions">
                  <button
                    type="button"
                    className="icon-button"
                    title="Редагувати ціль"
                    aria-label="Редагувати ціль"
                    onClick={() => openForm(goal)}
                  >
                    <Pencil size={15} />
                  </button>

                  <button
                    type="button"
                    className="icon-button icon-button-danger"
                    title="Видалити ціль"
                    aria-label="Видалити ціль"
                    onClick={() => {
                      setDeletingGoal(goal)
                      setDeleteError('')
                    }}
                  >
                    <Trash2 size={15} />
                  </button>
                </div>
              </div>

              <ProgressBar
                value={goal.achievement_percent}
                caption={`Виконано ${Math.min(goal.completed_count, goal.target_count)} із ${goal.target_count}`}
                compact
              />

            </article>
          ))}
        </div>
      )}

      {formOpen && (
        <GoalForm
          key={formKey}
          open={formOpen}
          goal={formGoal}
          plans={plans}
          modulesByPlan={modulesByPlan}
          fixedPlanId={fixedPlanId}
          onClose={() => setFormOpen(false)}
          onSaved={handleSaved}
        />
      )}

      <ConfirmDialog
        open={Boolean(deletingGoal)}
        title="Видалення навчальної цілі"
        description={`Видалити ціль «${deletingGoal?.title ?? ''}»?`}
        onClose={() => {
          if (!deleting) {
            setDeletingGoal(null)
            setDeleteError('')
          }
        }}
        onConfirm={handleDelete}
        busy={deleting}
        error={deleteError}
      />

    </section>
  )
}
