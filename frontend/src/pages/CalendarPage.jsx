import { useEffect, useState } from 'react'

import {
  CalendarDays,
  ChevronLeft,
  ChevronRight,
  Search,
  RotateCcw,
  Clock,
} from 'lucide-react'

import { useAuth } from '../context/useAuth.js'
import { studyPlanApi } from '../api/studyPlan.js'
import { useDebounce } from '../hooks/useDebounce.js'

import usePersistentState from
  '../hooks/usePersistentState.js'

import CalendarDetails from
  '../components/study-plan/CalendarDetails.jsx'

import Modal from '../components/Modal.jsx'
import ConfirmDialog from '../components/ConfirmDialog.jsx'
import CalendarRecordEditor from '../components/study-plan/CalendarRecordEditor.jsx'
import { calendarResources } from '../components/study-plan/calendarResources.js'

import '../styles/calendar.css'

const TIMEZONE = 'Europe/Kyiv'

const WEEKDAYS = [
  'Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Нд',
]

const CATEGORIES = [
  { code: 'class', label: 'Заняття' },
  { code: 'session', label: 'Навчальні сесії' },
  { code: 'event', label: 'Важливі події' },
]

const VIEWS = [
  { code: 'month', label: 'Місяць' },
  { code: 'week', label: 'Тиждень' },
  { code: 'day', label: 'День' },
]

const EMPTY_FILTERS = {
  subject_id: '',
  plan_id: '',
  search: '',
  types: ['class', 'session', 'event'],
}

// Робота з календарними датами

