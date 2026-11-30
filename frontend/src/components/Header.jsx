import { Link, useLocation } from 'react-router-dom'
import { ChevronRight, ShieldCheck } from 'lucide-react'

import { useAuth } from '../context/useAuth.js'

const PAGE_META = {
  '/': {
    title: 'Огляд навчального простору',
    subtitle:
      'Керуйте навчанням, завданнями та особистими налаштуваннями.',
    breadcrumb: 'Огляд',
  },
  '/profile': {
    title: 'Мій профіль',
    subtitle: 'Керуйте особистими даними та налаштуваннями профілю.',
    breadcrumb: 'Профіль',
  },
}

function getDisplayName(user) {
  return user?.profile?.full_name || user?.username || 'Користувач'
}

export default function Header() {
  const location = useLocation()
  const { user } = useAuth()

  const meta = PAGE_META[location.pathname] || PAGE_META['/']

  return (
    <header className="topbar glass-panel">
      <div className="topbar-copy">
        <div className="topbar-breadcrumbs">
          <span>StudyPlanner</span>
          <ChevronRight size={14} />
          <span>{meta.breadcrumb}</span>
        </div>

        <h1>{meta.title}</h1>
        <p>{meta.subtitle}</p>
      </div>

      <div className="topbar-actions">
        <div className="topbar-chip glass-soft">
          <ShieldCheck size={16} />
          <span>Сесія активна</span>
        </div>

        <Link
          to="/profile"
          className="topbar-profile glass-soft"
        >
          <div className="topbar-profile-avatar">
            {(getDisplayName(user)[0] || 'S').toUpperCase()}
          </div>

          <div className="topbar-profile-meta">
            <strong>{getDisplayName(user)}</strong>
            <span>Відкрити профіль</span>
          </div>
        </Link>
      </div>
    </header>
  )
}