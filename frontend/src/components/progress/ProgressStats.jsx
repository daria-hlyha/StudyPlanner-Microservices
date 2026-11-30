// Компактні картки з основними показниками прогресу
export default function ProgressStats({ items }) {
  return (
    <section className="progress-stats">
      {items.map((item) => {
        const Icon = item.icon

        return (
          <article
            key={item.label}
            className={`progress-stat glass-panel${item.tone ? ` progress-stat-${item.tone}` : ''}`}
          >
            <div className="progress-stat-icon">
              <Icon size={18} />
            </div>

            <div className="progress-stat-copy">
              <span>{item.label}</span>
              <strong>{item.value}</strong>
              {item.hint && <small>{item.hint}</small>}
            </div>
          </article>
        )
      })}
    </section>
  )
}
