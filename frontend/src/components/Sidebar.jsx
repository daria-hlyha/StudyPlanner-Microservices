import { NavLink } from 'react-router-dom'

import {
  GraduationCap,
  LayoutDashboard,
  UserCircle2,
  BookOpen,
  ClipboardList,
  CalendarDays,
  CalendarRange,
  ChartNoAxesCombined,
} from 'lucide-react'

import { useAuth } from '../context/useAuth.js'
import LogoutDialog from './LogoutDialog.jsx'


const navigation = [
  {
    to: '/',
    label: 'Огляд',
    icon: LayoutDashboard,
  },
  {
    to: '/subjects',
    label: 'Навчальні дисципліни',
    icon: BookOpen,
  },
  {
    to: '/plans',
    label: 'Навчальні плани',
    icon: ClipboardList,
  },
  {
    to: '/classes',
    label: 'Навчальні заняття',
    icon: CalendarDays,
  },
  {
    to: '/calendar',
    label: 'Календар',
    icon: CalendarRange,
  },
  {
    to: '/progress',
    label: 'Навчальний прогрес',
    icon: ChartNoAxesCombined,
  },
  {
    to: '/profile',
    label: 'Мій профіль',
    icon: UserCircle2,
  },
]



function getDisplayName(user) {
  return user?.profile?.full_name
    || user?.username
    || 'Користувач'
}

function getInitials(user) {
  return getDisplayName(user)
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((item) => item[0]?.toUpperCase() || '')
    .join('') || 'SP'
}

export default function Sidebar() {
  const { user } = useAuth()

  return (
    <aside className="sidebar glass-panel">
      <div className="sidebar-top">

        <div className="sidebar-brand">
          <div className="sidebar-brand-icon">
            <GraduationCap size={23} />
          </div>

          <div>
            <h2>StudyPlanner</h2>
            <p>Навчальний простір</p>
          </div>
        </div>

        <div className="sidebar-user glass-soft">
          <div className="sidebar-user-avatar">
            {getInitials(user)}
          </div>

          <div className="sidebar-user-meta">
            <strong>{getDisplayName(user)}</strong>
            <span>{user?.email}</span>
          </div>
        </div>

        <nav
          className="sidebar-nav"
          aria-label="Основна навігація"
        >
          {navigation.map((item) => {
            const Icon = item.icon

            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === '/'}
                className={({ isActive }) =>
                  isActive
                    ? 'sidebar-link sidebar-link-active'
                    : 'sidebar-link'
                }
              >
                <Icon size={17} />
                <span>{item.label}</span>
              </NavLink>
            )
          })}
        </nav>
      </div>

      <div className="sidebar-bottom">
        <LogoutDialog />
      </div>
    </aside>
  )
}