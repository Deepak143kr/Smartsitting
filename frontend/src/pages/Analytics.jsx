import { useEffect, useState } from 'react'
import {
  CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { fetchAnalytics } from '../services/api.js'

const periods = [
  { id: 'today', label: 'Today' },
  { id: 'weekly', label: 'Last 7 Days' },
  { id: 'monthly', label: 'Last 30 Days' },
]
const card = 'rounded-xl border border-gray-700 bg-gray-800 p-4'

function Summary({ label, value, unit = '' }) {
  return <div className={card}><p className="text-sm text-gray-400">{label}</p><p className="mt-2 text-2xl font-semibold">{value == null ? '—' : `${value}${unit}`}</p></div>
}

function Trend({ title, data, dataKey, color, unit }) {
  return (
    <section className={card}>
      <h2 className="mb-4 font-medium">{title}</h2>
      {data.length === 0 ? <p className="py-12 text-center text-sm text-gray-500">No historical data for this period.</p> : (
        <div className="h-56">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={data}>
              <CartesianGrid stroke="#374151" strokeDasharray="3 3" />
              <XAxis dataKey="date" tickFormatter={(value) => new Date(value).toLocaleDateString()} stroke="#9ca3af" />
              <YAxis stroke="#9ca3af" unit={unit} />
              <Tooltip labelFormatter={(value) => new Date(value).toLocaleString()} contentStyle={{ background: '#111827', borderColor: '#374151' }} />
              <Line type="monotone" dataKey={dataKey} stroke={color} strokeWidth={2} dot={{ r: 3 }} connectNulls />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}
    </section>
  )
}

export default function Analytics() {
  const [period, setPeriod] = useState('today')
  const [data, setData] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    setError('')
    fetchAnalytics(period)
      .then((result) => { if (active) setData(result) })
      .catch((failure) => { if (active) setError(failure.message) })
    return () => { active = false }
  }, [period])

  const empty = !data || data.sessions === 0
  const hours = data ? Math.round(data.total_work_seconds / 360) / 10 : null
  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6">
      <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <div><p className="text-sm font-medium uppercase tracking-wide text-indigo-300">History</p><h1 className="mt-1 text-3xl font-semibold">Analytics</h1><p className="mt-2 text-gray-400">Summaries from completed monitoring sessions only.</p></div>
        <div className="flex rounded-lg border border-gray-700 bg-gray-800 p-1" role="group" aria-label="Analytics period">
          {periods.map((option) => <button key={option.id} className={`rounded-md px-3 py-2 text-sm ${period === option.id ? 'bg-indigo-600 text-white' : 'text-gray-400 hover:text-white'}`} onClick={() => setPeriod(option.id)}>{option.label}</button>)}
        </div>
      </header>
      {error && <div role="alert" className="mb-5 rounded-lg border border-red-800 bg-red-950/60 p-3 text-red-200">{error}</div>}
      {empty && !error ? (
        <section className={`${card} py-16 text-center`}>
          <h2 className="text-lg font-semibold">No session history yet</h2>
          <p className="mx-auto mt-2 max-w-lg text-sm text-gray-400">Analytics will appear after you complete a monitoring session. SmartSitting does not add demo or simulated measurements.</p>
        </section>
      ) : data && (
        <>
          <section className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <Summary label="Average posture score" value={data.average_posture_score == null ? null : Math.round(data.average_posture_score)} unit={data.average_posture_score == null ? '' : '/100'} />
            <Summary label="Good-posture samples" value={data.good_posture_percent == null ? null : `${Math.round(data.good_posture_percent)}%`} />
            <Summary label="Poor-posture duration" value={Math.round(data.poor_posture_duration_seconds / 60)} unit=" min" />
            <Summary label="Posture warnings" value={data.posture_warnings} />
            <Summary label="Blink count / rate" value={`${data.blink_count} / ${Math.round(data.blink_rate)}`} unit=" / min" />
            <Summary label="Prolonged eye closures" value={data.prolonged_closures} />
            <Summary label="Eye alerts" value={data.eye_alerts} />
            <Summary label="Approx. average distance" value={data.average_distance_cm == null ? null : Math.round(data.average_distance_cm)} unit={data.average_distance_cm == null ? '' : ' cm'} />
            <Summary label="Approx. min / max distance" value={data.minimum_distance_cm == null ? null : `${Math.round(data.minimum_distance_cm)} / ${Math.round(data.maximum_distance_cm)} cm`} />
            <Summary label="Time TOO_CLOSE" value={Math.round(data.too_close_duration_seconds / 60)} unit=" min" />
            <Summary label="Distance warnings" value={data.distance_warnings} />
            <Summary label="Sessions / work time" value={`${data.sessions} / ${hours}`} unit=" h" />
            <Summary label="Average session" value={Math.round(data.average_session_seconds / 60)} unit=" min" />
            <Summary label="Break suggestions" value={data.breaks} />
            <Summary label="Total alerts" value={data.alerts} />
          </section>
          <section className="mt-5 grid gap-4 lg:grid-cols-2">
            <Trend title="Posture score trend" data={data.posture_trend || []} dataKey="score" color="#818cf8" unit="" />
            <Trend title="Approximate distance trend" data={data.distance_trend || []} dataKey="distance_cm" color="#34d399" unit=" cm" />
          </section>
          <section className={`${card} mt-4`}>
            <h2 className="font-medium">Eye Fatigue Risk Indicator trend</h2>
            <p className="mt-2 text-sm text-gray-400">{(data.fatigue_risk_trend || []).length === 0 ? 'No historical eye-risk data.' : data.fatigue_risk_trend.map((item) => `${new Date(item.date).toLocaleDateString()}: ${item.risk || 'UNKNOWN'}`).join(' · ')}</p>
          </section>
        </>
      )}
    </div>
  )
}
