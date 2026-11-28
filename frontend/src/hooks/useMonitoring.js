import { useCallback, useEffect, useRef, useState } from 'react'
import wsService from '../services/websocket.js'
import { startMonitoring as apiStart, stopMonitoring as apiStop } from '../services/api.js'

function cameraError(error) {
  if (error?.name === 'NotAllowedError' || error?.name === 'SecurityError') {
    return 'Camera permission was denied. Allow camera access in your browser and try again.'
  }
  if (error?.name === 'NotFoundError' || error?.name === 'OverconstrainedError') {
    return 'The selected camera is unavailable. Choose another camera in Settings.'
  }
  if (error?.name === 'NotReadableError') {
    return 'The camera is busy in another application. Close that application and try again.'
  }
  return error?.message || 'Unable to start the camera.'
}

export function useMonitoring() {
  const [isMonitoring, setIsMonitoring] = useState(false)
  const [isConnected, setIsConnected] = useState(false)
  const [latestFrame, setLatestFrame] = useState(null)
  const [sessionId, setSessionId] = useState(null)
  const [sessionSeconds, setSessionSeconds] = useState(0)
  const [error, setError] = useState('')
  const [isStarting, setIsStarting] = useState(false)
  const [isStopping, setIsStopping] = useState(false)
  const videoRef = useRef(null)
  const canvasRef = useRef(document.createElement('canvas'))
  const streamRef = useRef(null)
  const frameTimerRef = useRef(null)
  const clockRef = useRef(null)
  const sessionStartedRef = useRef(null)
  const runningRef = useRef(false)
  const waitingForFrameRef = useRef(false)

  useEffect(() => {
    const handlePageHide = () => {
      streamRef.current?.getTracks().forEach((track) => track.stop())
      streamRef.current = null
      if (runningRef.current) {
        navigator.sendBeacon('/api/monitoring/stop', new Blob([], { type: 'application/json' }))
        runningRef.current = false
      }
    }
    window.addEventListener('pagehide', handlePageHide)
    wsService.onStatusChange((status) => {
      setIsConnected(status === 'connected')
      if (status !== 'connected') waitingForFrameRef.current = false
    })
    wsService.onMessage((message) => {
      if (message.type === 'frame') {
        waitingForFrameRef.current = false
        setLatestFrame(message.data)
        if (message.data.session_duration_sec != null) {
          setSessionSeconds(Math.floor(message.data.session_duration_sec))
        }
      } else if (message.type === 'error') {
        waitingForFrameRef.current = false
        setError(message.message || 'The camera connection reported an error.')
      }
    })
    return () => {
      wsService.onStatusChange(null)
      wsService.onMessage(null)
      window.removeEventListener('pagehide', handlePageHide)
      window.clearInterval(frameTimerRef.current)
      window.clearInterval(clockRef.current)
      streamRef.current?.getTracks().forEach((track) => track.stop())
      wsService.disconnect()
      if (runningRef.current) apiStop().catch(() => {})
    }
  }, [])

  const startMonitoring = useCallback(async (cameraId = '') => {
    setIsStarting(true)
    setError('')
    let stream
    try {
      if (!navigator.mediaDevices?.getUserMedia) {
        throw new Error('This browser does not support local camera access. Use a current browser on localhost.')
      }
      const video = cameraId ? { deviceId: { exact: cameraId }, width: 640, height: 480 } : { width: 640, height: 480 }
      stream = await navigator.mediaDevices.getUserMedia({ video, audio: false })
      streamRef.current = stream
      if (videoRef.current) {
        videoRef.current.srcObject = stream
        await videoRef.current.play()
      }
      const result = await apiStart(cameraId)
      runningRef.current = true
      setSessionId(result.session_id)
      setLatestFrame(null)
      setSessionSeconds(0)
      waitingForFrameRef.current = false
      sessionStartedRef.current = Date.now()
      setIsMonitoring(true)
      wsService.connect()
      frameTimerRef.current = window.setInterval(() => {
        if (waitingForFrameRef.current) return
        const element = videoRef.current
        const canvas = canvasRef.current
        if (!element || element.readyState < 2 || !streamRef.current?.active) return
        canvas.width = 640
        canvas.height = 480
        const context = canvas.getContext('2d')
        context.drawImage(element, 0, 0, canvas.width, canvas.height)
        const image = canvas.toDataURL('image/jpeg', 0.72).split(',')[1]
        waitingForFrameRef.current = wsService.send({ type: 'frame', camera_id: cameraId || 'default', image })
      }, 100)
      clockRef.current = window.setInterval(() => {
        if (sessionStartedRef.current) setSessionSeconds(Math.floor((Date.now() - sessionStartedRef.current) / 1000))
      }, 1000)
      return true
    } catch (failure) {
      stream?.getTracks().forEach((track) => track.stop())
      streamRef.current = null
      if (runningRef.current) {
        await apiStop().catch(() => {})
        runningRef.current = false
      }
      setError(cameraError(failure))
      return false
    } finally {
      setIsStarting(false)
    }
  }, [])

  const stopMonitoring = useCallback(async () => {
    setIsStopping(true)
    setError('')
    window.clearInterval(frameTimerRef.current)
    window.clearInterval(clockRef.current)
    waitingForFrameRef.current = false
    streamRef.current?.getTracks().forEach((track) => track.stop())
    streamRef.current = null
    wsService.disconnect()
    setIsMonitoring(false)
    setIsConnected(false)
    setLatestFrame(null)
    setSessionSeconds(0)
    sessionStartedRef.current = null
    const shouldStopServer = runningRef.current
    runningRef.current = false
    try {
      if (shouldStopServer) await apiStop()
      setSessionId(null)
    } catch (failure) {
      setError(failure.message || 'Monitoring stopped locally, but the session could not be saved.')
    } finally {
      setIsStopping(false)
    }
  }, [])

  return {
    isMonitoring, isConnected, latestFrame, sessionId, sessionSeconds, error,
    isStarting, isStopping, videoRef, startMonitoring, stopMonitoring,
  }
}
