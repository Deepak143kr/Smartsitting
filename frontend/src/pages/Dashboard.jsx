import { useEffect, useState } from 'react'
import { Camera, CameraOff, CircleAlert, Eye, Move3d, Ruler } from 'lucide-react'
import { dismissAlert, fetchSettings, updateSettings } from '../services/api.js'

const card = 'rounded-2xl border border-gray-700 bg-gray-800 p-5'

function Metric({ label, value, note, color = 'text-white' }) {
  return (
    <div className={card}>
      <p className="text-sm text-gray-400">{label}</p>
      <p className={`mt-2 text-2xl font-semibold ${color}`}>{value ?? '—'}</p>
      {note && <p className="mt-1 text-xs text-gray-500">{note}</p>}
    </div>
  )
}

function timeText(seconds = 0) {
  const mins = Math.floor(seconds / 60)
  return `${String(Math.floor(mins / 60)).padStart(2, '0')}:${String(mins % 60).padStart(2, '0')}:${String(seconds % 60).padStart(2, '0')}`
}

export default function Dashboard({ monitoring }) {
  const [cameras, setCameras] = useState([])
  const [cameraId, setCameraId] = useState('')
  const [cameraType, setCameraType] = useState('unconfirmed')
  const [alerts, setAlerts] = useState([])
  const [pageError, setPageError] = useState('')
  const frame = monitoring.latestFrame

  useEffect(() => {
    if (!frame?.alerts?.length) return
    setAlerts((current) => {
      const known = new Set(current.map((alert) => alert.id || `${alert.alert_type}-${alert.timestamp}`))
      const added = frame.alerts.filter((alert) => !known.has(alert.id || `${alert.alert_type}-${alert.timestamp}`))
      return [...current, ...added].slice(-6)
    })
  }, [frame])

  useEffect(() => {
    let active = true
    Promise.all([navigator.mediaDevices?.enumerateDevices?.() || [], fetchSettings()])
      .then(([devices, preferences]) => {
        if (!active) return
        const videoDevices = devices.filter((device) => device.kind === 'videoinput')
        setCameras(videoDevices)
        setCameraId(preferences.camera_id !== 'default' ? preferences.camera_id : videoDevices[0]?.deviceId || '')
        setCameraType(preferences.camera_type)
      })
      .catch((error) => setPageError(error.message))
    return () => { active = false }
  }, [])

  const chooseCamera = async (value) => {
    setCameraId(value)
    setPageError('')
    try {
      await updateSettings({ camera_id: value })
    } catch (error) {
      setPageError(error.message)
    }
  }

  const start = () => {
    if (cameraType === 'unconfirmed') {
      setPageError('Confirm whether this is a built-in or external camera in Settings before monitoring.')
      return
    }
    monitoring.startMonitoring(cameraId)
  }

  const posture = frame?.posture
  const eye = frame?.eye
  const distance = frame?.distance
  const calibrated = frame?.calibration

  return (
    <div className="mx-auto w-full max-w-7xl px-4 py-8 sm:px-6">
      <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-sm font-medium uppercase tracking-wide text-indigo-300">Live monitor</p>
          <h1 className="mt-1 text-3xl font-semibold text-white">SmartSitting</h1>
          <p className="mt-2 text-gray-400">Rule-based posture, eye behaviour and approximate distance monitoring.</p>
        </div>
        <div className="flex items-center gap-3">
          <span className={`inline-flex items-center gap-2 rounded-full border px-3 py-2 text-sm ${monitoring.isMonitoring ? 'border-green-700 bg-green-950 text-green-300' : 'border-gray-700 bg-gray-800 text-gray-400'}`}>
            <span className={`h-2 w-2 rounded-full ${monitoring.isMonitoring ? 'animate-pulse bg-green-400' : 'bg-gray-500'}`} />
            Camera {monitoring.isMonitoring ? 'active' : 'inactive'}
          </span>
          {monitoring.isMonitoring ? (
            <button className="rounded-lg bg-red-600 px-5 py-3 font-semibold hover:bg-red-500 disabled:opacity-50" onClick={monitoring.stopMonitoring} disabled={monitoring.isStopping}>
              {monitoring.isStopping ? 'Stopping…' : 'Stop monitoring'}
            </button>
          ) : (
            <button className="rounded-lg bg-indigo-600 px-5 py-3 font-semibold hover:bg-indigo-500 disabled:opacity-50" onClick={start} disabled={monitoring.isStarting || cameraType === 'unconfirmed'}>
              {monitoring.isStarting ? 'Starting…' : 'Start monitoring'}
            </button>
          )}
        </div>
      </header>

      <div role="note" className="mb-5 rounded-xl border border-amber-800 bg-amber-950/40 p-4 text-sm text-amber-100">
        Cloud privacy: when monitoring starts, camera frames are sent over HTTPS to this hosted server for live analysis.
        Raw frames are not saved by the app, but derived metrics and session summaries are stored here.
      </div>

      {(monitoring.error || pageError) && (
        <div role="alert" className="mb-5 rounded-xl border border-red-800 bg-red-950/60 p-4 text-red-200">
          {monitoring.error || pageError}
          <button className="ml-4 underline" onClick={() => setPageError('')}>Dismiss</button>
        </div>
      )}

      <div className="grid gap-5 lg:grid-cols-[1.55fr_1fr]">
        <section className={`${card} p-3 sm:p-4`} aria-label="Camera preview">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-3 px-1">
            <div className="flex items-center gap-2 text-sm font-medium text-gray-200">
              {monitoring.isMonitoring ? <Camera className="text-green-400" size={18} /> : <CameraOff className="text-gray-500" size={18} />}
              Local camera preview
            </div>
            <div className="flex items-center gap-3 text-xs text-gray-400">
              <span>{monitoring.isConnected ? 'Live analysis connected' : monitoring.isMonitoring ? 'Connecting…' : 'Not streaming'}</span>
              <span>{frame?.fps ? `${frame.fps} FPS` : '— FPS'}</span>
            </div>
          </div>
          <div className="flex aspect-video min-h-64 items-center justify-center overflow-hidden rounded-xl bg-gray-950">
            {frame?.preview_jpeg ? (
              <img className="h-full w-full object-contain" src={`data:image/jpeg;base64,${frame.preview_jpeg}`} alt="Locally processed camera preview with landmark overlays" />
            ) : (
              <div className="max-w-sm p-8 text-center">
                <Camera className="mx-auto mb-4 text-gray-600" size={42} />
                <p className="font-medium text-gray-300">{monitoring.isMonitoring ? 'Waiting for camera landmarks…' : 'Camera preview is off'}</p>
                <p className="mt-2 text-sm text-gray-500">The preview appears only while monitoring. Video is processed locally and is not stored.</p>
              </div>
            )}
          </div>
          <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
            <label className="flex items-center gap-2 text-sm text-gray-400">
              Camera
              <select aria-label="Camera" className="rounded-lg border border-gray-700 bg-gray-900 px-3 py-2 text-gray-200 disabled:opacity-60" value={cameraId} onChange={(event) => chooseCamera(event.target.value)} disabled={monitoring.isMonitoring}>
                {cameras.length === 0 && <option value="">Default camera</option>}
                {cameras.map((camera, index) => <option value={camera.deviceId} key={camera.deviceId}>{camera.label || `Camera ${index + 1}`}</option>)}
              </select>
            </label>
            <div className="text-xs text-gray-500">{frame?.face_detected ? 'Face detected' : 'Face not detected'} · {frame?.pose_detected ? 'Upper-body landmarks found' : 'Posture landmarks unavailable'}</div>
          </div>
          {frame?.message && <p className="mt-3 rounded-lg bg-gray-900 px-3 py-2 text-sm text-amber-200">{frame.message}</p>}
        </section>

        <section className="space-y-4">
          <div className={`${card} flex items-center justify-between`}>
            <div>
              <p className="text-sm text-gray-400">Session duration</p>
              <p className="mt-1 font-mono text-3xl font-semibold text-white">{timeText(monitoring.sessionSeconds)}</p>
            </div>
            <div className="rounded-xl bg-indigo-950 p-3 text-indigo-300"><Move3d size={24} /></div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <Metric label="Posture score" value={posture?.score == null ? '—' : `${posture.score}/100`} note={posture?.score == null ? (frame?.calibration?.posture_calibrated ? 'Landmarks unavailable' : 'Calibrate in Settings before scoring') : 'Engineering indicator'} color={posture?.status === 'GOOD' ? 'text-green-300' : 'text-white'} />
            <Metric label="Upper-Body Slouch Detection" value={(posture?.status || 'UNKNOWN').replaceAll('_', ' ')} note="Head and shoulders only" />
            <Metric label="Eye state" value={eye?.eye_state || 'UNKNOWN'} note={eye?.closure_duration_sec ? `Closed ${eye.closure_duration_sec.toFixed(1)} s` : 'No gaze direction is inferred'} color={eye?.eye_state === 'CLOSED' ? 'text-amber-300' : 'text-white'} />
            <Metric label="Blink behaviour" value={`${eye?.blink_count ?? 0} blinks`} note={`${eye?.blink_rate ?? 0} per minute · average interval ${eye?.avg_blink_interval ? `${eye.avg_blink_interval.toFixed(1)} s` : '—'}`} />
            <Metric label="Eye Fatigue Risk Indicator" value={eye?.eye_fatigue_risk || 'UNKNOWN'} note={`${eye?.prolonged_closure_count ?? 0} prolonged closures · behavioural, not medical`} color={eye?.eye_fatigue_risk === 'HIGH' ? 'text-red-300' : 'text-white'} />
            <Metric label="Approximate screen distance" value={distance?.distance_cm == null ? '—' : `${distance.distance_cm} cm`} note={!frame?.calibration?.distance_calibrated ? 'Uncalibrated estimate; calibrate this camera in Settings' : `${distance?.status || 'UNKNOWN'} · calibrated camera-to-face estimate; camera position affects it`} color={distance?.status === 'TOO_CLOSE' ? 'text-red-300' : 'text-white'} />
          </div>
          <div className="grid grid-cols-3 gap-3">
            <Metric label="Distance average" value={distance?.average_cm == null ? '—' : `${distance.average_cm} cm`} />
            <Metric label="Minimum" value={distance?.minimum_cm == null ? '—' : `${distance.minimum_cm} cm`} />
            <Metric label="Maximum" value={distance?.maximum_cm == null ? '—' : `${distance.maximum_cm} cm`} />
          </div>
          {!monitoring.isMonitoring && cameraType === 'unconfirmed' && (
            <p className="rounded-lg border border-amber-800 bg-amber-950/40 p-3 text-sm text-amber-200">Confirm the camera type in Settings before starting.</p>
          )}
          {monitoring.isMonitoring && (
            <p className="flex items-center gap-2 text-xs text-gray-500"><Ruler size={14} /> Posture calibration: {calibrated?.active ? `${calibrated.collected}/${calibrated.required} frames` : 'see Settings'}</p>
          )}
        </section>
      </div>

      {alerts.length > 0 && (
        <section className="mt-5 space-y-2" aria-label="Alerts">
          {alerts.map((alert, index) => (
            <div key={`${alert.alert_type}-${alert.timestamp}-${index}`} className="flex items-center justify-between rounded-xl border border-amber-800 bg-amber-950/40 px-4 py-3 text-sm text-amber-100">
              <span className="flex items-center gap-2"><CircleAlert size={16} />{alert.message}</span>
              <button className="ml-3 text-amber-300 underline" onClick={() => {
                setAlerts((items) => items.filter((item) => item !== alert))
                if (alert.id) dismissAlert(alert.id).catch((failure) => setPageError(failure.message))
              }} aria-label="Dismiss reminder">Dismiss</button>
            </div>
          ))}
        </section>
      )}
      {frame?.recommendations?.length > 0 && (
        <section className="mt-5 rounded-xl border border-gray-700 bg-gray-800/70 p-4">
          <h2 className="mb-2 flex items-center gap-2 text-sm font-semibold text-gray-200"><Eye size={16} /> Gentle suggestions</h2>
          <ul className="space-y-1 text-sm text-gray-400">{frame.recommendations.map((item) => <li key={item}>• {item}</li>)}</ul>
        </section>
      )}
    </div>
  )
}
