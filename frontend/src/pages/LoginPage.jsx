import { useState } from 'react'
import {
  ArrowRight,
  Eye,
  EyeOff,
  LogIn,
} from 'lucide-react'

import {
  Link,
  Navigate,
  useLocation,
} from 'react-router-dom'

import { useAuth } from '../context/useAuth.js'

export default function LoginPage() {
  const {
    login,
    isAuthenticated,
    loading,
    authError,
  } = useAuth()

  const location = useLocation()

  const [form, setForm] = useState({
    login: '',
    password: '',
  })

  const [showPassword, setShowPassword] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')

  function handleChange(event) {
    const { name, value } = event.target

    setForm((previous) => ({
      ...previous,
      [name]: value,
    }))

    setError('')
  }

  async function handleSubmit(event) {
    event.preventDefault()

    setError('')
    setSubmitting(true)

    try {
      await login({
        login: form.login.trim(),
        password: form.password,
      })
    } catch (error) {
      if (error.status === 401) {
        setError('Неправильний логін або пароль.')
      } else {
        setError(error.message)
      }
    } finally {
      setSubmitting(false)
    }
  }

  if (isAuthenticated) {
    return <Navigate to="/" replace />
  }

  return (
    <section className="auth-card">
      <div className="auth-card-icon">
        <LogIn size={26} />
      </div>

      <h2>Вхід у систему</h2>

      <p className="auth-subtitle">
        Увійдіть до свого навчального простору.
      </p>

      {location.state?.message && (
        <div className="alert alert-success" role="status">
          {location.state.message}
        </div>
      )}

      {(error || authError) && (
        <div className="alert alert-error" role="alert">
          {error || authError}
        </div>
      )}

      <form
        className="auth-form"
        onSubmit={handleSubmit}
      >
        <div className="form-field">
          <label htmlFor="login">
            Логін або електронна пошта
          </label>

          <input
            id="login"
            name="login"
            value={form.login}
            onChange={handleChange}
            placeholder="Введіть логін або email"
            autoComplete="username"
            required
          />
        </div>

        <div className="form-field">
          <label htmlFor="password">
            Пароль
          </label>

          <div className="password-field">
            <input
              id="password"
              name="password"
              type={showPassword ? 'text' : 'password'}
              value={form.password}
              onChange={handleChange}
              placeholder="Введіть пароль"
              autoComplete="current-password"
              required
            />

            <button
              type="button"
              className="password-toggle"
              aria-label={
                showPassword
                  ? 'Приховати пароль'
                  : 'Показати пароль'
              }
              onClick={() => setShowPassword(!showPassword)}
            >
              {showPassword
                ? <EyeOff size={19} />
                : <Eye size={19} />}
            </button>
          </div>
        </div>

        <button
          type="submit"
          className="button button-primary button-full"
          disabled={submitting || loading}
        >
          {submitting || loading
            ? 'Зачекайте...'
            : 'Увійти'}

          <ArrowRight size={18} />
        </button>
      </form>

      <p className="auth-switch">
        Ще немає акаунта?{' '}
        <Link to="/register">
          Зареєструватися
        </Link>
      </p>
    </section>
  )
}