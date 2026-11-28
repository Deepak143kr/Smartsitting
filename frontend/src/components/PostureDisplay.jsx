import React, { useMemo } from 'react'
import { Activity } from 'lucide-react'
import StatusBadge from './StatusBadge.jsx'

function getScoreColor(score) {
  if (score >= 80) return { stroke: '#22c55e', text: 'text-green-400' }
  if (score >= 60) return { stroke: '#eab308', text: 'text-yellow-400' }
  return { stroke: '#ef4444', text: 'text-red-400' }
}

function SubMetric({ label, value, unit = '' }) {
  return (
    <div className="flex justify-between items-center py-1.5 border-b border-gray-700/50 last:border-0">
      <span className="text-xs text-gray-400">{label}</span>
      <span className="text-sm font-semibold text-white">
        {value != null ? `${typeof value === 'number' ? value.toFixed(1) : value}${unit}` : '—'}
      </span>
    </div>
  )
}

/**
 * @param {{ posture: import('../types').PostureData|null, loading?: boolean }} props
 */
export default function PostureDisplay({ posture, loading = false }) {
  const score = posture?.score ?? 0
  const { stroke, text } = useMemo(() => getScoreColor(score), [score])

  // SVG circle params
  const radius = 44
  const circumference = 2 * Math.PI * radius
  const offset = circumference - (score / 100) * circumference

  if (loading) {
    return (
      <div className="card p-5 animate-pulse">
        <div className="h-5 bg-gray-700 rounded w-24 mb-4" />
        <div className="flex items-center gap-6">
          <div className="w-28 h-28 rounded-full bg-gray-700" />
          <div className="flex-1 space-y-3">
            <div className="h-4 bg-gray-700 rounded w-32" />
            <div className="h-4 bg-gray-700 rounded w-24" />
            <div className="h-4 bg-gray-700 rounded w-28" />
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="card p-5">
      <div className="flex items-center gap-2 mb-4">
        <Activity size={16} className="text-indigo-400" />
        <h3 className="font-semibold text-white">Posture</h3>
        {posture?.status && (
          <StatusBadge status={posture.status} className="ml-auto" />
        )}
      </div>

      <div className="flex items-center gap-6">
        {/* Circular score */}
        <div className="relative flex-shrink-0">
          <svg width="112" height="112" viewBox="0 0 112 112">
            {/* Background circle */}
            <circle
              cx="56" cy="56" r={radius}
              fill="none"
              stroke="#374151"
              strokeWidth="8"
            />
            {/* Score arc */}
            <circle
              cx="56" cy="56" r={radius}
              fill="none"
              stroke={posture ? stroke : '#374151'}
              strokeWidth="8"
              strokeLinecap="round"
              strokeDasharray={circumference}
              strokeDashoffset={posture ? offset : circumference}
              transform="rotate(-90 56 56)"
              style={{ transition: 'stroke-dashoffset 0.8s ease-out, stroke 0.3s' }}
            />
          </svg>
          <div className="absolute inset-0 flex flex-col items-center justify-center">
            <span className={`text-2xl font-bold ${posture ? text : 'text-gray-500'}`}>
              {posture ? Math.round(score) : '—'}
            </span>
            <span className="text-xs text-gray-500">/ 100</span>
          </div>
        </div>

        {/* Sub-metrics */}
        <div className="flex-1 min-w-0">
          {!posture ? (
            <p className="text-sm text-gray-500 italic">No posture data</p>
          ) : (
            <>
              <SubMetric label="Shoulder Angle" value={posture.shoulder_angle} unit="°" />
              <SubMetric label="Head Tilt" value={posture.head_tilt} unit="°" />
              <SubMetric label="Forward Head Offset" value={posture.forward_head_offset} />
              {!posture.calibrated && (
                <p className="text-xs text-yellow-500 mt-2">⚠ Not calibrated — results may be inaccurate</p>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  )
}
