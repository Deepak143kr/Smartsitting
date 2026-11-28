import React from 'react'
import { NavLink } from 'react-router-dom'
import { Monitor, BarChart2, Settings, Eye } from 'lucide-react'

const navLinks = [
  { to: '/', label: 'Monitor', icon: Monitor },
  { to: '/analytics', label: 'Analytics', icon: BarChart2 },
  { to: '/settings', label: 'Settings', icon: Settings },
]

/**
 * @param {{ isMonitoring: boolean, isConnected: boolean }} props
 */
export default function Navbar({ isMonitoring = false, isConnected = false }) {
  return (
    <nav className="bg-gray-800 border-b border-gray-700 px-4 py-3 flex items-center justify-between sticky top-0 z-50 shadow-lg">
      {/* Logo / Brand */}
      <div className="flex items-center gap-2">
        <div className="bg-indigo-600 rounded-lg p-1.5">
          <Eye size={20} className="text-white" />
        </div>
        <div>
          <span className="text-lg font-bold text-white tracking-tight">SmartSitting</span>
          <span className="text-xs text-gray-400 ml-2 hidden sm:inline">Posture & Wellness Monitor</span>
        </div>
      </div>

      {/* Navigation Links */}
      <div className="flex items-center gap-1">
        {navLinks.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            end={to === '/'}
            className={({ isActive }) =>
              `flex items-center gap-2 px-3 py-2 rounded-lg text-sm font-medium transition-colors duration-150 ${
                isActive
                  ? 'bg-indigo-600 text-white'
                  : 'text-gray-400 hover:text-white hover:bg-gray-700'
              }`
            }
          >
            <Icon size={16} />
            <span className="hidden sm:inline">{label}</span>
          </NavLink>
        ))}
      </div>

      {/* Status Indicators */}
      <div className="flex items-center gap-3">
        {/* WebSocket status */}
        <div className="flex items-center gap-1.5" title={isConnected ? 'Live feed connected' : 'Not connected'}>
          <div
            className={`w-2 h-2 rounded-full ${
              isConnected ? 'bg-green-400 animate-pulse' : 'bg-gray-500'
            }`}
          />
          <span className="text-xs text-gray-400 hidden md:inline">
            {isConnected ? 'Live' : 'Offline'}
          </span>
        </div>

        {/* Monitoring active badge */}
        {isMonitoring && (
          <div className="flex items-center gap-1.5 bg-green-900/40 border border-green-700 text-green-400 text-xs font-medium px-2.5 py-1 rounded-full">
            <div className="w-1.5 h-1.5 rounded-full bg-green-400 animate-pulse" />
            <span className="hidden sm:inline">Monitoring</span>
          </div>
        )}
      </div>
    </nav>
  )
}
