import { useEffect, useState } from 'react'
import {
  BookOpenCheck,
  GraduationCap, ListTodo,
} from 'lucide-react'

import '../styles/final-layout.css'

import { useAuth } from '../context/useAuth.js'
import { studyPlanApi } from '../api/studyPlan.js'
import { progressApi } from '../api/progress.js'

const TIMEZONE = 'Europe/Kyiv'

function getDisplayName(user) {
  return user?.profile?.full_name || user?.username || 'Користувач'
}

function formatCalendarDate(item) {
  const date = new Date(`${item.date}T12:00:00Z`).toLocaleDateString('uk-UA', {
    timeZone: 'UTC', day: 'numeric', month: 'long',
  })
  if (item.all_day) return `${date} · Увесь день`
  const time = new Date(item.start_at).toLocaleTimeString('uk-UA', {
    timeZone: TIMEZONE, hour: '2-digit', minute: '2-digit',
  })
  return `${date} · ${time}`
}

async function loadOverview(token) {
  const now = new Date()
  const end = new Date(now.getTime() + 7 * 24 * 60 * 60 * 1000)
  const [plans, subjects, tasks, calendar, progress] = await Promise.allSettled([
    studyPlanApi.getPlans(token, { limit: 1, offset: 0 }),
    studyPlanApi.getSubjects(token, { limit: 1, offset: 0 }),
    studyPlanApi.getTasks(token, { limit: 1, offset: 0 }),
    studyPlanApi.getCalendar(token, {
      date_from: now.toISOString(), date_to: end.toISOString(), timezone: TIMEZONE,
    }),
    progressApi.getMySummary(token),
  ])
  return {
    plans, subjects, tasks, calendar, progress,
  }
}

function metricValue(result) {
  return result?.status === 'fulfilled' ? result.value.total : '—'
}

export default function DashboardPage() {
  const { user, token } = useAuth()
  const [snapshot, setSnapshot] = useState(null)
  const [revision, setRevision] = useState(0)
  const data = snapshot?.token === token && snapshot?.revision === revision
    ? snapshot.data : null

  useEffect(() => {
    if (!token) return
    let active = true
    loadOverview(token).then((result) => {
      if (active) setSnapshot({ token, revision, data: result })
    })
    return () => { active = false }
  }, [token, revision])

  const loading = !data
  const failed = data && Object.values(data).some((result) => result.status === 'rejected')
  const stats = [
    { title: 'Навчальні плани', result: data?.plans, description: 'Усі створені плани', icon: BookOpenCheck },
    { title: 'Дисципліни', result: data?.subjects, description: 'Ваші навчальні предмети', icon: GraduationCap },
    { title: 'Завдання', result: data?.tasks, description: 'Усі навчальні завдання', icon: ListTodo },
  ]
  const entries = data?.calendar.status === 'fulfilled'
    ? data.calendar.value.items.slice(0, 5) : []
  const overall = data?.progress.status === 'fulfilled' ? data.progress.value.overall : null

  return (
    <div className="page-stack overview-page">
      <section className="hero-panel glass-panel">
        <div className="hero-copy">
          <span className="hero-badge">StudyPlanner</span>
          <h2>Вітаємо, {getDisplayName(user)}!</h2>
          <p>
            Ваш персональний простір для планування навчання,
            організації часу та відстеження досягнень.
          </p>
        </div>
        <div className="hero-side">
          <div className="hero-side-card glass-soft overview-progress">
            <span className="hero-side-label">Навчальний прогрес</span>
            <strong>{overall ? `${overall.completed} із ${overall.total_tasks}` : '—'}</strong>
            <p>{loading ? 'Завантаження…' : overall ? (overall.total_tasks === 0 ? 'Немає завдань для відстеження.' : 'Виконано серед завдань, доданих до відстеження.') : 'Не вдалося отримати прогрес.'}</p>
          </div>
        </div>
      </section>

      {failed && (
        <div className="alert alert-error" role="alert">
          Частину даних не вдалося завантажити.{' '}
          <button type="button" className="button button-secondary" onClick={() => setRevision((value) => value + 1)}>
            Повторити спробу
          </button>
        </div>
      )}
      {loading && <p role="status">Завантаження навчальних даних…</p>}

      <section className="stats-grid" aria-label="Навчальна статистика">
        {stats.map((item) => {
          const Icon = item.icon
          return (
            <article key={item.title} className="metric-card glass-panel">
              <div className="metric-icon"><Icon size={20} /></div>
              <div className="metric-content">
                <span>{item.title}</span>
                <strong>{metricValue(item.result)}</strong>
                <p>{item.description}</p>
              </div>
            </article>
          )
        })}
      </section>

      <section className="dashboard-grid">
        <article className="content-card glass-panel">
          <div className="card-heading"><h3>Найближчі навчальні події</h3></div>
          <p className="card-subtitle">Наступні 7 днів · за київським часом</p>
          {loading ? <p>Завантаження…</p> : data.calendar.status === 'rejected' ? (
            <p>Не вдалося завантажити календар.</p>
          ) : entries.length === 0 ? (
            <p>На цей період немає запланованих занять, сесій або подій.</p>
          ) : (
            <ul className="feature-list">
              {entries.map((item) => (
                <li key={`${item.item_type}:${item.id}`}>
                  <strong>{item.title}</strong>
                  <div>{formatCalendarDate(item)} · {item.type_label}</div>
                  {item.related_events?.map((event) => (
                    <div key={event.id}>{event.type_label}: {event.title}</div>
                  ))}
                </li>
              ))}
            </ul>
          )}
        </article>

        <article className="content-card glass-panel">
          <div className="card-heading"><h3>Про StudyPlanner</h3></div>
          <p className="card-subtitle">
            Усі складові навчального процесу в одному просторі:
          </p>
          <ul className="feature-list">
            <li>Планування — дисципліни, навчальні плани, модулі та завдання.</li>
            <li>Організація часу — заняття, самостійне навчання та важливі події.</li>
            <li>Відстеження результатів — виконання завдань і навчальні цілі.</li>
          </ul>
        </article>
      </section>
    </div>
  )
}
