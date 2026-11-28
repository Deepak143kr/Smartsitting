import React from 'react'
import {
  AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, ReferenceLine,
} from 'recharts'

const CustomTooltip = ({ active, payload, label }) => {
  if (!active || !payload?.length) return null
  return (
    <div className="bg-gray-800 border border-gray-600 rounded-lg px-3 py-2 shadow-lg">
      <p className="text-xs text-gray-400 mb-1">{label}</p>
      {payload.map((p) => (
        <p key={p.dataKey} className="text-sm font-semibold" style={{ color: p.color }}>
          Blink rate: {p.value?.toFixed(1)} /min
        </p>
      ))}
    </div>
  )
}

/**
 * @param {{
 *   data: Array<{session: string, blink_rate: number}>,
 *   loading?: boolean,
 * }} props
 */
export default function EyeChart({ data = [], loading = false }) {
  if (loading) {
    return <div className="h-64 bg-gray-700/30 rounded-xl animate-pulse" />
  }

  if (!data.length) {
    return (
      <div className="h-64 flex items-center justify-center text-gray-500 text-sm">
        No eye data for this period
      </div>
    )
  }

  return (
    <ResponsiveContainer width="100%" height={260}>
      <AreaChart data={data} margin={{ top: 10, right: 20, left: 0, bottom: 5 }}>
        <defs>
          <linearGradient id="blinkGradient" x1="0" y1="0" x2="0" y2="1">
            <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.3} />
            <stop offset="95%" stopColor="#3b82f6" stopOpacity={0} />
          </linearGradient>
        </defs>
        <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
        <XAxis
          dataKey="session"
          tick={{ fill: '#9ca3af', fontSize: 11 }}
          tickLine={false}
          axisLine={{ stroke: '#374151' }}
        />
        <YAxis
          tick={{ fill: '#9ca3af', fontSize: 11 }}
          tickLine={false}
          axisLine={false}
          width={32}
        />
        <Tooltip content={<CustomTooltip />} />
        <ReferenceLine y={15} stroke="#eab308" strokeDasharray="4 4" label={{ value: 'Low risk', fill: '#eab308', fontSize: 10 }} />
        <ReferenceLine y={8} stroke="#ef4444" strokeDasharray="4 4" label={{ value: 'High risk', fill: '#ef4444', fontSize: 10 }} />
        <Area
          type="monotone"
          dataKey="blink_rate"
          stroke="#3b82f6"
          strokeWidth={2}
          fill="url(#blinkGradient)"
          dot={false}
          activeDot={{ r: 4, fill: '#3b82f6' }}
        />
      </AreaChart>
    </ResponsiveContainer>
  )
}
