import React from 'react'
import { Camera, CameraOff, Wifi, WifiOff, Users } from 'lucide-react'

/**
 * @param {{
 *   isMonitoring: boolean,
 *   isConnected: boolean,
 *   faceDetected?: boolean,
 *   poseDetected?: boolean,
 *   multipleFaces?: boolean,
 *   latestFrame?: Object,
 * }} props
 */
export default function WebcamFeed({ isMonitoring, isConnected, faceDetected, poseDetected, multipleFaces, latestFrame }) {
  return (
    <div className="card overflow-hidden relative bg-gray-950" style={{ minHeight: 280 }}>
      {isMonitoring && latestFrame?.preview_jpeg ? (
        <div className="relative w-full h-full">
          <img
            src={`data:image/jpeg;base64,${latestFrame.preview_jpeg}`}
            alt="Locally processed camera preview with landmark overlays"
            className="w-full h-full object-contain"
            style={{ minHeight: 280, maxHeight: 400 }}
          />
          {/* Overlay */}
          <div className="absolute top-2 left-2 flex flex-col gap-1">
            <div className="bg-black/70 rounded-md px-2 py-1 flex items-center gap-1.5">
              <div className="w-2 h-2 rounded-full bg-red-500 animate-pulse" />
              <span className="text-xs text-white font-medium">LIVE</span>
            </div>
            {multipleFaces && (
              <div className="bg-yellow-900/80 border border-yellow-700 rounded-md px-2 py-1 flex items-center gap-1.5">
                <Users size={12} className="text-yellow-400" />
                <span className="text-xs text-yellow-300">Multiple faces</span>
              </div>
            )}
          </div>

          {/* Detection status overlay */}
          <div className="absolute bottom-2 left-2 flex gap-1.5">
            <div className={`text-xs px-2 py-0.5 rounded-full ${faceDetected ? 'bg-green-900/80 text-green-400' : 'bg-gray-900/80 text-gray-400'}`}>
              {faceDetected ? '👁 Face' : 'No face'}
            </div>
            <div className={`text-xs px-2 py-0.5 rounded-full ${poseDetected ? 'bg-green-900/80 text-green-400' : 'bg-gray-900/80 text-gray-400'}`}>
              {poseDetected ? '🧍 Pose' : 'No pose'}
            </div>
          </div>
        </div>
      ) : (
        /* Placeholder when not monitoring */
        <div className="flex flex-col items-center justify-center h-full py-16 px-6 text-center" style={{ minHeight: 280 }}>
          <div className={`rounded-full p-5 mb-4 ${isMonitoring ? 'bg-indigo-900/40' : 'bg-gray-800'}`}>
            {isMonitoring ? (
              <Wifi size={40} className="text-indigo-400" />
            ) : (
              <CameraOff size={40} className="text-gray-600" />
            )}
          </div>
          <h3 className="text-base font-semibold text-gray-300 mb-1">
            {isMonitoring ? 'Waiting for camera frames…' : 'Camera Inactive'}
          </h3>
          <p className="text-sm text-gray-500">
            {isMonitoring
              ? (isConnected ? 'Waiting for the local landmark analysis preview.' : 'The local camera connection is reconnecting.')
              : 'Press Start Monitoring to begin real-time analysis.'}
          </p>
          {isMonitoring && (
            <div className="mt-4 flex items-center gap-2 text-xs text-indigo-400">
              <div className="w-2 h-2 rounded-full bg-indigo-400 animate-pulse" />
              <span>Frames are processed locally and not stored</span>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
