import { useEffect, useState } from 'react'

async function readResponse(response) {
  const body = await response.json()
  if (!response.ok) throw new Error(body.detail || `Request failed (${response.status}).`)
  return body
}

export default function PrivateAccess({ children }) {
  const [status, setStatus] = useState('checking')
  const [inputMode, setInputMode] = useState('pin')
  const [credential, setCredential] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const checkAccess = async () => {
    setStatus('checking')
    setError('')
    try {
      const result = await readResponse(await fetch('/api/auth/status', { credentials: 'same-origin' }))
      setInputMode(result.credential_type || 'pin')
      setStatus(result.authenticated ? 'authenticated' : 'locked')
    } catch (failure) {
      setError(failure.message)
      setStatus('unavailable')
    }
  }

  useEffect(() => {
    checkAccess()
  }, [])

  const login = async (event) => {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      const result = await readResponse(await fetch('/api/auth/login', {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(inputMode === 'pin' ? { pin: credential } : { password: credential }),
      }))
      if (result.authenticated) setStatus('authenticated')
    } catch (failure) {
      setError(failure.message)
    } finally {
      setBusy(false)
    }
  }

  const logout = async () => {
    setBusy(true)
    setError('')
    try {
      const stopResponse = await fetch('/api/monitoring/stop', {
        method: 'POST',
        credentials: 'same-origin',
      })
      if (!stopResponse.ok && stopResponse.status !== 409) {
        await readResponse(stopResponse)
      }
      await readResponse(await fetch('/api/auth/logout', {
        method: 'POST',
        credentials: 'same-origin',
      }))
      setCredential('')
      setStatus('locked')
    } catch (failure) {
      setError(failure.message)
    } finally {
      setBusy(false)
    }
  }

  if (status === 'authenticated') {
    return (
      <>
        <button
          type="button"
          onClick={logout}
          disabled={busy}
          className="fixed bottom-4 right-4 z-[60] rounded-lg border border-gray-600 bg-gray-800 px-3 py-2 text-sm text-gray-200 shadow-lg hover:bg-gray-700 disabled:opacity-50"
        >
          {busy ? 'Locking…' : 'Lock site'}
        </button>
        {children}
      </>
    )
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-gray-900 px-4 text-white">
      <section className="w-full max-w-sm rounded-2xl border border-gray-700 bg-gray-800 p-6 shadow-xl">
        <h1 className="text-2xl font-semibold">Private SmartSitting</h1>
        <p className="mt-2 text-sm text-gray-400">
          {inputMode === 'pin'
            ? 'Enter your numeric PIN to open your private monitor.'
            : 'Enter your site password to open your private monitor.'}
        </p>
        {error && <p role="alert" className="mt-4 rounded-lg bg-red-950 p-3 text-sm text-red-200">{error}</p>}
        {status === 'checking' || status === 'unavailable' ? (
          <button type="button" className="btn-primary mt-5 w-full" onClick={checkAccess} disabled={status === 'checking'}>
            {status === 'checking' ? 'Connecting…' : 'Retry connection'}
          </button>
        ) : (
          <form className="mt-5 space-y-4" onSubmit={login}>
            <label className="label" htmlFor="site-pin">
              {inputMode === 'pin' ? 'Site PIN (8–12 digits)' : 'Site password'}
            </label>
            <input
              id="site-pin"
              type="password"
              inputMode={inputMode === 'pin' ? 'numeric' : undefined}
              pattern={inputMode === 'pin' ? '[0-9]{8,12}' : undefined}
              minLength={inputMode === 'pin' ? 8 : undefined}
              maxLength={inputMode === 'pin' ? 12 : undefined}
              autoComplete={inputMode === 'pin' ? 'off' : 'current-password'}
              required
              value={credential}
              onChange={(event) => setCredential(
                inputMode === 'pin' ? event.target.value.replace(/[^0-9]/g, '') : event.target.value,
              )}
              className="input-field"
            />
            <button type="submit" className="btn-primary w-full" disabled={busy}>
              {busy ? 'Signing in…' : 'Unlock site'}
            </button>
          </form>
        )}
      </section>
    </main>
  )
}
