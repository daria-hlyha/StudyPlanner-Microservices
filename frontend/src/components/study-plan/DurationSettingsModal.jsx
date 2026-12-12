
import { useEffect, useState } from 'react'
import { Save, RotateCcw } from 'lucide-react'

import Modal from '../Modal.jsx'
import { studyPlanApi } from '../../api/studyPlan.js'

// Модальне вікно персональних налаштувань
// тривалості окремої категорії навчальної активності

export default function DurationSettingsModal({
  token,
  activityType,
  onClose,
}) {
  const [items, setItems] = useState([])
  const [originalItems, setOriginalItems] = useState([])

  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)

  const [error, setError] = useState('')
  const [message, setMessage] = useState('')

  const isClassType = activityType === 'class_type'

  // 1. Завантаження налаштувань

  useEffect(() => {
    let active = true

    async function loadSettings() {
      setLoading(true)
      setError('')
      setMessage('')

      try {
        const response =
          await studyPlanApi.getDurationSettings(token)

        if (!active) return

        const categoryItems = response.items.filter(
          (item) => item.activity_type === activityType
        )

        setItems(categoryItems)
        setOriginalItems(categoryItems)

      } catch (requestError) {
        if (active) {
          setError(requestError.message)
        }

      } finally {
        if (active) {
          setLoading(false)
        }
      }
    }

    loadSettings()

    return () => {
      active = false
    }
  }, [token, activityType])

  // 2. Зміна тривалості

  function handleChange(typeCode, value) {
    setItems((previous) =>
      previous.map((item) =>
        item.type_code === typeCode
          ? { ...item, duration_minutes: value }
          : item
      )
    )

    setError('')
    setMessage('')
  }

  // 3. Визначення змінених налаштувань

  const changedItems = items.filter((item) => {
    const original = originalItems.find(
      (value) => value.type_code === item.type_code
    )

    return (
      Number(item.duration_minutes) !==
      original?.duration_minutes
    )
  })

  const hasCustomSettings = originalItems.some(
    (item) => item.is_custom
  )

  // 4. Збереження налаштувань

  async function handleSave(event) {
    event.preventDefault()

    setError('')
    setMessage('')

    if (changedItems.length === 0) return

    const invalidItem = items.some((item) => {
      const duration = Number(item.duration_minutes)

      return (
        !Number.isInteger(duration) ||
        duration < 1 ||
        duration > 1440
      )
    })

    if (invalidItem) {
      setError(
        'Тривалість повинна бути цілим числом від 1 до 1440 хвилин.'
      )
      return
    }

    const data = {
      items: changedItems.map((item) => ({
        activity_type: activityType,
        type_code: item.type_code,
        duration_minutes: Number(item.duration_minutes),
      })),
    }

    setSaving(true)

    try {
      const response =
        await studyPlanApi.updateDurationSettings(
          token,
          data
        )

      const categoryItems = response.items.filter(
        (item) => item.activity_type === activityType
      )

      setItems(categoryItems)
      setOriginalItems(categoryItems)

      setMessage('Налаштування успішно збережено.')

    } catch (requestError) {
      setError(requestError.message)

    } finally {
      setSaving(false)
    }
  }

  // 5. Відновлення налаштувань окремої категорії

  async function handleReset() {
    setError('')
    setMessage('')
    setSaving(true)

    try {
      const response =
        await studyPlanApi.resetDurationSettings(
          token,
          activityType
        )

      const categoryItems = response.items.filter(
        (item) => item.activity_type === activityType
      )

      setItems(categoryItems)
      setOriginalItems(categoryItems)

      setMessage('Стандартні налаштування відновлено.')

    } catch (requestError) {
      setError(requestError.message)

    } finally {
      setSaving(false)
    }
  }

  // 6. Інтерфейс модального вікна

  return (
    <Modal
      open={true}
      title={
        isClassType
          ? 'Налаштування тривалості занять'
          : 'Налаштування тривалості сесій'
      }
      description={
        isClassType
          ? 'Встановіть бажану тривалість навчальних занять у хвилинах.'
          : 'Встановіть бажану тривалість навчальних сесій у хвилинах. Налаштування застосовуються до всіх ваших навчальних планів.'
      }
      onClose={onClose}
      busy={saving}
      wide
    >
      {error && (
        <div className="alert alert-error" role="alert">
          {error}
        </div>
      )}

      {message && (
        <div className="alert alert-success" role="status">
          {message}
        </div>
      )}

      {loading ? (
        <p>Завантаження налаштувань...</p>
      ) : (
        <form
          className="resource-form"
          onSubmit={handleSave}
        >
          <div className="resource-form-grid">

            {items.map((item) => (
              <label
                className="form-field"
                key={`${item.activity_type}-${item.type_code}`}
              >
                <span>{item.label}</span>

                <div className="duration-input-wrapper">

                  <input
                    type="number"
                    min={1}
                    max={1440}
                    step={1}
                    required
                    value={item.duration_minutes}
                    disabled={saving}
                    onChange={(event) =>
                      handleChange(
                        item.type_code,
                        event.target.value
                      )
                    }
                  />

                  <span className="duration-input-unit">
                    хв
                  </span>

                </div>

                <small>
                  Стандартна тривалість:
                  {' '}
                  {item.default_duration_minutes} хв
                </small>

                {Number(item.duration_minutes) !==
                  item.default_duration_minutes && (
                    <small className="duration-custom-label">
                      Персональна тривалість
                    </small>
                  )}

              </label>
            ))}

          </div>

          <div className="modal-actions">

            <button
              type="button"
              className="button button-secondary"
              onClick={handleReset}
              disabled={
                saving ||
                (!hasCustomSettings &&
                  changedItems.length === 0)
              }
            >
              <RotateCcw size={17} />
              Відновити стандартні
            </button>

            <button
              type="submit"
              className="button button-primary"
              disabled={
                saving || changedItems.length === 0
              }
            >
              <Save size={17} />

              {saving
                ? 'Зачекайте...'
                : 'Зберегти налаштування'}
            </button>

          </div>
        </form>
      )}
    </Modal>
  )
}
