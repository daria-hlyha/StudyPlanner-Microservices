import {
  CalendarDays,
  Clock,
  BookOpen,
  UserRound,
  MapPin,
  Video,
  ClipboardList,
  FileText,
  Layers,
  Link2,
  Pencil,
  Trash2,
} from 'lucide-react'

import Modal from '../Modal.jsx'

const TIMEZONE = 'Europe/Kyiv'

const CATEGORY_LABELS = {
  class: 'Навчальне заняття',
  session: 'Навчальна сесія',
  event: 'Важлива подія',
}

function formatDate(value) {
  if (!value) return ''

  return new Date(
    `${value}T12:00:00`
  ).toLocaleDateString('uk-UA', {
    weekday: 'long',
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  })
}

function formatTime(value) {
  if (!value) return ''

  return new Date(value).toLocaleTimeString('uk-UA', {
    timeZone: TIMEZONE,
    hour: '2-digit',
    minute: '2-digit',
  })
}


// Отримання календарної дати за київським часом

function getDateKey(value) {
  if (!value) return ''

  const date = new Date(value)

  if (Number.isNaN(date.getTime())) {
    return ''
  }

  const parts = new Intl.DateTimeFormat('en-CA', {
    timeZone: TIMEZONE,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).formatToParts(date)

  const get = (type) =>
    parts.find((part) => part.type === type)?.value

  return `${get('year')}-${get('month')}-${get('day')}`
}


function safeUrl(value) {
  try {
    const url = new URL(value)

    return ['http:', 'https:'].includes(url.protocol)
      ? url.href
      : null
  } catch {
    return null
  }
}

function DetailRow({ icon: Icon, label, value }) {
  if (
    value === null ||
    value === undefined ||
    value === ''
  ) {
    return null
  }

  return (
    <div className="calendar-detail-row">

      <div className="calendar-detail-icon">
        <Icon size={18} />
      </div>

      <div>
        <span>{label}</span>
        <strong>{value}</strong>
      </div>

    </div>
  )
}

export default function CalendarDetails({
  item,
  plans = [],
  dictionaries = {},
  onClose,
  onSelectItem,
  onEdit,
  onDelete,
  busy = false,
  error = '',
}) {
  const details = item?.details ?? {}

  const plan = plans.find(
    (record) => record.id === item?.plan_id
  )

  const educationFormat =
    dictionaries.education_format?.find(
      (record) =>
        record.code === details.education_format
    )?.label ??
    details.education_format

  const meetingUrl = safeUrl(
    details.meeting_url ?? details.event_url
  )

const startDate = getDateKey(item?.start_at)
const endDate = getDateKey(item?.end_at)

const endsOnAnotherDay =
  Boolean(startDate && endDate) &&
  startDate !== endDate

  const timeLabel = item?.all_day
    ? 'Увесь день'
    : [
        formatTime(item?.start_at),
        formatTime(item?.end_at),
      ].filter(Boolean).join(' — ')

  return (
    <Modal
      open={Boolean(item)}
      title={
        CATEGORY_LABELS[item?.item_type] ??
        'Навчальний запис'
      }
      description="Детальна інформація про вибраний запис"
      onClose={onClose}
      busy={busy}
      wide
    >

      {item && (
        <div className="calendar-details">

          {/* Назва та категорія */}

          <div
            className={
              `calendar-detail-hero calendar-type-${item.item_type}`
            }
          >

            <span className="calendar-detail-type">
              {item.type_label}
            </span>

            <h3>{item.title}</h3>

          </div>

          {/* Основна інформація */}

          <div className="calendar-detail-grid">

            <DetailRow
              icon={CalendarDays}
              label="Дата"
              value={formatDate(item.date)}
            />

            <DetailRow
              icon={Clock}
              label="Час"
              value={timeLabel}
            />

            {endsOnAnotherDay && !item.all_day && (
              <DetailRow
                icon={CalendarDays}
                label="Дата завершення"
                value={formatDate(endDate)}
              />
            )}

            <DetailRow
              icon={Clock}
              label="Тривалість"
              value={
                item.duration_minutes != null
                  ? `${item.duration_minutes} хв`
                  : null
              }
            />

            <DetailRow
              icon={BookOpen}
              label="Навчальна дисципліна"
              value={item.subject_name}
            />

            <DetailRow
              icon={ClipboardList}
              label="Навчальний план"
              value={plan?.title}
            />

            <DetailRow
              icon={Layers}
              label="Навчальний модуль"
              value={details.module_title}
            />

            <DetailRow
              icon={FileText}
              label="Навчальне завдання"
              value={details.task_title}
            />

            <DetailRow
              icon={UserRound}
              label="Викладач"
              value={details.teacher}
            />

            <DetailRow
              icon={MapPin}
              label="Аудиторія"
              value={details.classroom}
            />

            <DetailRow
              icon={Video}
              label="Формат навчання"
              value={educationFormat}
            />

          </div>

          {/* Примітки */}

          {item.description && (
            <div className="calendar-detail-section">
              <h4>Опис та примітки</h4>
              <p>{item.description}</p>
            </div>
          )}

          {/* Посилання */}

          {meetingUrl && (
            <a
              href={meetingUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="button button-primary"
            >
              <Link2 size={17} />

              {item.item_type === 'class'
                ? 'Перейти до заняття'
                : 'Відкрити посилання'}
            </a>
          )}

          {/* Пов’язані важливі події */}

          {item.related_events?.length > 0 && (

            <div className="calendar-detail-section">

              <h4>Пов’язані важливі події</h4>

              <div className="calendar-related-list">

                {item.related_events.map((event) => (

                  <button
                    key={event.id}
                    type="button"
                    className="calendar-related-event"
                    disabled={busy}
                    onClick={() => onSelectItem(event)}
                  >

                    <CalendarDays size={18} />

                    <div>

                      <span>{event.type_label}</span>

                      <strong>{event.title}</strong>

                      <small>
                        {formatDate(event.date)}

                        {event.start_at
                          ? ` · ${formatTime(event.start_at)}`
                          : ''}
                      </small>

                    </div>

                  </button>

                ))}

              </div>

            </div>

          )}

          {error && <div className="alert alert-error" role="alert">{error}</div>}

          {item.task_id && (
            <div className="calendar-detail-section">
              <h4>Пов’язане навчальне завдання</h4>
              <div className="modal-actions">
                <button type="button" className="button button-secondary" disabled={busy} onClick={() => onEdit('task', item.task_id)}><Pencil size={16} /> Редагувати завдання</button>
                <button type="button" className="button button-danger" disabled={busy} onClick={() => onDelete('task', item.task_id, details.task_title || 'Пов’язане завдання')}><Trash2 size={16} /> Видалити завдання</button>
              </div>
            </div>
          )}

          <div className="modal-actions">
            <button type="button" className="button button-danger" disabled={busy} onClick={() => onDelete(item.item_type, item.id, item.title)}><Trash2 size={16} /> Видалити</button>
            <button type="button" className="button button-primary" disabled={busy} onClick={() => onEdit(item.item_type, item.id)}><Pencil size={16} /> {busy ? 'Завантаження...' : 'Редагувати'}</button>

            <button
              type="button"
              className="button button-secondary"
              onClick={onClose}
              disabled={busy}
            >
              Закрити
            </button>

          </div>

        </div>
      )}

    </Modal>
  )
}