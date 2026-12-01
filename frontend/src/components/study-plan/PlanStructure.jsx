import { useState } from 'react'

import {
  BookOpen,
  Layers,
  FolderOpen,
  ChevronDown,
  ChevronRight,
  Plus,
  Pencil,
  Trash2,
  Save,
  FilePlus,
} from 'lucide-react'

import { studyPlanApi } from '../../api/studyPlan.js'
import { useAuth } from '../../context/useAuth.js'

import usePersistentState from '../../hooks/usePersistentState.js'

import Modal from '../Modal.jsx'
import ConfirmDialog from '../ConfirmDialog.jsx'
import TaskList from './TaskList.jsx'

function ModuleCard({
  module,
  tasks,
  onEdit,
  onDelete,
  getLabel,
  taskTypes,
  onChanged,
  storageKey,
}) {
  const [expanded, setExpanded] =
    usePersistentState(
      `${storageKey}:module:${module.id}`,
      false
    )

  const [createRequest, setCreateRequest] =
    useState(0)

  function handleCreateTask() {
    setExpanded(true)

    setCreateRequest(
      (previous) => previous + 1
    )
  }

  return (
    <article className="structure-module">

      <div className="structure-module-header">

        <button
          type="button"
          className="structure-toggle"
          onClick={() => setExpanded(!expanded)}
          aria-expanded={expanded}
        >
          {expanded
            ? <ChevronDown size={17} />
            : <ChevronRight size={17} />}

          <div className="structure-module-icon">
            <Layers size={19} />
          </div>

          <div className="structure-copy">

            <span className="structure-caption">
              Модуль {module.position}
            </span>

            <h4>{module.title}</h4>

            <span className="structure-caption">
              Завдань: {tasks.length}
            </span>

          </div>

        </button>

        <div className="resource-card-actions">

          <button
            type="button"
            className="icon-button icon-button-add"
            title="Додати завдання до модуля"
            aria-label="Додати завдання до модуля"
            onClick={handleCreateTask}
          >
            <FilePlus size={16} />
          </button>

          <button
            type="button"
            className="icon-button"
            title="Редагувати модуль"
            aria-label="Редагувати модуль"
            onClick={() => onEdit(module)}
          >
            <Pencil size={15} />
          </button>

          <button
            type="button"
            className="icon-button icon-button-danger"
            title="Видалити модуль"
            aria-label="Видалити модуль"
            onClick={() => onDelete(module)}
          >
            <Trash2 size={15} />
          </button>

        </div>

      </div>

      <div hidden={!expanded}>

        <div className="structure-module-content">

          {module.description && (
            <p className="structure-description">
              {module.description}
            </p>
          )}

          <TaskList
            tasks={tasks}
            planId={module.plan_id}
            subjectId={module.subject_id}
            moduleId={module.id}
            taskTypes={taskTypes}
            getLabel={getLabel}
            onChanged={onChanged}
            showAddButton={false}
            createRequest={createRequest}
          />

        </div>

      </div>

    </article>
  )
}

