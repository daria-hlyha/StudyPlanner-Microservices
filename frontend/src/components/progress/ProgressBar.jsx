// Універсальний індикатор прогресу (модулі, плани, навчальні цілі)
export default function ProgressBar({
  value = 0,
  title,
  caption,
  compact = false,
}) {
  const percent = Math.min(Math.max(Number(value) || 0, 0), 100)
  const label = `${Math.round(percent * 100) / 100}%`

  return (
    <div className={`progress-bar-block${compact ? ' progress-bar-compact' : ''}`}>

      {(title || caption) && (
        <div className="progress-bar-heading">
          <div className="progress-bar-copy">
            {title && <strong>{title}</strong>}
            {caption && <span>{caption}</span>}
          </div>

          <span className="progress-bar-value">{label}</span>
        </div>
      )}

      <div
        className="progress-bar-track"
        role="progressbar"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={percent}
        aria-label={title ? `${title}: ${label}` : label}
      >
        <div
          className={`progress-bar-fill${percent >= 100 ? ' progress-bar-complete' : ''}`}
          style={{ width: `${percent}%` }}
        />
      </div>

    </div>
  )
}
