import { useState } from 'react'

import {
  UserPlus,
  ArrowRight,
  Eye,
  EyeOff,
} from 'lucide-react'

import {
  Link,
  Navigate,
  useNavigate,
} from 'react-router-dom'

import { useAuth } from '../context/useAuth.js'

export default function RegisterPage() {
  const {
    register,
    isAuthenticated,
    loading,
  } = useAuth()

  const navigate = useNavigate()

  const [form, setForm] = useState({
    username: '',
    email: '',
    password: '',
    confirmPassword: '',
    full_name: '',
    institution_or_group: '',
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

    if (form.password !== form.confirmPassword) {
      setError('Паролі не збігаються.')
      return
    }

    if (!/^[a-zA-Z0-9_.-]+$/.test(form.username.trim())) {
      setError(
        'Логін може містити латинські літери, цифри, крапку, дефіс та підкреслення.',
      )
      return
    }

    setSubmitting(true)

    try {
      await register({
        username: form.username.trim(),
        email: form.email.trim(),
        password: form.password,
        full_name: form.full_name.trim() || null,
        institution_or_group:
          form.institution_or_group.trim() || null,
      })

      navigate('/login', {
        replace: true,
        state: {
          message:
            'Реєстрація успішна. Тепер увійдіть у систему.',
        },
      })
    } catch (error) {
      if (error.status === 409) {
        setError(
          'Користувач із таким логіном або email уже існує.',
        )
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
    <section className="auth-card auth-card-register">
      <div className="auth-card-icon">
        <UserPlus size={26} />
      </div>

      <h2>Створення акаунта</h2>

      <p className="auth-subtitle">
        Розпочніть планувати своє навчання.
      </p>

      {error && (
        <div className="alert alert-error" role="alert">
          {error}
        </div>
      )}

      <form
        className="auth-form register-form"
        onSubmit={handleSubmit}
      >
        <div className="form-field">
          <label htmlFor="username">
            Логін *
          </label>

          <input
            id="username"
            name="username"
            value={form.username}
            onChange={handleChange}
            placeholder="student2026"
            autoComplete="username"
            minLength={3}
            maxLength={50}
            required
          />

          <small>
            Латинські літери, цифри, _, . та -
          </small>
        </div>

        <div className="form-field">
          <label htmlFor="email">
            Електронна пошта *
          </label>

          <input
            id="email"
            name="email"
            type="email"
            value={form.email}
            onChange={handleChange}
            placeholder="student@example.com"
            autoComplete="email"
            required
          />
        </div>

        <div className="form-field">
          <label htmlFor="full_name">
            Повне ім’я
          </label>

          <input
            id="full_name"
            name="full_name"
            value={form.full_name}
            onChange={handleChange}
            placeholder="Ваше ім’я та прізвище"
            autoComplete="name"
            maxLength={150}
          />
        </div>

        <div className="form-field">
          <label htmlFor="institution_or_group">
            Заклад освіти або група
          </label>

          <input
            id="institution_or_group"
            name="institution_or_group"
            autoComplete="off"
            value={form.institution_or_group}
            onChange={handleChange}
            placeholder="Назва закладу або групи"
            maxLength={150}
          />
        </div>

        <div className="form-field">
          <label htmlFor="password">
            Пароль *
          </label>

          <div className="password-field">
            <input
              id="password"
              name="password"
              type={showPassword ? 'text' : 'password'}
              value={form.password}
              onChange={handleChange}
              placeholder="Створіть пароль"
              autoComplete="new-password"
              minLength={6}
              maxLength={128}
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

          <small>
            Мінімум 6 символів за вимогами API.
          </small>
        </div>

        <div className="form-field">
          <label htmlFor="confirmPassword">
            Підтвердження пароля *
          </label>

          <input
            id="confirmPassword"
            name="confirmPassword"
            type={showPassword ? 'text' : 'password'}
            value={form.confirmPassword}
            onChange={handleChange}
            placeholder="Повторіть пароль"
            autoComplete="new-password"
            minLength={6}
            maxLength={128}
            required
          />
        </div>

        <button
          type="submit"
          className="button button-primary button-full"
          disabled={submitting || loading}
        >
          {submitting
            ? 'Створення акаунта...'
            : 'Зареєструватися'}

          <ArrowRight size={18} />
        </button>
      </form>

      <p className="auth-switch">
        Вже маєте акаунт?{' '}
        <Link to="/login">
          Увійти
        </Link>
      </p>
    </section>
  )
}