export default function PlanStructure({
  structure,
  getLabel,
  dictionaries = {},
  onAddSubject,
  onRemoveSubject,
  onChanged,
}) {
const { token, user } = useAuth()

const storageKey =
  `studyplanner:${user.user_id}:${structure.plan.id}`

const [expandedGroups, setExpandedGroups] =
  usePersistentState(
    `${storageKey}:expanded-groups`,
    []
  )

const [taskRequests, setTaskRequests] = useState({})

  const [modalOpen, setModalOpen] = useState(false)
  const [editingModule, setEditingModule] = useState(null)

  const [form, setForm] = useState({
    subject_id: null,
    title: '',
    description: '',
  })

  const [saving, setSaving] = useState(false)
  const [formError, setFormError] = useState('')

  const [deletingModule, setDeletingModule] = useState(null)
  const [deleting, setDeleting] = useState(false)
  const [deleteError, setDeleteError] = useState('')

  const taskTypes = dictionaries.task_type ?? []

  // Формування груп навчального плану

  const groups = [
    ...structure.subjects.map((subject) => ({
      key: subject.id,
      subject,
      title: subject.name,
      subjectId: subject.id,
    })),

    {
      key: 'general',
      subject: null,
      title: 'Загальні матеріали плану',
      subjectId: null,
    },
  ]

  function toggleGroup(key) {
    setExpandedGroups((previous) =>
      previous.includes(key)
        ? previous.filter((item) => item !== key)
        : [...previous, key]
    )
  }

function requestCreateTask(groupKey) {
  setTaskRequests((previous) => ({
    ...previous,
    [groupKey]: (previous[groupKey] ?? 0) + 1,
  }))
}

  // Створення модуля

  function openCreateModal(subjectId) {
    setEditingModule(null)

    setForm({
      subject_id: subjectId,
      title: '',
      description: '',
    })

    setFormError('')
    setModalOpen(true)
  }

  // Редагування модуля

  function openEditModal(module) {
    setEditingModule(module)

    setForm({
      subject_id: module.subject_id ?? null,
      title: module.title ?? '',
      description: module.description ?? '',
    })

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

  // Збереження модуля

  async function handleSubmit(event) {
    event.preventDefault()

    setFormError('')

    if (!form.title.trim()) {
      setFormError('Введіть назву навчального модуля.')
      return
    }

    setSaving(true)

    try {
      const data = {
        title: form.title.trim(),
        description: form.description.trim() || null,
      }

      if (editingModule) {

        await studyPlanApi.updateModule(
          token,
          editingModule.id,
          data
        )

      } else {

        await studyPlanApi.createModule(token, {
          ...data,
          plan_id: structure.plan.id,
          subject_id: form.subject_id,
        })

      }

      setModalOpen(false)

      onChanged(
        editingModule
          ? 'Навчальний модуль успішно оновлено.'
          : 'Навчальний модуль успішно створено.'
      )

    } catch (requestError) {
      setFormError(requestError.message)
    } finally {
      setSaving(false)
    }
  }

  // Видалення модуля

  function openDeleteDialog(module) {
    setDeletingModule(module)
    setDeleteError('')
  }

  function closeDeleteDialog() {
    if (!deleting) {
      setDeletingModule(null)
      setDeleteError('')
    }
  }

  async function handleDelete() {
    if (!deletingModule) {
      return
    }

    setDeleting(true)
    setDeleteError('')

    try {
      await studyPlanApi.deleteModule(
        token,
        deletingModule.id
      )

      setDeletingModule(null)

      onChanged(
        'Навчальний модуль успішно видалено.'
      )

    } catch (requestError) {

      setDeleteError(
        requestError.status === 409
          ? 'Неможливо видалити модуль, оскільки він містить пов’язані навчальні записи.'
          : requestError.message
      )

    } finally {
      setDeleting(false)
    }
  }

  const selectedSubject = structure.subjects.find(
    (subject) => subject.id === form.subject_id
  )

  return (
    <section className="plan-section glass-panel">

      <div className="plan-section-header">

        <div>
          <h3>Структура навчального плану</h3>

          <p>
            Дисципліни, модулі та навчальні завдання
          </p>
        </div>

        <button
          type="button"
          className="button button-primary"
          onClick={onAddSubject}
        >
          <Plus size={17} />
          Додати дисципліну
        </button>

      </div>

      <div className="structure-groups">

        {groups.map((group) => {

          const groupModules = structure.modules
            .filter(
              (module) =>
                module.subject_id === group.subjectId
            )
            .sort(
              (first, second) =>
                first.position - second.position
            )

          const groupModuleIds = new Set(
            groupModules.map((module) => module.id)
          )

          const directTasks = structure.tasks.filter(
            (task) =>
              !task.module_id &&
              task.subject_id === group.subjectId
          )

          const taskCount =
            directTasks.length +
            structure.tasks.filter(
              (task) =>
                groupModuleIds.has(task.module_id)
            ).length

          const expanded = expandedGroups.includes(
            group.key
          )

          const GroupIcon = group.subject
            ? BookOpen
            : FolderOpen

          return (
            <article
              key={group.key}
              className="structure-group"
            >

              <div className="structure-group-header">

                <button
                  type="button"
                  className="structure-toggle"
                  onClick={() => toggleGroup(group.key)}
                  aria-expanded={expanded}
                >

                  {expanded
                    ? <ChevronDown size={19} />
                    : <ChevronRight size={19} />}

                  <div className="structure-group-icon">
                    <GroupIcon size={22} />
                  </div>

                  <div className="structure-copy">

                    {group.subject?.short_name && (
                      <span className="structure-caption">
                        {group.subject.short_name}
                      </span>
                    )}

                    <h3>{group.title}</h3>

                    <span className="structure-caption">
                      Модулів: {groupModules.length}
                      {' · '}
                      Завдань: {taskCount}
                    </span>

                  </div>

                </button>

                {group.subject && (
                  <button
                    type="button"
                    className="icon-button icon-button-danger"
                    title="Від’єднати дисципліну"
                    aria-label="Від’єднати дисципліну"
                    onClick={() =>
                      onRemoveSubject(group.subject)
                    }
                  >
                    <Trash2 size={16} />
                  </button>
                )}

              </div>

              <div hidden={!expanded}>

                <div className="structure-group-content">

<div className="structure-quick-actions">

  <button
    type="button"
    className="button button-primary"
    onClick={() =>
      openCreateModal(group.subjectId)
    }
  >
    <Layers size={16} />
    Додати модуль
  </button>

  <button
    type="button"
    className="button button-secondary"
    onClick={() =>
      requestCreateTask(group.key)
    }
  >
    <FilePlus size={16} />
    Додати завдання без модуля
  </button>

</div>

<div className="structure-content-heading">
  <h4>Навчальні модулі</h4>
</div>

                  {groupModules.length === 0 && (
                    <p className="structure-empty">
                      Навчальних модулів поки немає.
                    </p>
                  )}

                  {groupModules.map((module) => (
<ModuleCard
  key={module.id}
  module={module}
  tasks={structure.tasks.filter(
    (task) => task.module_id === module.id
  )}
  onEdit={openEditModal}
  onDelete={openDeleteDialog}
  getLabel={getLabel}
  taskTypes={taskTypes}
  onChanged={onChanged}
  storageKey={storageKey}
/>
                  ))}

<TaskList
  tasks={directTasks}
  planId={structure.plan.id}
  subjectId={group.subjectId}
  taskTypes={taskTypes}
  getLabel={getLabel}
  onChanged={onChanged}
  showAddButton={false}
  createRequest={taskRequests[group.key] ?? 0}
/>
                </div>

              </div>

            </article>
          )
        })}

      </div>

      {/* Створення та редагування модуля */}

      <Modal
        open={modalOpen}
        title={
          editingModule
            ? 'Редагування навчального модуля'
            : 'Новий навчальний модуль'
        }
        description={
          selectedSubject?.name ||
          'Загальні матеріали навчального плану'
        }
        onClose={closeModal}
        busy={saving}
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

          <div className="form-field">

            <label htmlFor="module-title">
              Назва модуля{' '}
              <span className="required-mark">*</span>
            </label>

            <input
              id="module-title"
              name="title"
              value={form.title}
              onChange={handleChange}
              placeholder="Назва навчального модуля"
              maxLength={255}
              required
              disabled={saving}
            />

          </div>

          <div className="form-field">

            <label htmlFor="module-description">
              Опис модуля
            </label>

            <textarea
              id="module-description"
              name="description"
              value={form.description}
              onChange={handleChange}
              placeholder="Зміст навчального модуля"
              rows={3}
              disabled={saving}
            />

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
                : editingModule
                  ? 'Зберегти зміни'
                  : 'Створити модуль'}

            </button>

          </div>

        </form>

      </Modal>

      <ConfirmDialog
        open={Boolean(deletingModule)}
        title="Видалення навчального модуля"
        description={
          `Видалити модуль «${deletingModule?.title ?? ''}» разом із його завданнями, пов’язаними сесіями та подіями?`
        }
        onClose={closeDeleteDialog}
        onConfirm={handleDelete}
        busy={deleting}
        error={deleteError}
      />

    </section>
  )
}