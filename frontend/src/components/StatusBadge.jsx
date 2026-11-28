import React from 'react'

const STATUS_CONFIG = {
  // Posture
  GOOD: { label: 'Good', bg: 'bg-green-900/50', border: 'border-green-700', text: 'text-green-400' },
  SLIGHTLY_POOR: { label: 'Slightly Poor', bg: 'bg-yellow-900/50', border: 'border-yellow-700', text: 'text-yellow-400' },
  FORWARD_HEAD: { label: 'Forward Head', bg: 'bg-orange-900/50', border: 'border-orange-700', text: 'text-orange-400' },
  SHOULDER_TILT: { label: 'Shoulder Tilt', bg: 'bg-orange-900/50', border: 'border-orange-700', text: 'text-orange-400' },
  SLOUCHING: { label: 'Slouching', bg: 'bg-red-900/50', border: 'border-red-700', text: 'text-red-400' },
  // Wellness
  ATTENTION: { label: 'Attention', bg: 'bg-yellow-900/50', border: 'border-yellow-700', text: 'text-yellow-400' },
  TAKE_ACTION: { label: 'Take Action', bg: 'bg-red-900/50', border: 'border-red-700', text: 'text-red-400' },
  // Distance
  SAFE: { label: 'Safe', bg: 'bg-green-900/50', border: 'border-green-700', text: 'text-green-400' },
  WARNING: { label: 'Warning', bg: 'bg-yellow-900/50', border: 'border-yellow-700', text: 'text-yellow-400' },
  TOO_CLOSE: { label: 'Too Close', bg: 'bg-red-900/50', border: 'border-red-700', text: 'text-red-400' },
  // Eye fatigue
  LOW: { label: 'Low Risk', bg: 'bg-green-900/50', border: 'border-green-700', text: 'text-green-400' },
  MEDIUM: { label: 'Medium Risk', bg: 'bg-yellow-900/50', border: 'border-yellow-700', text: 'text-yellow-400' },
  HIGH: { label: 'High Risk', bg: 'bg-red-900/50', border: 'border-red-700', text: 'text-red-400' },
  // Default
  UNKNOWN: { label: 'Unknown', bg: 'bg-gray-800', border: 'border-gray-600', text: 'text-gray-400' },
}

/**
 * @param {{ status: string, size?: 'sm'|'md'|'lg', className?: string }} props
 */
export default function StatusBadge({ status = 'UNKNOWN', size = 'sm', className = '' }) {
  const config = STATUS_CONFIG[status] || STATUS_CONFIG.UNKNOWN

  const sizeClasses = {
    sm: 'text-xs px-2 py-0.5',
    md: 'text-sm px-3 py-1',
    lg: 'text-base px-4 py-1.5',
  }

  return (
    <span
      className={`inline-flex items-center font-semibold rounded-full border ${config.bg} ${config.border} ${config.text} ${sizeClasses[size]} ${className}`}
    >
      <span
        className={`w-1.5 h-1.5 rounded-full mr-1.5 ${config.text.replace('text-', 'bg-')}`}
      />
      {config.label}
    </span>
  )
}
