import { Navigate, Outlet } from 'react-router-dom'
import { useAuth } from '../context/useAuth.js'

export default function ProtectedRoute() {
  const {
    isAuthenticated,
    loading,
    authError,
  } = useAuth()

  if (loading) {
    return (
      <div className="system-state">
        <div className="loading-spinner" />
        <h2>Завантаження StudyPlanner</h2>
        <p>Перевіряємо вашу сесію...</p>
      </div>
    )
  }

  if (authError) {
    return (
      <div className="system-state">
        <h2>Сервіс тимчасово недоступний</h2>
        <p>{authError}</p>

        <button
          className="button button-primary"
          onClick={() => window.location.reload()}
        >
          Повторити спробу
        </button>
      </div>
    )
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />
  }

  return <Outlet />
}