function todayKey() {
  const parts = new Intl.DateTimeFormat('en-CA', {
    timeZone: TIMEZONE,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).formatToParts(new Date())

  const get = (type) =>
    parts.find((part) => part.type === type)?.value

  return `${get('year')}-${get('month')}-${get('day')}`
}

function parseDate(value) {
  return new Date(`${value}T12:00:00Z`)
}

function dateKey(date) {
  return date.toISOString().slice(0, 10)
}

function addDays(value, count) {
  const date = parseDate(value)

  date.setUTCDate(
    date.getUTCDate() + count
  )

  return dateKey(date)
}

function weekStart(value) {
  const date = parseDate(value)

  const weekday =
    (date.getUTCDay() + 6) % 7

  return addDays(value, -weekday)
}

function getPeriod(anchor, view) {
  if (view === 'day') {
    return {
      start: anchor,
      end: addDays(anchor, 1),
    }
  }

  if (view === 'week') {
    const start = weekStart(anchor)

    return {
      start,
      end: addDays(start, 7),
    }
  }

  const date = parseDate(anchor)

  const year = date.getUTCFullYear()
  const month = date.getUTCMonth()

  const first = dateKey(
    new Date(Date.UTC(year, month, 1))
  )

  const last = dateKey(
    new Date(Date.UTC(year, month + 1, 0))
  )

  return {
    start: weekStart(first),
    end: addDays(weekStart(last), 7),
  }
}

// Перетворення київської півночі на UTC

function kyivMidnight(value) {
  const base = Date.parse(`${value}T00:00:00Z`)

  const formatter = new Intl.DateTimeFormat(
    'en-GB',
    {
      timeZone: TIMEZONE,
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
      hourCycle: 'h23',
    }
  )

  let timestamp = base

  for (let index = 0; index < 3; index += 1) {
    const parts = formatter.formatToParts(
      new Date(timestamp)
    )

    const get = (type) =>
      Number(
        parts.find(
          (part) => part.type === type
        )?.value
      )

    const localTimestamp = Date.UTC(
      get('year'),
      get('month') - 1,
      get('day'),
      get('hour'),
      get('minute'),
      get('second')
    )

    timestamp += base - localTimestamp
  }

  return new Date(timestamp).toISOString()
}

function formatDate(value, options = {}) {
  return parseDate(value).toLocaleDateString(
    'uk-UA',
    {
      timeZone: 'UTC',
      ...options,
    }
  )
}

function formatTime(value) {
  if (!value) return ''

  return new Date(value).toLocaleTimeString(
    'uk-UA',
    {
      timeZone: TIMEZONE,
      hour: '2-digit',
      minute: '2-digit',
    }
  )
}

function periodTitle(anchor, view) {
  if (view === 'month') {
    return formatDate(anchor, {
      month: 'long',
      year: 'numeric',
    })
  }

  if (view === 'day') {
    return formatDate(anchor, {
      day: 'numeric',
      month: 'long',
      year: 'numeric',
    })
  }

  const first = weekStart(anchor)
  const last = addDays(first, 6)

  return [
    formatDate(first, {
      day: 'numeric',
      month: 'long',
    }),
    formatDate(last, {
      day: 'numeric',
      month: 'long',
      year: 'numeric',
    }),
  ].join(' — ')
}

// Завантаження ресурсів із пагінацією

async function loadAll(loader, token) {
  const items = []
  let offset = 0

  while (true) {
    const response = await loader(token, {
      limit: 100,
      offset,
    })

    items.push(...response.items)
    offset += response.items.length

    if (
      response.items.length === 0 ||
      offset >= response.total
    ) {
      return items
    }
  }
}

function CalendarEntry({
  item,
  onClick,
  compact = false,
}) {
  return (
    <button
      type="button"
      className={
        `calendar-entry calendar-type-${item.item_type}` +
        (compact ? ' calendar-entry-compact' : '')
      }
      onClick={() => onClick(item)}
      title={`${item.type_label}: ${item.title}`}
    >

      <span className="calendar-entry-time">

        {item.all_day
          ? 'Увесь день'
          : formatTime(item.start_at)}

      </span>

      <strong>{item.title}</strong>

      {!compact && (
        <span className="calendar-entry-label">
          {item.type_label}
        </span>
      )}

      {item.related_events?.length > 0 && (
        <small className="calendar-entry-related">
          Пов’язані події: {item.related_events.length}
        </small>
      )}

    </button>
  )
}

export default function CalendarPage() {
  const { user } = useAuth()

  return (
    <CalendarContent key={user.user_id} />
  )
}

function CalendarContent() {
  const { token, user } = useAuth()

  const storageKey =
    `studyplanner:${user.user_id}:calendar`

  const [savedView, setView] =
    usePersistentState(
      `${storageKey}:view`,
      'month'
    )

  const view = VIEWS.some(
    (item) => item.code === savedView
  ) ? savedView : 'month'

  const [filters, setFilters] = useState({
    ...EMPTY_FILTERS,
  })

  const debouncedSearch = useDebounce(filters.search, 300)
  const search = filters.search === '' ? '' : debouncedSearch.trim()
  const { types, subject_id: subjectId, plan_id: planId } = filters

  const [anchor, setAnchor] = useState(todayKey)

  const [items, setItems] = useState([])
  const [subjects, setSubjects] = useState([])
  const [plans, setPlans] = useState([])
  const [dictionaries, setDictionaries] = useState({})

  const [loading, setLoading] = useState(true)
  const [hasLoaded, setHasLoaded] = useState(false)
  const [error, setError] = useState('')
  const [revision, setRevision] = useState(0)
  const [editor, setEditor] = useState(null)
  const [deletingRecord, setDeletingRecord] = useState(null)
  const [actionBusy, setActionBusy] = useState(false)
  const [actionError, setActionError] = useState('')
  const [deleteError, setDeleteError] = useState('')

  const [metadataError, setMetadataError] =
    useState('')

  const [selectedItem, setSelectedItem] =
    useState(null)

  const [overflowDay, setOverflowDay] =
    useState(null)

  const period = getPeriod(anchor, view)

  const dateFrom = period.start
  const dateTo = period.end

  // Завантаження дисциплін та планів

  useEffect(() => {
    let active = true

    async function loadMetadata() {
      try {
        const [
          allSubjects,
          allPlans,
          allDictionaries,
        ] = await Promise.all([
          loadAll(studyPlanApi.getSubjects, token),
          loadAll(studyPlanApi.getPlans, token),
          studyPlanApi.getDictionaries(),
        ])

        if (!active) return

        setSubjects(allSubjects)
        setPlans(allPlans)
        setDictionaries(allDictionaries)
        setMetadataError('')

      } catch (requestError) {
        if (active) {
          setMetadataError(requestError.message)
        }
      }
    }

    loadMetadata()

    return () => {
      active = false
    }
  }, [token, revision])

  // Завантаження календаря

  useEffect(() => {
    let active = true

    async function loadCalendar() {
      setLoading(true)
      setError('')

      try {
        if (types.length === 0) {
          if (active) setItems([])
          return
        }

        const response =
          await studyPlanApi.getCalendar(token, {
            date_from: kyivMidnight(dateFrom),
            date_to: kyivMidnight(dateTo),
            timezone: TIMEZONE,

            item_type: types,

            subject_id:
              subjectId || undefined,

            plan_id:
              planId || undefined,

            search:
              search || undefined,
          })

        if (!active) return

        setItems(response.items)

      } catch (requestError) {
        if (active) {
          setItems([])
          setError(requestError.message)
        }
      } finally {
        if (active) {
          setLoading(false)
          setHasLoaded(true)
        }
      }
    }

    loadCalendar()

    return () => {
      active = false
    }
  }, [
    token,
    dateFrom,
    dateTo,
    types,
    subjectId,
    planId,
    search,
    revision,
  ])

  // Перехід між періодами

  function movePeriod(direction) {
    setOverflowDay(null)

    if (view === 'month') {
      const date = parseDate(anchor)

      date.setUTCDate(1)

      date.setUTCMonth(
        date.getUTCMonth() + direction
      )

      setAnchor(dateKey(date))
      return
    }

    setAnchor(
      addDays(
        anchor,
        direction * (view === 'week' ? 7 : 1)
      )
    )
  }

  function changeFilter(name, value) {
    setOverflowDay(null)

    setFilters((previous) => ({
      ...previous,
      [name]: value,
    }))
  }

  function toggleCategory(code) {
    setOverflowDay(null)

    setFilters((previous) => ({
      ...previous,

      types: previous.types.includes(code)
        ? previous.types.filter(
            (item) => item !== code
          )
        : [...previous.types, code],
    }))
  }

  function resetFilters() {
    setOverflowDay(null)
    setFilters({ ...EMPTY_FILTERS })
  }


  async function openEditor(kind, id) {
    if (actionBusy || !calendarResources[kind]) return

    setActionBusy(true)
    setActionError('')

    try {
      const record =
        await calendarResources[kind].get(token, id)

      let durationSettings = []

      if (kind === 'class' || kind === 'session') {
        const response =
          await studyPlanApi.getDurationSettings(token)

        durationSettings = response.items
      }

      setEditor({
        kind,
        record,
        durationSettings,
      })

    } catch (requestError) {
      setActionError(requestError.message)

    } finally {
      setActionBusy(false)
    }
  }


  function openDelete(kind, id, title) {
    if (!calendarResources[kind]) return
    setDeleteError('')
    setDeletingRecord({ kind, id, title })
  }

  function recordChanged() {
    setEditor(null)
    setDeletingRecord(null)
    setSelectedItem(null)
    setOverflowDay(null)
    setActionError('')
    setRevision((previous) => previous + 1)
  }

  async function deleteRecord() {
    if (!deletingRecord || actionBusy) return
    setActionBusy(true)
    setDeleteError('')
    try {
      await calendarResources[deletingRecord.kind].remove(token, deletingRecord.id)
      recordChanged()
    } catch (requestError) {
      setDeleteError(requestError.message)
    } finally {
      setActionBusy(false)
    }
  }

  function selectItem(item) {
    setActionError('')
    setOverflowDay(null)
    setSelectedItem(item)
  }

  function getDayItems(day) {
    return items
      .filter((item) => item.date === day)
      .sort((first, second) => {

        if (first.all_day !== second.all_day) {
          return first.all_day ? -1 : 1
        }

        return (
          first.start_at ?? ''
        ).localeCompare(
          second.start_at ?? ''
        )
      })
  }

  const days = []

  for (
    let date = dateFrom;
    date < dateTo;
    date = addDays(date, 1)
  ) {
    days.push(date)
  }

  const today = todayKey()

  return (
    <div className="page-stack calendar-page">

      {/* Верхня панель */}

      <section className="resource-toolbar glass-panel">

        <div className="resource-toolbar-info">

          <div className="resource-main-icon">
            <CalendarDays size={25} />
          </div>

          <div>

            <h2>Навчальний календар</h2>

            <p>
              Заняття, навчальні сесії та важливі події
            </p>

          </div>

        </div>

        <button
          type="button"
          className="button button-secondary"
          onClick={() => {
            setAnchor(todayKey())
            setOverflowDay(null)
          }}
        >
          <CalendarDays size={17} />
          Сьогодні
        </button>

      </section>

      {/* Фільтри */}

      <section className="calendar-filters glass-panel">

        <div className="resource-search">

          <Search size={17} />

          <input
            type="search"
            value={filters.search}
            placeholder="Пошук навчального запису..."
            aria-label="Пошук навчального запису"
            maxLength={255}
            onChange={(event) =>
              changeFilter(
                'search',
                event.target.value
              )
            }
          />

        </div>

        <select
          value={filters.subject_id}
          aria-label="Фільтр за дисципліною"
          onChange={(event) =>
            changeFilter(
              'subject_id',
              event.target.value
            )
          }
        >

          <option value="">Усі дисципліни</option>

          {subjects.map((subject) => (
            <option
              key={subject.id}
              value={subject.id}
            >
              {subject.short_name || subject.name}
            </option>
          ))}

        </select>

        <select
          value={filters.plan_id}
          aria-label="Фільтр за навчальним планом"
          onChange={(event) =>
            changeFilter(
              'plan_id',
              event.target.value
            )
          }
        >

          <option value="">Усі навчальні плани</option>

          {plans.map((plan) => (
            <option
              key={plan.id}
              value={plan.id}
            >
              {plan.title}
            </option>
          ))}

        </select>

        <button
          type="button"
          className="filter-reset-button"
          title="Скинути фільтри"
          aria-label="Скинути фільтри"
          onClick={resetFilters}
        >
          <RotateCcw size={16} />
          <span>Скинути</span>
        </button>

      </section>

      {metadataError && (
        <div className="alert alert-error">
          Не вдалося завантажити довідники:
          {' '}
          {metadataError}
        </div>
      )}

      {/* Основний календар */}

      <section
        className={
          'calendar-panel glass-panel' +
          (loading && hasLoaded ? ' calendar-updating' : '')
        }
        aria-busy={loading}
      >

        {loading && hasLoaded && (
          <div
            className="calendar-refresh-indicator"
            role="status"
          >
            <RotateCcw size={14} />
            Оновлення календаря...
          </div>
        )}

        <div className="calendar-toolbar">

          <div className="calendar-period-navigation">

            <button
              type="button"
              className="icon-button"
              aria-label="Попередній період"
              onClick={() => movePeriod(-1)}
            >
              <ChevronLeft size={20} />
            </button>

            <h3>{periodTitle(anchor, view)}</h3>

            <button
              type="button"
              className="icon-button"
              aria-label="Наступний період"
              onClick={() => movePeriod(1)}
            >
              <ChevronRight size={20} />
            </button>

          </div>

          <div className="calendar-view-switch">

            {VIEWS.map((item) => (

              <button
                key={item.code}
                type="button"
                className={
                  view === item.code
                    ? 'calendar-view-active'
                    : ''
                }
                aria-pressed={view === item.code}
                onClick={() => {
                  setView(item.code)
                  setOverflowDay(null)
                }}
              >
                {item.label}
              </button>

            ))}

          </div>

        </div>

        {/* Категорії */}

        <div className="calendar-category-filters">

          {CATEGORIES.map((category) => (

            <label
              key={category.code}
              className={
                `calendar-category calendar-type-${category.code}`
              }
            >

              <input
                type="checkbox"
                checked={filters.types.includes(
                  category.code
                )}
                onChange={() =>
                  toggleCategory(category.code)
                }
              />

              <span className="calendar-color-dot" />

              {category.label}

            </label>

          ))}

        </div>

        {loading && !hasLoaded ? (

          <div className="resource-loading">

            <div
              className="resource-spinner"
              aria-hidden="true"
            />

            <p>Завантаження календаря...</p>

          </div>

        ) : error ? (

          <div className="resource-loading">

            <div className="alert alert-error">
              {error}
            </div>

            <button
              type="button"
              className="button button-secondary"
              onClick={() =>
                setRevision((previous) => previous + 1)
              }
            >
              <RotateCcw size={16} />
              Повторити спробу
            </button>

          </div>

        ) : view === 'month' ? (

          /* Перегляд за місяцем */

          <div className="calendar-month-scroll">

            <div className="calendar-month-grid">

              {WEEKDAYS.map((day) => (
                <div
                  key={day}
                  className="calendar-weekday"
                >
                  {day}
                </div>
              ))}

              {days.map((day) => {

                const dayItems = getDayItems(day)

                const outsideMonth =
                  day.slice(0, 7) !==
                  anchor.slice(0, 7)

                return (
                  <div
                    key={day}
                    className={
                      'calendar-day' +
                      (outsideMonth
                        ? ' calendar-day-outside'
                        : '') +
                      (day === today
                        ? ' calendar-day-today'
                        : '')
                    }
                  >

                    <span className="calendar-day-number">
                      {Number(day.slice(8))}
                    </span>

                    {dayItems.slice(0, 3).map((item) => (

                      <CalendarEntry
                        key={`${item.item_type}:${item.id}`}
                        item={item}
                        onClick={selectItem}
                        compact
                      />

                    ))}

                    {dayItems.length > 3 && (

                      <button
                        type="button"
                        className="calendar-more-button"
                        onClick={() => setOverflowDay(day)}
                      >
                        Ще +{dayItems.length - 3}
                      </button>

                    )}

                  </div>
                )
              })}

            </div>

          </div>

        ) : (

          /* Перегляд за тижнем або днем */

          <div className="calendar-agenda">

            {days.map((day) => {

              const dayItems = getDayItems(day)

              return (
                <section
                  key={day}
                  className="calendar-agenda-day"
                >

                  <div className="calendar-agenda-heading">

                    <div>

                      <h4>
                        {formatDate(day, {
                          weekday: 'long',
                        })}
                      </h4>

                      <span>
                        {formatDate(day, {
                          day: 'numeric',
                          month: 'long',
                          year: 'numeric',
                        })}
                      </span>

                    </div>

                    {day === today && (
                      <span className="calendar-today-label">
                        Сьогодні
                      </span>
                    )}

                  </div>

                  {dayItems.length === 0 ? (

                    <p className="calendar-empty-day">
                      Немає запланованих записів.
                    </p>

                  ) : (

                    <div className="calendar-agenda-items">

                      {dayItems.map((item) => (

                        <CalendarEntry
                          key={`${item.item_type}:${item.id}`}
                          item={item}
                          onClick={selectItem}
                        />

                      ))}

                    </div>

                  )}

                </section>
              )
            })}

          </div>

        )}

        <div className="calendar-footer">

          <span>
            Записів: {items.length}
          </span>

          <span>
            <Clock size={14} />
            Часовий пояс: Europe/Kyiv
          </span>

        </div>

      </section>

      {/* Додаткові записи переповненого дня */}

      <Modal
        open={Boolean(overflowDay)}
        title={
          overflowDay
            ? formatDate(overflowDay, {
                day: 'numeric',
                month: 'long',
                year: 'numeric',
              })
            : 'Навчальні записи'
        }
        description="Оберіть запис для перегляду деталей."
        onClose={() => setOverflowDay(null)}
      >

        <div className="calendar-agenda-items">

          {overflowDay &&
            getDayItems(overflowDay).map((item) => (

              <CalendarEntry
                key={`${item.item_type}:${item.id}`}
                item={item}
                onClick={selectItem}
              />

            ))}

        </div>

      </Modal>

      {/* Деталі конкретного запису */}

      <CalendarDetails
        item={editor || deletingRecord ? null : selectedItem}
        plans={plans}
        dictionaries={dictionaries}
        onClose={() => setSelectedItem(null)}
        onSelectItem={selectItem}
        onEdit={openEditor}
        onDelete={openDelete}
        busy={actionBusy}
        error={actionError}
      />


      {editor && (
        <CalendarRecordEditor
          key={`${editor.kind}:${editor.record.id}`}
          kind={editor.kind}
          record={editor.record}
          token={token}
          dictionaries={dictionaries}
          durationSettings={editor.durationSettings}
          onClose={() => setEditor(null)}
          onSaved={recordChanged}
        />
      )}


      <ConfirmDialog
        open={Boolean(deletingRecord)}
        title="Видалення навчального запису"
        description={deletingRecord ? `Видалити «${deletingRecord.title}»? ${calendarResources[deletingRecord.kind].warning ?? ''}` : ''}
        onClose={() => setDeletingRecord(null)}
        onConfirm={deleteRecord}
        busy={actionBusy}
        error={deleteError}
      />

    </div>
  )
}
