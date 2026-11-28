import React, { useState } from 'react'
import { X, ChevronRight, CheckCircle, AlertCircle } from 'lucide-react'
import { startCalibration } from '../services/api.js'

const STEPS = [
  {
    id: 'posture',
    title: 'Posture Calibration',
    subtitle: 'Step 1 of 2',
    instructions: [
      'Sit up straight with your back against the chair.',
      'Look directly at the screen at eye level.',
      'Keep your shoulders relaxed and level.',
      'Place feet flat on the floor.',
      'Calibrate collects 30 valid camera frames.',
    ],
    icon: '🧍',
  },
  {
    id: 'distance',
    title: 'Distance Calibration',
    subtitle: 'Step 2 of 2',
    instructions: [
      'Sit at your normal comfortable distance from the selected camera.',
      'Measure from the webcam lens to your face.',
      'Enter the measurement in centimetres below.',
      'Calibrate collects 30 valid camera frames.',
    ],
    icon: '📏',
  },
]

/**
 * @param {{
 *   onClose: () => void,
 *   onComplete?: () => void,
 *   cameraId?: string,
 *   cameraType?: string,
 *   isMonitoring?: boolean,
 * }} props
 */
export default function CalibrationModal({ onClose, onComplete, cameraId = 'default', cameraType = 'unconfirmed', isMonitoring = false }) {
  const [step, setStep] = useState(0)
  const [distance, setDistance] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [success, setSuccess] = useState(null)

  const currentStep = STEPS[step]

  async function handleCapture() {
    setLoading(true)
    setError(null)
    setSuccess(null)
    try {
      if (!isMonitoring) throw new Error('Start monitoring to stream camera frames for calibration.')
      const measuredDistance = Number(distance)
      if (currentStep.id === 'distance' && (!Number.isFinite(measuredDistance) || measuredDistance < 30 || measuredDistance > 200)) {
        throw new Error('Measure from the camera lens to your face and enter a value from 30 to 200 cm.')
      }
      await startCalibration({
        kind: currentStep.id,
        camera_id: cameraId,
        camera_type: cameraType,
        known_distance_cm: currentStep.id === 'distance' ? measuredDistance : undefined,
      })
      setSuccess('Calibration started. Keep the requested position while 30 valid frames are collected.')
      if (onComplete) onComplete()
    } catch (err) {
      setError(err.message || 'Calibration failed. Ensure monitoring is active.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm">
      <div className="bg-gray-800 border border-gray-700 rounded-2xl shadow-2xl w-full max-w-md fade-in">
        {/* Header */}
        <div className="flex items-center justify-between p-5 border-b border-gray-700">
          <div>
            <h2 className="text-lg font-bold text-white">{currentStep.title}</h2>
            <p className="text-xs text-gray-400 mt-0.5">{currentStep.subtitle}</p>
          </div>
          <button
            onClick={onClose}
            className="text-gray-500 hover:text-gray-300 transition-colors p-1"
            aria-label="Close modal"
          >
            <X size={20} />
          </button>
        </div>

        {/* Progress */}
        <div className="px-5 pt-4">
          <div className="flex gap-2">
            {STEPS.map((s, i) => (
              <div
                key={s.id}
                className={`flex-1 h-1.5 rounded-full transition-colors ${
                  i <= step ? 'bg-indigo-500' : 'bg-gray-700'
                }`}
              />
            ))}
          </div>
        </div>

        {/* Body */}
        <div className="p-5 space-y-4">
          <div className="text-4xl text-center py-2">{currentStep.icon}</div>

          <ul className="space-y-2">
            {currentStep.instructions.map((inst, i) => (
              <li key={i} className="flex items-start gap-2 text-sm text-gray-300">
                <ChevronRight size={14} className="text-indigo-400 mt-0.5 flex-shrink-0" />
                {inst}
              </li>
            ))}
          </ul>

          {/* Distance input for step 2 */}
          {currentStep.id === 'distance' && (
            <div>
              <label className="label">Measured camera-to-face distance (cm)</label>
              <input
                type="number"
                min={30}
                max={200}
                value={distance}
                onChange={(e) => setDistance(Number(e.target.value))}
                className="input-field"
              />
              <p className="text-xs text-gray-500 mt-1">Distance is approximate; enter a measured reference.</p>
            </div>
          )}

          {/* Error / Success */}
          {error && (
            <div className="flex items-center gap-2 bg-red-900/40 border border-red-700 rounded-lg px-3 py-2 text-sm text-red-400">
              <AlertCircle size={14} />
              {error}
            </div>
          )}
          {success && (
            <div className="flex items-center gap-2 bg-green-900/40 border border-green-700 rounded-lg px-3 py-2 text-sm text-green-400">
              <CheckCircle size={14} />
              {success}
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="flex gap-3 p-5 border-t border-gray-700">
          <button onClick={onClose} className="btn-secondary flex-1">
            Cancel
          </button>
          <button
            onClick={handleCapture}
            disabled={loading}
            className="btn-primary flex-1"
          >
            {loading ? 'Starting…' : currentStep.id === 'posture' ? 'Start posture calibration' : 'Start distance calibration'}
          </button>
        </div>
      </div>
    </div>
  )
}
