import { useEffect, useRef, useState } from 'react'
import {
  FileText,
  Plus,
  Pencil,
  Trash2,
  Save,
} from 'lucide-react'

import { useAuth } from '../../context/useAuth.js'
import { studyPlanApi } from '../../api/studyPlan.js'

import Modal from '../Modal.jsx'
import ConfirmDialog from '../ConfirmDialog.jsx'
import TaskStatus from '../progress/TaskStatus.jsx'

function buildForm(task = {}) {
  return {
    title: task.title ?? '',
    task_type: task.task_type ?? '',
    task_number: task.task_number ?? '',
    description: task.description ?? '',
  }
}

export default function TaskList({
  tasks,
  planId,
  subjectId = null,
  moduleId = null,
  taskTypes = [],
  getLabel,
  onChanged,
  showAddButton = true,
  createRequest = 0,
}) {
  const { token } = useAuth()

  const [modalOpen, setModalOpen] = useState(false)
  const [editingTask, setEditingTask] = useState(null)

  const [form, setForm] = useState(buildForm())
  const [formError, setFormError] = useState('')
  const [saving, setSaving] = useState(false)

  const [deletingTask, setDeletingTask] = useState(null)
  const [deleting, setDeleting] = useState(false)
  const [deleteError, setDeleteError] = useState('')

  
  const lastCreateRequest = useRef(createRequest)

useEffect(() => {
  if (createRequest !== lastCreateRequest.current) {
    lastCreateRequest.current = createRequest
    setEditingTask(null)
    setForm(buildForm())
    setFormError('')
    setModalOpen(true)
  }
}, [createRequest])

  // Створення завдання

  function openCreateModal() {
    setEditingTask(null)
    setForm(buildForm())
    setFormError('')
    setModalOpen(true)
  }

  // Редагування завдання

  function openEditModal(task) {
    setEditingTask(task)
    setForm(buildForm(task))
    setFormError('')
    setModalOpen(true)
  }

  function closeModal() {
    if (!saving) {
      setModalOpen(false)
      setFormError('')
    }
  }

  function handleChange(event) {
    const { name, value } = event.target

    setForm((previous) => ({
      ...previous,
      [name]: value,
    }))

    setFormError('')
  }

  // Збереження завдання

  async function handleSubmit(event) {
    event.preventDefault()

    setFormError('')

    if (!form.title.trim()) {
      setFormError('Введіть назву завдання.')
      return
    }

    if (!form.task_type) {
      setFormError('Оберіть тип завдання.')
      return
    }

    const data = {
      title: form.title.trim(),

      task_type: form.task_type,

      task_number:
        form.task_number === ''
          ? null
          : Number(form.task_number),

      description:
        form.description.trim() || null,
    }

    setSaving(true)

    try {
      if (editingTask) {

        await studyPlanApi.updateTask(
          token,
          editingTask.id,
          data
        )

      } else {

        const context = moduleId
          ? {
              module_id: moduleId,
            }
          : {
              plan_id: planId,
              subject_id: subjectId,
            }

        await studyPlanApi.createTask(token, {
          ...data,
          ...context,
        })

      }

      setModalOpen(false)

      onChanged(
        editingTask
          ? 'Навчальне завдання успішно оновлено.'
          : 'Навчальне завдання успішно створено.'
      )

    } catch (requestError) {
      setFormError(requestError.message)
    } finally {
      setSaving(false)
    }
  }

  // Видалення завдання

  function openDeleteDialog(task) {
    setDeletingTask(task)
    setDeleteError('')
  }

  function closeDeleteDialog() {
    if (!deleting) {
      setDeletingTask(null)
      setDeleteError('')
    }
  }

  async function handleDelete() {
    if (!deletingTask) {
      return
    }

    setDeleting(true)
    setDeleteError('')

    try {
      await studyPlanApi.deleteTask(
        token,
        deletingTask.id
      )

      setDeletingTask(null)

      onChanged(
        'Навчальне завдання успішно видалено.'
      )

    } catch (requestError) {

      setDeleteError(
        requestError.status === 409
          ? 'Завдання має пов’язані навчальні записи.'
          : requestError.message
      )

    } finally {
      setDeleting(false)
    }
  }

  // Сортування завдань за номером

  const sortedTasks = [...tasks].sort(
    (first, second) => {
      const firstNumber =
        first.task_number ?? Number.MAX_SAFE_INTEGER

      const secondNumber =
        second.task_number ?? Number.MAX_SAFE_INTEGER

      return (
        firstNumber - secondNumber ||
        first.title.localeCompare(second.title, 'uk')
      )
    }
  )

  return (
    <div className="task-manager">

      <div className="structure-content-heading">

        <h4>
          {moduleId
            ? 'Навчальні завдання'
            : 'Завдання без модуля'}
        </h4>

        {showAddButton && (
        <button
            type="button"
            className="button button-secondary"
            onClick={openCreateModal}
        >
            <Plus size={16} />
            Додати завдання
        </button>
        )}

      </div>

      {sortedTasks.length === 0 ? (

        <p className="structure-empty">
          Навчальних завдань поки немає.
        </p>

      ) : (

        <div className="structure-task-list">

          {sortedTasks.map((task) => (

            <article
              key={task.id}
              className="structure-task"
            >

              <div className="task-list-icon">
                <FileText size={18} />
              </div>

              <div className="structure-copy">

                <h4>{task.title}</h4>

                <span className="structure-caption">

                  {getLabel(
                    'task_type',
                    task.task_type
                  )}

                  {task.task_number
                    ? ` · №${task.task_number}`
                    : ''}

                </span>

                {task.description && (
                  <p className="task-description">
                    {task.description}
                  </p>
                )}

              </div>

              <TaskStatus
                taskId={task.id}
                taskTitle={task.title}
              />

              <div className="resource-card-actions">

                <button
                  type="button"
                  className="icon-button"
                  title="Редагувати завдання"
                  aria-label="Редагувати завдання"
                  onClick={() => openEditModal(task)}
                >
                  <Pencil size={15} />
                </button>

                <button
                  type="button"
                  className="icon-button icon-button-danger"
                  title="Видалити завдання"
                  aria-label="Видалити завдання"
                  onClick={() => openDeleteDialog(task)}
                >
                  <Trash2 size={15} />
                </button>

              </div>

            </article>

          ))}

        </div>

      )}

      {/* Створення та редагування завдання */}

      <Modal
        open={modalOpen}
        title={
          editingTask
            ? 'Редагування навчального завдання'
            : 'Нове навчальне завдання'
        }
        description="Вкажіть основну інформацію про завдання."
        onClose={closeModal}
        busy={saving}
        wide
      >

        <form
          className="resource-form"
          onSubmit={handleSubmit}
        >

          {formError && (
            <div
              className="alert alert-error"
              role="alert"
            >
              {formError}
            </div>
          )}

          <div className="resource-form-grid">

            <label className="form-field resource-field-wide">

              <span>
                Назва завдання{' '}
                <span className="required-mark">*</span>
              </span>

              <input
                name="title"
                value={form.title}
                onChange={handleChange}
                placeholder="Наприклад, розробка REST API"
                maxLength={255}
                required
                disabled={saving}
              />

            </label>

            <label className="form-field">

              <span>
                Тип завдання{' '}
                <span className="required-mark">*</span>
              </span>

              <select
                name="task_type"
                value={form.task_type}
                onChange={handleChange}
                required
                disabled={saving}
              >

                <option value="">
                  Оберіть тип завдання
                </option>

                {taskTypes.map((item) => (
                  <option
                    key={item.code}
                    value={item.code}
                  >
                    {item.label}
                  </option>
                ))}

              </select>

            </label>

            <label className="form-field">

              <span>Номер завдання</span>

              <input
                name="task_number"
                type="number"
                value={form.task_number}
                onChange={handleChange}
                placeholder="Наприклад, 3"
                min={1}
                max={32767}
                step={1}
                disabled={saving}
              />

            </label>

            <label className="form-field resource-field-wide">

              <span>Опис завдання</span>

              <textarea
                name="description"
                value={form.description}
                onChange={handleChange}
                placeholder="Що необхідно виконати"
                rows={3}
                disabled={saving}
              />

            </label>

          </div>

          <div className="modal-actions">

            <button
              type="button"
              className="button button-secondary"
              onClick={closeModal}
              disabled={saving}
            >
              Скасувати
            </button>

            <button
              type="submit"
              className="button button-primary"
              disabled={saving}
            >

              <Save size={17} />

              {saving
                ? 'Збереження...'
                : editingTask
                  ? 'Зберегти зміни'
                  : 'Створити завдання'}

            </button>

          </div>

        </form>

      </Modal>

      {/* Підтвердження видалення */}

      <ConfirmDialog
        open={Boolean(deletingTask)}
        title="Видалення навчального завдання"
        description={
          `Видалити завдання «${deletingTask?.title ?? ''}» разом із пов’язаними сесіями та подіями?`
        }
        onClose={closeDeleteDialog}
        onConfirm={handleDelete}
        busy={deleting}
        error={deleteError}
      />

    </div>
  )
}