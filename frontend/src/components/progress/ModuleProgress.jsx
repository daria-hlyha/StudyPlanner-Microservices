import { Layers } from 'lucide-react'

import ProgressBar from './ProgressBar.jsx'

// Прогрес навчального модуля за даними Progress Service
export default function ModuleProgress({ title, caption, progress }) {
  const total = progress?.total_tasks ?? 0
  const completed = progress?.completed ?? 0

  const details = [
    caption,
    total === 0
      ? 'завдань поки немає'
      : `виконано ${completed} із ${total} · не виконано ${total - completed}`,
  ].filter(Boolean).join(' · ')

  return (
    <article className="progress-module">

      <div className="progress-module-icon">
        <Layers size={17} />
      </div>

      <div className="progress-module-body">
        <ProgressBar
          value={progress?.progress_percent ?? 0}
          title={title}
          caption={details.charAt(0).toUpperCase() + details.slice(1)}
          compact
        />
      </div>

    </article>
  )
}
