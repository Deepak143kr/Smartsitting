async function request(path, options = {}) {
  let response
  try {
    response = await fetch(path.startsWith('/api') ? path : `/api${path}`, {
      headers: { 'Content-Type': 'application/json', ...options.headers },
      ...options,
    })
  } catch {
    throw new Error('Cannot reach SmartSitting backend. Start the backend and try again.')
  }
  if (!response.ok) {
    let message = `Request failed (${response.status}).`
    try {
      const body = await response.json()
      if (typeof body.detail === 'string') message = body.detail
      else if (typeof body.message === 'string') message = body.message
    } catch {
      // Keep the readable HTTP fallback.
    }
    throw new Error(message)
  }
  return response.status === 204 ? null : response.json()
}

export const startMonitoring = (cameraId) =>
  request('/monitoring/start', { method: 'POST', body: JSON.stringify({ camera_id: cameraId }) })
export const stopMonitoring = () => request('/monitoring/stop', { method: 'POST' })
export const fetchCurrentStatus = () => request('/monitoring/current')
export const fetchSessions = () => request('/sessions')
export const fetchSession = (id) => request(`/sessions/${id}`)
export const fetchAnalytics = (period = 'today') => request(`/analytics/${period}`)
export const fetchAlerts = (limit = 50) => request(`/alerts?limit=${limit}`)
export const dismissAlert = (id) => request(`/alerts/${id}/dismiss`, { method: 'POST' })
export const fetchSettings = () => request('/settings')
export const updateSettings = (data) => request('/settings', { method: 'PUT', body: JSON.stringify(data) })
export const fetchCalibration = () => request('/calibration')
export const startCalibration = (data) =>
  request('/calibration', { method: 'POST', body: JSON.stringify(data) })
