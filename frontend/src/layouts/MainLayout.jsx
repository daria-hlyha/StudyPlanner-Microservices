import { Outlet } from 'react-router-dom'

import Header from '../components/Header.jsx'
import Sidebar from '../components/Sidebar.jsx'
import '../styles/workspace.css'

export default function MainLayout() {
  return (
    <div className="app-shell">
      <div className="app-orb app-orb-one" />
      <div className="app-orb app-orb-two" />
      <div className="app-orb app-orb-three" />

      <Sidebar />

      <div className="app-main">
        <Header />

        <main className="app-content">
          <Outlet />
        </main>
      </div>
    </div>
  )
}