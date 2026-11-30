import {
  ChevronLeft,
  ChevronRight,
} from 'lucide-react'

export default function Pagination({
  total = 0,
  limit = 12,
  offset = 0,
  onChange,
  disabled = false,
}) {
  if (total <= limit) {
    return null
  }

  const currentPage = Math.floor(offset / limit) + 1

  const totalPages = Math.ceil(total / limit)

  const firstItem = offset + 1

  const lastItem = Math.min(offset + limit, total)

  return (
    <div className="pagination glass-panel">
      <span className="pagination-info">
        Показано {firstItem}–{lastItem} із {total}
      </span>

      <div className="pagination-controls">
        <button
          type="button"
          className="icon-button pagination-button"
          disabled={disabled || offset === 0}
          onClick={() => {
            onChange(Math.max(0, offset - limit))
          }}
          aria-label="Попередня сторінка"
        >
          <ChevronLeft size={18} />
        </button>

        <span className="pagination-current">
          {currentPage} / {totalPages}
        </span>

        <button
          type="button"
          className="icon-button pagination-button"
          disabled={disabled || offset + limit >= total}
          onClick={() => {
            onChange(offset + limit)
          }}
          aria-label="Наступна сторінка"
        >
          <ChevronRight size={18} />
        </button>
      </div>
    </div>
  )
}