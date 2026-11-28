import React, { useMemo, useRef, useEffect } from 'react'
import { Heart } from 'lucide-react'

function getWellnessConfig(classification) {
  if (classification === 'GOOD') return { color: '#22c55e', label: 'Good', textColor: 'text-green-400', bg: 'bg-green-900/30 border-green-700' }
  if (classification === 'ATTENTION') return { color: '#eab308', label: 'Attention', textColor: 'text-yellow-400', bg: 'bg-yellow-900/30 border-yellow-700' }
  if (classification === 'TAKE_ACTION') return { color: '#ef4444', label: 'Take Action', textColor: 'text-red-400', bg: 'bg-red-900/30 border-red-700' }
  return { color: '#6b7280', label: 'Unknown', textColor: 'text-gray-400', bg: 'bg-gray-800 border-gray-600' }
}

function CategoryBar({ label, score, color }) {
  const pct = Math.min(100, Math.max(0, score ?? 0))
  return (
    <div>
      <div className="flex justify-between text-xs mb-1">
        <span className="text-gray-400">{label}</span>
        <span className="text-gray-300 font-medium">{score != null ? Math.round(score) : '—'}</span>
      </div>
      <div className="w-full bg-gray-700 rounded-full h-1.5">
        <div
          className="h-1.5 rounded-full transition-all duration-700"
          style={{ width: `${pct}%`, backgroundColor: color }}
        />
      </div>
    </div>
  )
}

/**
 * @param {{
 *   score: number,
 *   classification: string,
 *   postureScore?: number,
 *   eyeScore?: number,
 *   distanceScore?: number,
 *   loading?: boolean,
 * }} props
 */
export default function WellnessScore({ score = 0, classification = 'UNKNOWN', postureScore, eyeScore, distanceScore, loading = false }) {
  const config = useMemo(() => getWellnessConfig(classification), [classification])

  const radius = 52
  const circumference = 2 * Math.PI * radius
  const offset = circumference - (score / 100) * circumference

  if (loading) {
    return (
      <div className="card p-5 animate-pulse">
        <div className="h-5 bg-gray-700 rounded w-32 mb-4" />
        <div className="flex items-center gap-6">
          <div className="w-32 h-32 rounded-full bg-gray-700" />
          <div className="flex-1 space-y-3">
            <div className="h-3 bg-gray-700 rounded" />
            <div className="h-3 bg-gray-700 rounded" />
            <div className="h-3 bg-gray-700 rounded" />
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="card p-5">
      <div className="flex items-center gap-2 mb-4">
        <Heart size={16} className="text-pink-400" />
        <h3 className="font-semibold text-white">Wellness Score</h3>
      </div>

      <div className="flex items-center gap-6">
        {/* Animated ring */}
        <div className="relative flex-shrink-0">
          <svg width="128" height="128" viewBox="0 0 128 128">
            {/* Track */}
            <circle cx="64" cy="64" r={radius} fill="none" stroke="#374151" strokeWidth="10" />
            {/* Score arc */}
            <circle
              cx="64" cy="64" r={radius}
              fill="none"
              stroke={config.color}
              strokeWidth="10"
              strokeLinecap="round"
              strokeDasharray={circumference}
              strokeDashoffset={score ? offset : circumference}
              transform="rotate(-90 64 64)"
              style={{ transition: 'stroke-dashoffset 1s ease-out, stroke 0.3s' }}
            />
          </svg>
          <div className="absolute inset-0 flex flex-col items-center justify-center">
            <span className={`text-3xl font-bold ${config.textColor}`}>{Math.round(score)}</span>
            <span className="text-xs text-gray-500">/ 100</span>
          </div>
        </div>

        {/* Category breakdown */}
        <div className="flex-1 min-w-0 space-y-3">
          <div className={`inline-flex items-center px-2.5 py-1 rounded-full text-xs font-semibold border ${config.bg} ${config.textColor}`}>
            {config.label}
          </div>

          <div className="space-y-2">
            <CategoryBar label="Posture" score={postureScore} color="#6366f1" />
            <CategoryBar label="Eye Health" score={eyeScore} color="#3b82f6" />
            <CategoryBar label="Distance" score={distanceScore} color="#8b5cf6" />
          </div>
        </div>
      </div>
    </div>
  )
}
