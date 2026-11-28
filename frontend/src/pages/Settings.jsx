import { useCallback, useEffect, useState } from 'react'
import { CheckCircle2, ShieldCheck } from 'lucide-react'
import { fetchCalibration, fetchSettings, startCalibration, updateSettings } from '../services/api.js'

const fieldClass = 'mt-1 w-full rounded-lg border border-gray-700 bg-gray-900 px-3 py-2.5 text-white'

export default function Settings({ monitoring }) {
  const [values, setValues] = useState({
    camera_id: '', camera_type: 'unconfirmed',
    posture_warning_duration_sec: 10, distance_warning_cm: 55,
  })
  const [cameras, setCameras] = useState([])
  const [calibration, setCalibration] = useState(null)
  const [knownDistance, setKnownDistance] = useState('')
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)

  const refreshCalibration = useCallback(async () => {
    try { setCalibration(await fetchCalibration()) } catch (failure) { setError(failure.message) }
  }, [])

  useEffect(() => {
    let active = true
    Promise.all([fetchSettings(), navigator.mediaDevices?.enumerateDevices?.() || []])
      .then(([settings, devices]) => {
        if (!active) return
        const videoDevices = devices.filter((device) => device.kind === 'videoinput')
        setCameras(videoDevices)
        setValues({
          ...settings,
          camera_id: settings.camera_id !== 'default' ? settings.camera_id : videoDevices[0]?.deviceId || '',
        })
      })
      .catch((failure) => setError(failure.message))
    refreshCalibration()
    return () => { active = false }
  }, [refreshCalibration])

  useEffect(() => {
    if (!monitoring.isMonitoring) return undefined
    const timer = window.setInterval(refreshCalibration, 1000)
    return () => window.clearInterval(timer)
  }, [monitoring.isMonitoring, refreshCalibration])

  const save = async (updates = values) => {
    setSaving(true)
    setError('')
    try {
      const saved = await updateSettings(updates)
      setValues((current) => ({ ...current, ...saved }))
      setMessage('Preferences saved.')
      return true
    } catch (failure) {
      setError(failure.message)
      return false
    } finally {
      setSaving(false)
    }
  }

  const calibrate = async (kind) => {
    setError('')
    setMessage('')
    if (values.camera_type === 'unconfirmed') {
      setError('Select whether this is a built-in or external camera before calibration.')
      return
    }
    const measuredDistance = Number(knownDistance)
    if (kind === 'distance' && (!Number.isFinite(measuredDistance) || measuredDistance < 30 || measuredDistance > 200)) {
      setError('Measure the distance from the camera lens to your face and enter a value from 30 to 200 cm.')
      return
    }
    const saved = await save()
    if (!saved) return
    if (!monitoring.isMonitoring) {
      const started = await monitoring.startMonitoring(values.camera_id)
      if (!started) return
    }
    try {
      const result = await startCalibration({
        kind,
        camera_id: values.camera_id || 'default',
        camera_type: values.camera_type,
        known_distance_cm: kind === 'distance' ? measuredDistance : undefined,
      })
      setCalibration(result)
      setMessage(kind === 'posture'
        ? 'Sit comfortably upright and hold the position while valid frames are collected.'
        : 'Hold your face at the entered distance while valid frames are collected.')
    } catch (failure) {
      setError(failure.message)
    }
  }

  const progress = monitoring.latestFrame?.calibration?.active
    ? monitoring.latestFrame.calibration
    : calibration?.progress || calibration
  const postureCalibrated = calibration?.posture_calibrated
  const distanceCalibrated = calibration?.distance_cameras?.includes(values.camera_id || 'default')

  return (
    <div className="mx-auto max-w-3xl px-4 py-8 sm:px-6">
      <header className="mb-7">
        <p className="text-sm font-medium uppercase tracking-wide text-indigo-300">Preferences</p>
        <h1 className="mt-1 text-3xl font-semibold">Settings</h1>
        <p className="mt-2 text-gray-400">A few choices for this local monitoring session.</p>
      </header>
      {(error || monitoring.error) && <div role="alert" className="mb-4 rounded-lg border border-red-800 bg-red-950/60 p-3 text-sm text-red-200">{error || monitoring.error}</div>}
      {message && <div role="status" className="mb-4 rounded-lg border border-green-800 bg-green-950/40 p-3 text-sm text-green-200">{message}</div>}

      <section className="space-y-6 rounded-2xl border border-gray-700 bg-gray-800 p-5 sm:p-7">
        <div>
          <h2 className="text-lg font-semibold">Monitoring Preferences</h2>
          <div className="mt-5 grid gap-5 sm:grid-cols-2">
            <label className="text-sm text-gray-300">
              Camera
              <select className={fieldClass} value={values.camera_id} disabled={monitoring.isMonitoring} onChange={(event) => setValues({ ...values, camera_id: event.target.value })}>
                {cameras.length === 0 && <option value="">Default camera</option>}
                {cameras.map((camera, index) => <option key={camera.deviceId} value={camera.deviceId}>{camera.label || `Camera ${index + 1}`}</option>)}
              </select>
            </label>
            <label className="text-sm text-gray-300">
              Camera type
              <select className={fieldClass} value={values.camera_type} disabled={monitoring.isMonitoring} onChange={(event) => setValues({ ...values, camera_type: event.target.value })}>
                <option value="unconfirmed">Choose camera type…</option>
                <option value="builtin">Built-in camera</option>
                <option value="external">External webcam</option>
              </select>
              <span className="mt-1 block text-xs text-gray-500">The browser cannot reliably identify built-in versus external cameras.</span>
            </label>
            <label className="text-sm text-gray-300">
              Posture warning after (seconds)
              <input className={fieldClass} type="number" min="1" max="600" value={values.posture_warning_duration_sec} onChange={(event) => setValues({ ...values, posture_warning_duration_sec: Number(event.target.value) })} />
            </label>
            <label className="text-sm text-gray-300">
              Distance warning boundary (cm)
              <input className={fieldClass} type="number" min="40" max="200" value={values.distance_warning_cm} onChange={(event) => setValues({ ...values, distance_warning_cm: Number(event.target.value) })} />
            </label>
          </div>
          <button className="mt-5 rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold hover:bg-indigo-500 disabled:opacity-50" onClick={() => save()} disabled={saving || monitoring.isMonitoring}>
            {saving ? 'Saving…' : 'Save preferences'}
          </button>
        </div>

        <div className="border-t border-gray-700 pt-5">
          <h2 className="text-lg font-semibold">Calibration</h2>
          <p className="mt-1 text-sm text-gray-400">Calibrations use 30 valid frames and are saved locally.</p>
          {progress?.active && (
            <div className="mt-4 rounded-lg bg-gray-900 p-3">
              <div className="flex justify-between text-sm"><span className="capitalize text-gray-200">{progress.kind} calibration</span><span>{progress.collected}/{progress.required}</span></div>
              <div className="mt-2 h-2 overflow-hidden rounded bg-gray-700"><div className="h-full bg-indigo-400 transition-all" style={{ width: `${Math.min(100, 100 * progress.collected / progress.required)}%` }} /></div>
            </div>
          )}
          <div className="mt-4 grid gap-3 sm:grid-cols-2">
            <button className="flex items-center justify-between rounded-lg border border-gray-600 bg-gray-900 p-4 text-left hover:border-indigo-500 disabled:opacity-50" onClick={() => calibrate('posture')} disabled={saving || Boolean(progress?.active)}>
              <span><span className="block font-medium">Calibrate posture</span><span className="mt-1 block text-xs text-gray-500">Sit in a comfortable upright position.</span></span>
              {postureCalibrated && <CheckCircle2 size={18} className="text-green-400" />}
            </button>
            <div className="rounded-lg border border-gray-600 bg-gray-900 p-4">
              <label className="block text-sm font-medium">Measured camera-to-face distance (cm)
                <input className={fieldClass} type="number" min="30" max="200" value={knownDistance} onChange={(event) => setKnownDistance(event.target.value)} />
              </label>
              <button className="mt-3 w-full rounded-lg border border-gray-600 px-3 py-2 text-sm font-medium hover:border-indigo-500 disabled:opacity-50" onClick={() => calibrate('distance')} disabled={saving || values.camera_type === 'unconfirmed' || Boolean(progress?.active)}>
                Calibrate distance {distanceCalibrated ? '· calibrated' : ''}
              </button>
              <p className="mt-2 text-xs text-gray-500">
                {values.camera_type === 'unconfirmed'
                  ? 'Select a built-in or external camera before calibrating.'
                  : 'Measure from the webcam lens to your face while sitting in your normal position.'}
              </p>
            </div>
          </div>
        </div>

        <div className="border-t border-gray-700 pt-5">
          <h2 className="text-lg font-semibold">Privacy</h2>
          <div className="mt-3 flex items-start gap-3 rounded-lg bg-gray-900 p-4 text-sm">
            <ShieldCheck className="mt-0.5 shrink-0 text-green-400" size={18} />
            <div><p className="text-gray-200">Video is processed locally. Raw video is not stored.</p><p className="mt-1 text-gray-500">Only derived measurements, calibration, preferences, session summaries and alerts are saved in SQLite.</p></div>
          </div>
        </div>
      </section>
    </div>
  )
}
