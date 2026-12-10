import { useEffect, useState } from 'react'
import {
    Share2,
    Search,
    UserPlus,
    Trash2,
    Eye,
    MessageSquare,
    Users,
} from 'lucide-react'

import { useAuth } from '../context/useAuth.js'
import { authApi } from '../api/auth.js'
import { studyPlanApi } from '../api/studyPlan.js'

const ROLE_LABELS = {
    owner: 'Власник розкладу (owner)',
    viewer: 'Спостерігач (viewer)',
    commenter: 'Коментатор (commenter)',
}

export default function SharedAccessPanel() {
    const { token, user } = useAuth()

    const [plans, setPlans] = useState([])
    const [selectedPlanId, setSelectedPlanId] = useState('')
    const [resourceAccessList, setResourceAccessList] = useState([])
    const [mySharedAccess, setMySharedAccess] = useState([])

    const [searchQuery, setSearchQuery] = useState('')
    const [searchResults, setSearchResults] = useState([])
    const [selectedTargetUser, setSelectedTargetUser] = useState(null)
    const [selectedRole, setSelectedRole] = useState('viewer')

    const [loading, setLoading] = useState(true)
    const [searching, setSearching] = useState(false)
    const [submitting, setSubmitting] = useState(false)
    const [message, setMessage] = useState('')
    const [error, setError] = useState('')

    // Завантаження власних навчальних планів та планів, відкритих для мене
    useEffect(() => {
        let active = true

        async function loadInitialData() {
            setLoading(true)
            try {
                const [plansResponse, sharedResponse] = await Promise.all([
                    studyPlanApi.getPlans(token, { limit: 100, offset: 0 }).catch(() => ({ items: [] })),
                    authApi.listMySharedAccess(token),
                ])

                if (!active) return

                const items = plansResponse?.items || []
                setPlans(items)
                setMySharedAccess(sharedResponse || [])

                if (items.length > 0) {
                    setSelectedPlanId((prev) => prev || items[0].id)
                }
            } catch (err) {
                if (active) setError(err.message)
            } finally {
                if (active) setLoading(false)
            }
        }

        loadInitialData()
        return () => {
            active = false
        }
    }, [token])

    // Завантаження списку користувачів, яким надано доступ до вибраного плану
    useEffect(() => {
        if (!selectedPlanId) {
            setResourceAccessList([])
            return
        }

        let active = true

        async function loadResourceAccess() {
            try {
                const list = await authApi.listResourceAccess(token, selectedPlanId)
                if (active) setResourceAccessList(list || [])
            } catch (err) {
                if (active) setError(err.message)
            }
        }

        loadResourceAccess()
        return () => {
            active = false
        }
    }, [token, selectedPlanId])

    async function handleSearchUsers(event) {
        event.preventDefault()
        const trimmed = searchQuery.trim()
        if (trimmed.length < 2) {
            setError('Введіть щонайменше 2 символи для пошуку користувача.')
            return
        }

        setSearching(true)
        setError('')
        setMessage('')
        setSelectedTargetUser(null)

        try {
            const results = await authApi.searchUsers(token, trimmed)
            const filtered = (results || []).filter((item) => item.user_id !== user?.user_id)
            setSearchResults(filtered)
            if (filtered.length === 0) {
                setError('Інших активних користувачів за цим запитом не знайдено.')
            }
        } catch (err) {
            setError(err.message)
        } finally {
            setSearching(false)
        }
    }

    async function handleGrantAccess(event) {
        event.preventDefault()
        if (!selectedPlanId || !selectedTargetUser) {
            setError('Оберіть навчальний план та користувача.')
            return
        }

        setSubmitting(true)
        setError('')
        setMessage('')

        try {
            await authApi.grantResourceAccess(token, {
                resource_id: selectedPlanId,
                resource_type: 'study_plan',
                target_user_id: selectedTargetUser.user_id,
                role_name: selectedRole,
            })

            const updated = await authApi.listResourceAccess(token, selectedPlanId)
            setResourceAccessList(updated || [])
            setSelectedTargetUser(null)
            setSearchQuery('')
            setSearchResults([])
            setMessage(
                `Користувачу ${selectedTargetUser.username} надано роль «${ROLE_LABELS[selectedRole]}».`,
            )
        } catch (err) {
            setError(err.message)
        } finally {
            setSubmitting(false)
        }
    }

    async function handleRoleChange(accessId, newRole) {
        setError('')
        setMessage('')
        try {
            await authApi.updateResourceAccess(token, accessId, newRole)
            const updated = await authApi.listResourceAccess(token, selectedPlanId)
            setResourceAccessList(updated || [])
            setMessage('Рівень доступу успішно оновлено.')
        } catch (err) {
            setError(err.message)
        }
    }

    async function handleRevokeAccess(accessId) {
        setError('')
        setMessage('')
        try {
            await authApi.revokeResourceAccess(token, accessId)
            setResourceAccessList((prev) => prev.filter((item) => item.access_id !== accessId))
            setMySharedAccess((prev) => prev.filter((item) => item.access_id !== accessId))
            setMessage('Доступ успішно скасовано.')
        } catch (err) {
            setError(err.message)
        }
    }

    return (
        <section className="dashboard-grid">
            {/* Ліва картка: надання та керування доступом власника */}
            <article className="content-card glass-panel">
                <div className="card-heading">
                    <div>
                        <h3>
                            <Share2 size={19} style={{ verticalAlign: 'text-bottom', marginRight: '8px' }} />
                            Спільний доступ до навчальних планів
                        </h3>
                        <p className="card-subtitle">
                            Призначення ролей спостерігача або коментатора (Auth Service ACL)
                        </p>
                    </div>
                    <span className="status-pill">Owner ACL</span>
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

                {loading ? (
                    <p className="card-subtitle">Завантаження планів та прав доступу...</p>
                ) : plans.length === 0 ? (
                    <div className="glass-soft" style={{ padding: '14px', borderRadius: '12px' }}>
                        <p style={{ margin: 0 }}>
                            У вас ще немає створених навчальних планів. Створіть план у розділі
                            {' '}
                            <strong>«Навчальні плани»</strong>, щоб поділитися ним з друзями або батьками.
                        </p>
                    </div>
                ) : (
                    <>
                        <div className="form-field" style={{ marginBottom: '14px' }}>
                            <label htmlFor="acl-plan-select">Оберіть ваш навчальний план</label>
                            <select
                                id="acl-plan-select"
                                value={selectedPlanId}
                                onChange={(e) => {
                                    setSelectedPlanId(e.target.value)
                                    setMessage('')
                                    setError('')
                                }}
                            >
                                {plans.map((plan) => (
                                    <option key={plan.id} value={plan.id}>
                                        {plan.title}
                                    </option>
                                ))}
                            </select>
                        </div>

                        {/* Пошук користувача */}
                        <form onSubmit={handleSearchUsers} style={{ display: 'flex', gap: '8px', marginBottom: '12px' }}>
                            <input
                                type="search"
                                value={searchQuery}
                                onChange={(e) => setSearchQuery(e.target.value)}
                                placeholder="Пошук користувача за логіном або email..."
                                aria-label="Пошук користувача"
                                style={{ flex: 1 }}
                            />
                            <button
                                type="submit"
                                className="button button-secondary"
                                disabled={searching}
                            >
                                <Search size={16} />
                                {searching ? 'Пошук...' : 'Знайти'}
                            </button>
                        </form>

                        {/* Результати пошуку та вибір ролі */}
                        {searchResults.length > 0 && (
                            <form
                                onSubmit={handleGrantAccess}
                                className="glass-soft"
                                style={{ padding: '12px', borderRadius: '12px', marginBottom: '16px' }}
                            >
                                <div className="form-field" style={{ marginBottom: '10px' }}>
                                    <label htmlFor="acl-target-user">Оберіть знайденого користувача</label>
                                    <select
                                        id="acl-target-user"
                                        value={selectedTargetUser?.user_id || ''}
                                        onChange={(e) => {
                                            const found = searchResults.find((u) => u.user_id === e.target.value)
                                            setSelectedTargetUser(found || null)
                                        }}
                                        required
                                    >
                                        <option value="">-- Оберіть зі списку --</option>
                                        {searchResults.map((u) => (
                                            <option key={u.user_id} value={u.user_id}>
                                                {u.username} {u.full_name ? `(${u.full_name})` : ''}
                                            </option>
                                        ))}
                                    </select>
                                </div>

                                <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
                                    <select
                                        value={selectedRole}
                                        onChange={(e) => setSelectedRole(e.target.value)}
                                        aria-label="Рівень доступу"
                                        style={{ flex: 1, minWidth: '180px' }}
                                    >
                                        <option value="viewer">Спостерігач (лише перегляд)</option>
                                        <option value="commenter">Коментатор (перегляд + коментарі)</option>
                                    </select>

                                    <button
                                        type="submit"
                                        className="button button-primary"
                                        disabled={submitting || !selectedTargetUser}
                                    >
                                        <UserPlus size={16} />
                                        {submitting ? 'Надання...' : 'Надати доступ'}
                                    </button>
                                </div>
                            </form>
                        )}

                        {/* Список користувачів, які вже мають доступ */}
                        <h4 style={{ margin: '12px 0 8px' }}>Користувачі з доступом до цього плану:</h4>
                        {resourceAccessList.length === 0 ? (
                            <p className="card-subtitle">Поки що доступ відкрито лише вам (власнику).</p>
                        ) : (
                            <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                                {resourceAccessList.map((item) => (
                                    <div
                                        key={item.access_id}
                                        className="glass-soft"
                                        style={{
                                            display: 'flex',
                                            justifyContent: 'space-between',
                                            alignItems: 'center',
                                            gap: '10px',
                                            padding: '10px 12px',
                                            borderRadius: '10px',
                                            flexWrap: 'wrap',
                                        }}
                                    >
                                        <div>
                                            <strong>{item.username}</strong>
                                            {item.full_name && (
                                                <span style={{ opacity: 0.8, marginLeft: '6px' }}>
                                                    ({item.full_name})
                                                </span>
                                            )}
                                        </div>

                                        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                                            <select
                                                value={item.role}
                                                onChange={(e) => handleRoleChange(item.access_id, e.target.value)}
                                                aria-label={`Роль для ${item.username}`}
                                            >
                                                <option value="viewer">Спостерігач</option>
                                                <option value="commenter">Коментатор</option>
                                            </select>

                                            <button
                                                type="button"
                                                className="icon-button icon-button-danger"
                                                title="Скасувати доступ"
                                                onClick={() => handleRevokeAccess(item.access_id)}
                                            >
                                                <Trash2 size={16} />
                                            </button>
                                        </div>
                                    </div>
                                ))}
                            </div>
                        )}
                    </>
                )}
            </article>

            {/* Права картка: плани, до яких поточному користувачу відкрили доступ */}
            <article className="content-card glass-panel">
                <div className="card-heading">
                    <div>
                        <h3>
                            <Users size={19} style={{ verticalAlign: 'text-bottom', marginRight: '8px' }} />
                            Доступні мені плани інших користувачів
                        </h3>
                        <p className="card-subtitle">
                            Розклади, де ви виступаєте як спостерігач або коментатор
                        </p>
                    </div>
                    <span className="status-pill status-pill-muted">
                        {mySharedAccess.length}
                    </span>
                </div>

                {mySharedAccess.length === 0 ? (
                    <p className="card-subtitle">
                        Інші користувачі ще не надавали вам доступ до своїх навчальних планів.
                    </p>
                ) : (
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                        {mySharedAccess.map((item) => (
                            <div
                                key={item.access_id}
                                className="glass-soft"
                                style={{
                                    display: 'flex',
                                    justifyContent: 'space-between',
                                    alignItems: 'center',
                                    gap: '10px',
                                    padding: '12px',
                                    borderRadius: '10px',
                                }}
                            >
                                <div>
                                    <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                                        {item.role === 'commenter' ? (
                                            <MessageSquare size={16} />
                                        ) : (
                                            <Eye size={16} />
                                        )}
                                        <strong>{ROLE_LABELS[item.role] || item.role}</strong>
                                    </div>
                                    <small style={{ display: 'block', opacity: 0.75, marginTop: '4px' }}>
                                        ID плану: {item.resource_id}
                                    </small>
                                </div>

                                <button
                                    type="button"
                                    className="button button-secondary"
                                    onClick={() => handleRevokeAccess(item.access_id)}
                                >
                                    Відмовитися
                                </button>
                            </div>
                        ))}
                    </div>
                )}
            </article>
        </section>
    )
}