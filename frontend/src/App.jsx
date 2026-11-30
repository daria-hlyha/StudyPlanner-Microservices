import {
  Routes,
  Route,
  Navigate,
} from 'react-router-dom'

import ProtectedRoute from './components/ProtectedRoute.jsx'

import AuthLayout from './layouts/AuthLayout.jsx'
import MainLayout from './layouts/MainLayout.jsx'

import LoginPage from './pages/LoginPage.jsx'
import RegisterPage from './pages/RegisterPage.jsx'
import DashboardPage from './pages/DashboardPage.jsx'
import ProfilePage from './pages/ProfilePage.jsx'
import SubjectsPage from './pages/SubjectsPage.jsx'
import PlansPage from './pages/PlansPage.jsx'
import PlanDetailsPage from './pages/PlanDetailsPage.jsx'
import ClassesPage from './pages/ClassesPage.jsx'
import CalendarPage from './pages/CalendarPage.jsx'
import ProgressPage from './pages/ProgressPage.jsx'


export default function App() {
  return (
    <Routes>

      <Route element={<AuthLayout />}>

        <Route
          path="/login"
          element={<LoginPage />}
        />

        <Route
          path="/register"
          element={<RegisterPage />}
        />

      </Route>

      <Route element={<ProtectedRoute />}>

        <Route element={<MainLayout />}>

          <Route
            path="/"
            element={<DashboardPage />}
          />

          <Route
            path="/profile"
            element={<ProfilePage />}
          />

          <Route
            path="/subjects"
            element={<SubjectsPage />}
          />

          <Route
            path="/plans"
            element={<PlansPage />}
          />

          <Route
            path="/plans/:planId"
            element={<PlanDetailsPage />}
          />

          <Route
            path="/classes"
            element={<ClassesPage />}
          />

          <Route
            path="/calendar"
            element={<CalendarPage />}
          />

          <Route
            path="/progress"
            element={<ProgressPage />}
          />

        </Route>

      </Route>

      <Route
        path="*"
        element={<Navigate to="/" replace />}
      />

    </Routes>
  )
}