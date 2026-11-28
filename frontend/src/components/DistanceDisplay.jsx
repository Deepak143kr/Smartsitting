import React, { useMemo } from 'react'
import { Ruler } from 'lucide-react'
import StatusBadge from './StatusBadge.jsx'

const SAFE_MIN = 50
const SAFE_MAX = 90
const WARN_MAX = 120
const DISPLAY_MAX = 150

function getBarColor(status) {
  if (status === 'SAFE') return 'bg-green-500'
  if (status === 'WARNING') return 'bg-yellow-500'
  if (status === 'TOO_CLOSE') return 'bg-red-500'
  return 'bg-gray-500'
}

/**
 * @param {{ distance: import('../types').DistanceData|null, loading?: boolean }} props
 */
export default function DistanceDisplay({ distance, loading = false }) {
  const cm = distance?.distance_cm
  const status = distance?.status || 'UNKNOWN'

  const barPct = useMemo(() => {
    if (cm == null) return 0
    return Math.min(100, (cm / DISPLAY_MAX) * 100)
  }, [cm])

  const tooCloseDuration = distance?.too_close_duration_sec ?? 0
  const tooCloseMin = Math.floor(tooCloseDuration / 60)
  const tooCloseSec = tooCloseDuration % 60

  if (loading) {
    return (
      <div className="card p-5 animate-pulse">
        <div className="h-5 bg-gray-700 rounded w-28 mb-4" />
        <div className="space-y-3">
          <div className="h-8 bg-gray-700 rounded" />
          <div className="h-4 bg-gray-700 rounded" />
        </div>
      </div>
    )
  }

  return (
    <div className="card p-5">
      <div className="flex items-center gap-2 mb-4">
        <Ruler size={16} className="text-purple-400" />
        <h3 className="font-semibold text-white">Screen Distance</h3>
        {distance?.status && (
          <StatusBadge status={distance.status} className="ml-auto" />
        )}
      </div>

      {!distance || cm == null ? (
        <p className="text-sm text-gray-500 italic">No distance data</p>
      ) : (
        <div className="space-y-4">
          {/* Distance value */}
          <div className="text-center py-2">
            <span className={`text-4xl font-bold ${
              status === 'SAFE' ? 'text-green-400' :
              status === 'WARNING' ? 'text-yellow-400' :
              status === 'TOO_CLOSE' ? 'text-red-400' : 'text-gray-400'
            }`}>
              {cm.toFixed(0)}
            </span>
            <span className="text-lg text-gray-400 ml-1">cm</span>
          </div>

          {/* Distance bar */}
          <div>
            <div className="relative w-full h-3 bg-gray-700 rounded-full overflow-hidden">
              {/* Zone markers */}
              <div
                className="absolute top-0 bottom-0 bg-green-900/40"
                style={{
                  left: `${(SAFE_MIN / DISPLAY_MAX) * 100}%`,
                  width: `${((SAFE_MAX - SAFE_MIN) / DISPLAY_MAX) * 100}%`,
                }}
              />
              {/* Current position indicator */}
              <div
                className={`absolute top-0 bottom-0 w-1 ${getBarColor(status)} rounded-full shadow-lg`}
                style={{ left: `calc(${barPct}% - 2px)`, transition: 'left 0.4s ease-out' }}
              />
            </div>
            <div className="flex justify-between text-xs text-gray-500 mt-1">
              <span>0cm</span>
              <span className="text-green-500">Safe zone 50–90cm</span>
              <span>150cm</span>
            </div>
          </div>

          {/* Stats */}
          <div className="grid grid-cols-3 gap-2 text-center">
            <div>
              <div className="text-sm font-semibold text-gray-300">
                {distance.min_distance_cm != null ? `${distance.min_distance_cm.toFixed(0)}cm` : '—'}
              </div>
              <div className="text-xs text-gray-500">Min</div>
            </div>
            <div>
              <div className="text-sm font-semibold text-gray-300">
                {distance.avg_distance_cm != null ? `${distance.avg_distance_cm.toFixed(0)}cm` : '—'}
              </div>
              <div className="text-xs text-gray-500">Avg</div>
            </div>
            <div>
              <div className="text-sm font-semibold text-gray-300">
                {distance.max_distance_cm != null ? `${distance.max_distance_cm.toFixed(0)}cm` : '—'}
              </div>
              <div className="text-xs text-gray-500">Max</div>
            </div>
          </div>

          {tooCloseDuration > 0 && (
            <div className="bg-red-900/30 border border-red-800 rounded-lg px-3 py-2 text-xs text-red-400">
              Too close: {tooCloseMin}m {tooCloseSec}s this session
            </div>
          )}
        </div>
      )}
    </div>
  )
}
