import React from 'react'
import { Timer, Coffee } from 'lucide-react'

function pad(n) {
  return String(n).padStart(2, '0')
}

function formatDuration(totalSeconds) {
  const h = Math.floor(totalSeconds / 3600)
  const m = Math.floor((totalSeconds % 3600) / 60)
  const s = totalSeconds % 60
  return `${pad(h)}:${pad(m)}:${pad(s)}`
}

const BREAK_RECOMMENDATION_INTERVAL = 45 * 60 // 45 min

/**
 * @param {{ sessionSeconds: number, breakIntervalMin?: number, isMonitoring?: boolean }} props
 */
export default function SessionTimer({ sessionSeconds = 0, breakIntervalMin = 45, isMonitoring = false }) {
  const breakInterval = breakIntervalMin * 60
  const timeSinceBreak = sessionSeconds % breakInterval
  const breakDue = isMonitoring && sessionSeconds > 0 && timeSinceBreak > (breakInterval - 60)
  const [dismissed, setDismissed] = React.useState(false)

  // Reset dismiss when a new break period starts
  React.useEffect(() => {
    if (!breakDue) setDismissed(false)
  }, [breakDue])

  return (
    <div className="card p-4">
      <div className="flex items-center gap-2 mb-2">
        <Timer size={16} className="text-indigo-400" />
        <h3 className="font-semibold text-white text-sm">Session Duration</h3>
      </div>

      <div className="text-center py-2">
        <span className={`text-3xl font-mono font-bold ${isMonitoring ? 'text-indigo-400' : 'text-gray-500'}`}>
          {formatDuration(sessionSeconds)}
        </span>
      </div>

      {/* Break recommendation */}
      {breakDue && !dismissed && (
        <div className="mt-3 bg-amber-900/40 border border-amber-700 rounded-lg px-3 py-2 flex items-start gap-2">
          <Coffee size={14} className="text-amber-400 mt-0.5 flex-shrink-0" />
          <div className="flex-1 min-w-0">
            <p className="text-xs font-medium text-amber-300">Break time!</p>
            <p className="text-xs text-amber-500">You've been sitting for {breakIntervalMin} minutes. Take a short break.</p>
          </div>
          <button
            onClick={() => setDismissed(true)}
            className="text-amber-500 hover:text-amber-300 text-xs ml-1"
          >
            ✕
          </button>
        </div>
      )}

      {!isMonitoring && (
        <p className="text-xs text-gray-500 text-center mt-1">Start monitoring to track session</p>
      )}
    </div>
  )
}
