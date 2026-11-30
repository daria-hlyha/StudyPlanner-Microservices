import { FolderOpen, Plus } from 'lucide-react'

export default function EmptyState({
  icon: Icon = FolderOpen,
  title = 'Поки що порожньо',
  description,
  actionLabel,
  onAction,
}) {
  return (
    <div className="empty-state glass-panel">
      <div className="empty-state-icon">
        <Icon size={30} />
      </div>

      <h3>{title}</h3>

      {description && (
        <p>{description}</p>
      )}

      {actionLabel && onAction && (
        <button
          type="button"
          className="button button-primary"
          onClick={onAction}
        >
          <Plus size={17} />
          {actionLabel}
        </button>
      )}
    </div>
  )
}