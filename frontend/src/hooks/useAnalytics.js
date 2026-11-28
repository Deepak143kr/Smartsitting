import { useState, useCallback, useRef } from 'react'
import { fetchAnalytics } from '../services/api.js'

/**
 * Custom hook for fetching and managing analytics data
 */
export function useAnalytics() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [period, setPeriod] = useState('today')
  const abortRef = useRef(null)

  const fetchData = useCallback(async (newPeriod) => {
    const p = newPeriod || period
    if (abortRef.current) abortRef.current.abort()
    const controller = new AbortController()
    abortRef.current = controller

    setLoading(true)
    setError(null)
    setPeriod(p)

    try {
      const result = await fetchAnalytics(p)
      if (!controller.signal.aborted) {
        setData(result)
      }
    } catch (err) {
      if (!controller.signal.aborted) {
        setError(err.message || 'Failed to fetch analytics')
      }
    } finally {
      if (!controller.signal.aborted) {
        setLoading(false)
      }
    }
  }, [period])

  const refresh = useCallback(() => {
    fetchData(period)
  }, [fetchData, period])

  return { data, loading, error, period, fetchData, refresh }
}
