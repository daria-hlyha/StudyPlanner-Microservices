import { useState } from 'react'
import SharedAccessPanel from '../components/SharedAccessPanel.jsx'


import {
  BadgeCheck,
  Image as ImageIcon,
  Save,
  UserRound,
  ShieldCheck,
  LockKeyhole,
} from 'lucide-react'

import '../styles/final-layout.css'

import { useAuth } from '../context/useAuth.js'

function buildForm(user) {
  return {
    full_name: user?.profile?.full_name || '',
    institution_or_group:
      user?.profile?.institution_or_group || '',
    avatar_url: user?.profile?.avatar_url || '',
    bio: user?.profile?.bio || '',
  }
}

function getDisplayName(user) {
  return user?.profile?.full_name || user?.username || 'Користувач'
}

function getInitials(user) {
  const source = getDisplayName(user).trim()

  if (!source) {
    return 'SP'
  }

  const parts = source.split(/\s+/).slice(0, 2)

  return parts.map((item) => item[0]?.toUpperCase() || '').join('')
}

export default function ProfilePage() {
  const { user, updateProfile } = useAuth()

  const [form, setForm] = useState(() => buildForm(user))
  const [submitting, setSubmitting] = useState(false)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')

  const savedForm = buildForm(user)

  const hasChanges = Object.keys(savedForm).some(
    (key) => form[key] !== savedForm[key],
  )

  function handleChange(event) {
    const { name, value } = event.target

    setForm((previous) => ({
      ...previous,
      [name]: value,
    }))

    setMessage('')
    setError('')
  }

  function resetForm() {
    setForm(buildForm(user))
    setMessage('')
    setError('')
  }

  async function handleSubmit(event) {
    event.preventDefault()

    setSubmitting(true)
    setMessage('')
    setError('')

    try {
      const updatedUser = await updateProfile({
        full_name: form.full_name.trim() || null,
        institution_or_group:
          form.institution_or_group.trim() || null,
        avatar_url: form.avatar_url.trim() || null,
        bio: form.bio.trim() || null,
      })

      setForm(buildForm(updatedUser))
      setMessage('Профіль успішно оновлено.')
    } catch (error) {
      setError(error.message)
    } finally {
      setSubmitting(false)
    }
  }
  return (
    <div className="page-stack">
      <section className="profile-grid profile-grid-final">
        <aside className="profile-summary glass-panel">
          <div className="profile-summary-top">
            {form.avatar_url ? (
              <img
                className="profile-avatar-image"
                src={form.avatar_url}
                alt="Аватар користувача"
              />
            ) : (
              <div className="profile-avatar-fallback">
                {getInitials(user)}
              </div>
            )}

            <div className="profile-summary-copy">
              <h2>{getDisplayName(user)}</h2>
              <p>{user?.email}</p>
            </div>
          </div>

          <div className="profile-summary-items">
            <div className="summary-item glass-soft">
              <UserRound size={18} />
              <div>
                <span>Ім’я користувача</span>
                <strong>{user?.username}</strong>
              </div>
            </div>

            <div className="summary-item glass-soft">
              <BadgeCheck size={18} />
              <div>
                <span>Ролі</span>
                <strong>
                  {user?.roles?.length
                    ? user.roles.map((role) => ({ owner: 'Власник', observer: 'Спостерігач', commenter: 'Коментатор' })[role] || role).join(', ')
                    : 'Без ролей'}
                </strong>
              </div>
            </div>

            <div className="summary-item glass-soft">
              <ImageIcon size={18} />
              <div>
                <span>Група / заклад</span>
                <strong>
                  {user?.profile?.institution_or_group || 'Не вказано'}
                </strong>
              </div>
            </div>
          </div>
        </aside>

        <form
          className="profile-form glass-panel"
          onSubmit={handleSubmit}
        >
          <div className="card-heading">
            <div>
              <h3>Редагування профілю</h3>
            </div>
          </div>

          {message && (
            <div className="alert alert-success" role="status">
              {message}
            </div>
          )}

          {error && (
            <div className="alert alert-error" role="alert">
              {error}
            </div>
          )}

        <div className="profile-section-heading">
  <ShieldCheck size={19} />

  <h4>Обліковий запис</h4>
          </div>

          <div className="field-grid account-fields">
            <div className="form-field">
              <label htmlFor="account_username">
                Логін
              </label>

              <div className="readonly-field">
                <input
                  id="account_username"
                  name="account_username"
                  type="text"
                  value={user?.username || ''}
                  autoComplete="username"
                  readOnly
                />

                <LockKeyhole size={15} />
              </div>
            </div>

            <div className="form-field">
              <label htmlFor="account_email">
                Електронна пошта
              </label>

              <div className="readonly-field">
                <input
                  id="account_email"
                  name="account_email"
                  type="email"
                  value={user?.email || ''}
                  autoComplete="email"
                  readOnly
                />

                <LockKeyhole size={15} />
              </div>
            </div>
          </div>

          <p className="account-hint">
            Логін та електронна пошта використовуються
            для входу в систему.
          </p>

          <div className="profile-section-divider" />

<div className="profile-section-heading">
  <UserRound size={18} />

            <h4>Особиста інформація</h4>
          </div>

          <div className="profile-personal-grid">

            <div className="form-field">
              <label htmlFor="full_name">
                Повне ім’я
              </label>

              <input
                id="full_name"
                name="full_name"
                type="text"
                autoComplete="name"
                value={form.full_name}
                onChange={handleChange}
                placeholder="Ім’я та прізвище"
                maxLength={150}
                disabled={submitting}
              />
            </div>

            <div className="form-field">
              <label htmlFor="institution_or_group">
                Заклад освіти або група
              </label>

              <input
                id="institution_or_group"
                name="institution_or_group"
                type="text"
                autoComplete="organization"
                value={form.institution_or_group}
                onChange={handleChange}
                placeholder="Назва університету або групи"
                maxLength={150}
                disabled={submitting}
              />
            </div>

            <div className="form-field profile-field-wide">
              <label htmlFor="avatar_url">
                Посилання на аватар
              </label>

              <input
                id="avatar_url"
                name="avatar_url"
                type="url"
                autoComplete="off"
                value={form.avatar_url}
                onChange={handleChange}
                placeholder="https://example.com/avatar.jpg"
                maxLength={500}
                disabled={submitting}
              />

              <small>
                Необов’язкове поле. Посилання на зображення профілю.
              </small>
            </div>

            <div className="form-field profile-field-wide">
              <div className="profile-label-row">
                <label htmlFor="bio">
                  Про себе
                </label>

                <span className="character-counter">
                  {form.bio.length} / 1000
                </span>
              </div>

              <textarea
                id="bio"
                name="bio"
                value={form.bio}
                onChange={handleChange}
                placeholder="Коротка інформація про себе"
                rows={3}
                maxLength={1000}
                disabled={submitting}
              />
            </div>

          </div>
          <div className="form-actions">
            {hasChanges && (
              <span className="unsaved-notice">
                Є незбережені зміни
              </span>
            )}

            <button
              type="button"
              className="button button-secondary"
              onClick={resetForm}
              disabled={submitting || !hasChanges}
            >
              Скасувати
            </button>

            <button
              type="submit"
              className="button button-primary"
              disabled={submitting || !hasChanges}
            >
              <Save size={17} />

              {submitting
                ? 'Збереження...'
                : 'Зберегти зміни'}
            </button>
          </div>
        </form>
          </section>   
        <SharedAccessPanel />
    </div >
  )
}
