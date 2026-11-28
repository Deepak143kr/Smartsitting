import React from 'react'
import { Eye } from 'lucide-react'
import StatusBadge from './StatusBadge.jsx'

function EarBar({ value, label }) {
  const pct = Math.min(100, Math.max(0, (value / 0.5) * 100))
  const color = value < 0.2 ? 'bg-red-500' : value < 0.25 ? 'bg-yellow-500' : 'bg-green-500'
  return (
    <div>
      <div className="flex justify-between text-xs text-gray-400 mb-1">
        <span>{label}</span>
        <span className="font-mono">{value != null ? value.toFixed(3) : '—'}</span>
      </div>
      <div className="w-full bg-gray-700 rounded-full h-1.5">
        <div
          className={`h-1.5 rounded-full transition-all duration-300 ${color}`}
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  )
}

/**
 * @param {{ eye: import('../types').EyeData|null, loading?: boolean }} props
 */
export default function EyeDisplay({ eye, loading = false }) {
  if (loading) {
    return (
      <div className="card p-5 animate-pulse">
        <div className="h-5 bg-gray-700 rounded w-24 mb-4" />
        <div className="space-y-3">
          <div className="h-4 bg-gray-700 rounded" />
          <div className="h-4 bg-gray-700 rounded" />
          <div className="h-4 bg-gray-700 rounded" />
        </div>
      </div>
    )
  }

  return (
    <div className="card p-5">
      <div className="flex items-center gap-2 mb-4">
        <Eye size={16} className="text-blue-400" />
        <h3 className="font-semibold text-white">Eye & Fatigue</h3>
        {eye?.fatigue_risk && (
          <StatusBadge status={eye.fatigue_risk} className="ml-auto" />
        )}
      </div>

      {!eye ? (
        <p className="text-sm text-gray-500 italic">No eye data</p>
      ) : (
        <div className="space-y-4">
          {/* Blink stats */}
          <div className="grid grid-cols-2 gap-3">
            <div className="bg-gray-700/50 rounded-lg p-3 text-center">
              <div className="text-xl font-bold text-blue-400">
                {eye.blink_rate != null ? eye.blink_rate.toFixed(1) : '—'}
              </div>
              <div className="text-xs text-gray-400 mt-0.5">blinks/min</div>
            </div>
            <div className="bg-gray-700/50 rounded-lg p-3 text-center">
              <div className="text-xl font-bold text-indigo-400">{eye.blink_count ?? '—'}</div>
              <div className="text-xs text-gray-400 mt-0.5">session blinks</div>
            </div>
          </div>

          {/* EAR visualization */}
          <div className="space-y-2">
            <EarBar value={eye.left_ear} label="Left EAR" />
            <EarBar value={eye.right_ear} label="Right EAR" />
          </div>

          {/* Prolonged closure warning */}
          {eye.prolonged_closure && (
            <div className="bg-red-900/40 border border-red-700 rounded-lg px-3 py-2 text-xs text-red-400">
              ⚠ Prolonged eye closure detected
            </div>
          )}
        </div>
      )}
    </div>
  )
}
