import React, { useState, useEffect, useCallback } from 'react'
import { X, AlertTriangle, AlertCircle, Info } from 'lucide-react'

const SEVERITY_CONFIG = {
  HIGH: {
    bg: 'bg-red-900/60',
    border: 'border-red-700',
    text: 'text-red-300',
    icon: AlertCircle,
    iconColor: 'text-red-400',
  },
  MEDIUM: {
    bg: 'bg-yellow-900/60',
    border: 'border-yellow-700',
    text: 'text-yellow-300',
    icon: AlertTriangle,
    iconColor: 'text-yellow-400',
  },
  LOW: {
    bg: 'bg-blue-900/60',
    border: 'border-blue-700',
    text: 'text-blue-300',
    icon: Info,
    iconColor: 'text-blue-400',
  },
}

/**
 * Individual alert item
 */
function AlertItem({ alert, onDismiss }) {
  const [visible, setVisible] = useState(true)
  const config = SEVERITY_CONFIG[alert.severity] || SEVERITY_CONFIG.LOW

  useEffect(() => {
    const timer = setTimeout(() => {
      setVisible(false)
      setTimeout(() => onDismiss(alert.id), 300)
    }, 10000)
    return () => clearTimeout(timer)
  }, [alert.id, onDismiss])

  const handleDismiss = () => {
    setVisible(false)
    setTimeout(() => onDismiss(alert.id), 300)
  }

  const Icon = config.icon

  return (
    <div
      className={`flex items-start gap-3 px-4 py-3 rounded-lg border ${config.bg} ${config.border} transition-all duration-300 ${
        visible ? 'opacity-100 translate-y-0' : 'opacity-0 -translate-y-2'
      }`}
    >
      <Icon size={16} className={`mt-0.5 flex-shrink-0 ${config.iconColor}`} />
      <div className="flex-1 min-w-0">
        <p className={`text-sm font-medium ${config.text}`}>{alert.message}</p>
        {alert.timestamp && (
          <p className="text-xs text-gray-500 mt-0.5">
            {new Date(alert.timestamp).toLocaleTimeString()}
          </p>
        )}
      </div>
      <button
        onClick={handleDismiss}
        className="text-gray-500 hover:text-gray-300 transition-colors flex-shrink-0"
        aria-label="Dismiss alert"
      >
        <X size={14} />
      </button>
    </div>
  )
}

/**
 * @param {{
 *   alerts: import('../types').AlertData[],
 *   onDismiss?: (id: string) => void,
 *   className?: string,
 * }} props
 */
export default function AlertBanner({ alerts = [], onDismiss, className = '' }) {
  const [localAlerts, setLocalAlerts] = useState([])

  useEffect(() => {
    if (!alerts) return
    setLocalAlerts((prev) => {
      const prevIds = new Set(prev.map((a) => a.id))
      const newOnes = alerts.filter((a) => !prevIds.has(a.id) && !a.dismissed)
      return [...prev.filter((a) => !a.dismissed), ...newOnes]
    })
  }, [alerts])

  const handleDismiss = useCallback((id) => {
    setLocalAlerts((prev) => prev.filter((a) => a.id !== id))
    if (onDismiss) onDismiss(id)
  }, [onDismiss])

  if (localAlerts.length === 0) return null

  return (
    <div className={`space-y-2 ${className}`}>
      {localAlerts.slice(0, 5).map((alert) => (
        <AlertItem key={alert.id} alert={alert} onDismiss={handleDismiss} />
      ))}
    </div>
  )
}
