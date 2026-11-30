import {
  GraduationCap,
  CalendarDays,
  ClipboardList,
  TrendingUp,
} from 'lucide-react'

import { Outlet } from 'react-router-dom'
import '../styles/auth.css'

const CURRENT_YEAR = new Date().getFullYear()

export default function AuthLayout() {
  return (
    <div className="auth-layout">
      <aside className="auth-sidebar">
        <div className="auth-brand">
          <div className="auth-brand-icon">
            <GraduationCap size={30} />
          </div>

          <span>StudyPlanner</span>
        </div>

        <div className="auth-intro">
          <div className="auth-eyebrow">
            ВАШ НАВЧАЛЬНИЙ ПРОСТІР
          </div>

          <h1>
            Навчання.<br />
            Планування.<br />
            <span>Досягнення.</span>
          </h1>

          <p>
            Організовуйте навчання, контролюйте
            дедлайни та досягайте поставлених цілей.
          </p>

          <div className="auth-features">
            <div className="auth-feature">
              <CalendarDays size={22} />
              <span>Планування навчальних сесій</span>
            </div>

            <div className="auth-feature">
              <ClipboardList size={22} />
              <span>Управління завданнями та подіями</span>
            </div>

            <div className="auth-feature">
              <TrendingUp size={22} />
              <span>Відстеження навчального прогресу</span>
            </div>
          </div>
        </div>

        <footer className="auth-footer">
        © {CURRENT_YEAR} StudyPlanner
        </footer>
      </aside>

      <main className="auth-content">
        <Outlet />
      </main>
    </div>
  )
}