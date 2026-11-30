import { Link } from 'react-router-dom'
import {
  ArrowRight,
  BookOpenCheck,
  CalendarClock,
  ChartNoAxesCombined,
  UserRoundPen,
} from 'lucide-react'

import { useAuth } from '../context/useAuth.js'

function getDisplayName(user) {
  return user?.profile?.full_name || user?.username || 'Користувач'
}

const stats = [
  {
    title: 'Auth Service',
    value: 'Готово',
    description: 'Реєстрація, вхід, вихід, відновлення сесії',
    icon: UserRoundPen,
  },
  {
    title: 'Study Plan Service',
    value: 'API Ready',
    description: 'Готово до інтеграції сторінок планів і подій',
    icon: CalendarClock,
  },
  {
    title: 'Progress Service',
    value: 'API Ready',
    description: 'Готово до інтеграції сторінок прогресу',
    icon: ChartNoAxesCombined,
  },
]

export default function DashboardPage() {
  const { user } = useAuth()

  return (
    <div className="page-stack">
      <section className="hero-panel glass-panel">
        <div className="hero-copy">
          <span className="hero-badge">
            StudyPlanner Workspace
          </span>

          <h2>
            Вітаємо, {getDisplayName(user)}!
          </h2>

          <p>
            Ви вже успішно підключили Auth Service
            через сучасний React frontend. Тепер
            цей інтерфейс стане базою для демонстрації
            всього мікросервісного проєкту викладачу.
          </p>

          <div className="hero-actions">
            <Link
              to="/profile"
              className="button button-primary"
            >
              Налаштувати профіль
              <ArrowRight size={18} />
            </Link>

            <div className="hero-inline-note glass-soft">
              <BookOpenCheck size={16} />
              <span>
                Обов’язкові вимоги Auth Service вже
                працюють через UI
              </span>
            </div>
          </div>
        </div>

        <div className="hero-side">
          <div className="hero-side-card glass-soft">
            <span className="hero-side-label">
              Поточний етап
            </span>
            <strong>Frontend MVP</strong>
            <p>
              Побудовано основу робочого простору
              з сучасним візуальним стилем.
            </p>
          </div>

          <div className="hero-side-card glass-soft">
            <span className="hero-side-label">
              Далі
            </span>
            <strong>Study Plan + Progress</strong>
            <p>
              Наступний крок — підключення планів,
              подій, завдань і прогресу.
            </p>
          </div>
        </div>
      </section>

      <section className="stats-grid">
        {stats.map((item) => {
          const Icon = item.icon

          return (
            <article
              key={item.title}
              className="metric-card glass-panel"
            >
              <div className="metric-icon">
                <Icon size={20} />
              </div>

              <div className="metric-content">
                <span>{item.title}</span>
                <strong>{item.value}</strong>
                <p>{item.description}</p>
              </div>
            </article>
          )
        })}
      </section>

      <section className="dashboard-grid">
        <article className="content-card glass-panel">
          <div className="card-heading">
            <h3>Що вже можна показувати викладачу</h3>
            <span className="status-pill">
              Demo ready
            </span>
          </div>

          <ul className="feature-list">
            <li>Реєстрація нового користувача</li>
            <li>Вхід у систему</li>
            <li>Вихід із системи</li>
            <li>Відновлення сесії після оновлення сторінки</li>
            <li>Перегляд і редагування профілю</li>
          </ul>
        </article>

        <article className="content-card glass-panel">
          <div className="card-heading">
            <h3>Наступні функціональні модулі</h3>
            <span className="status-pill status-pill-muted">
              In progress
            </span>
          </div>

          <ul className="feature-list">
            <li>Створення навчальних планів</li>
            <li>Події: дедлайни, іспити, контрольні</li>
            <li>Навчальні модулі та завдання</li>
            <li>Статуси виконання та прогрес</li>
            <li>Підсумкова демонстрація всієї системи</li>
          </ul>
        </article>
      </section>
    </div>
  )
}