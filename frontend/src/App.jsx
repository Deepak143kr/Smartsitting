import React from 'react'
import { lazy, Suspense } from 'react'
import { Routes, Route, Navigate } from 'react-router-dom'
import { useMonitoring } from './hooks/useMonitoring.js'
import Navbar from './components/Navbar.jsx'
import PrivateAccess from './components/PrivateAccess.jsx'
import Dashboard from './pages/Dashboard.jsx'
import Settings from './pages/Settings.jsx'

const Analytics = lazy(() => import('./pages/Analytics.jsx'))

export default function App() {
  return (
    <PrivateAccess>
      <MonitoringApp />
    </PrivateAccess>
  )
}

function MonitoringApp() {
  const monitoring = useMonitoring()
  return (
    <div className="min-h-screen bg-gray-900 flex flex-col">
      <video ref={monitoring.videoRef} muted playsInline className="fixed -left-[2000px] h-px w-px" />
      <Navbar isMonitoring={monitoring.isMonitoring} isConnected={monitoring.isConnected} />
      <main className="flex-1 overflow-auto">
        <Routes>
          <Route path="/" element={<Dashboard monitoring={monitoring} />} />
          <Route path="/analytics" element={<Suspense fallback={<div className="p-8 text-gray-400">Loading analytics…</div>}><Analytics /></Suspense>} />
          <Route path="/settings" element={<Settings monitoring={monitoring} />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </div>
  )
}
