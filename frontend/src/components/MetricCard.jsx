import React from 'react'

/**
 * @param {{
 *   title: string,
 *   value: string|number,
 *   unit?: string,
 *   status?: string,
 *   icon?: React.ReactNode,
 *   subtitle?: string,
 *   className?: string,
 *   loading?: boolean,
 * }} props
 */
export default function MetricCard({
  title,
  value,
  unit = '',
  status,
  icon,
  subtitle,
  className = '',
  loading = false,
}) {
  const statusColors = {
    GOOD: 'text-green-400',
    SAFE: 'text-green-400',
    LOW: 'text-green-400',
    ATTENTION: 'text-yellow-400',
    WARNING: 'text-yellow-400',
    MEDIUM: 'text-yellow-400',
    TAKE_ACTION: 'text-red-400',
    TOO_CLOSE: 'text-red-400',
    HIGH: 'text-red-400',
    UNKNOWN: 'text-gray-400',
  }

  const valueColor = status ? (statusColors[status] || 'text-white') : 'text-white'

  return (
    <div className={`card p-4 flex flex-col gap-2 ${className}`}>
      <div className="flex items-center justify-between">
        <span className="text-sm font-medium text-gray-400">{title}</span>
        {icon && (
          <span className="text-gray-500">{icon}</span>
        )}
      </div>

      {loading ? (
        <div className="h-8 bg-gray-700 rounded animate-pulse w-24" />
      ) : (
        <div className="flex items-baseline gap-1">
          <span className={`text-2xl font-bold ${valueColor}`}>{value ?? '—'}</span>
          {unit && <span className="text-sm text-gray-400">{unit}</span>}
        </div>
      )}

      {subtitle && (
        <p className="text-xs text-gray-500">{subtitle}</p>
      )}
    </div>
  )
}
