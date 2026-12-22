import { useState } from 'react'
import { apiRequest } from '../api'

// AB#76 - Resolve the invitation only after a successful code check.
export default function EventCodeGate({ invitation, onJoined }) {
  const [code, setCode] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(e) {
    e.preventDefault()
    if (busy || !code.trim()) return
    setBusy(true)
    setError('')
    const controller = new AbortController()
    const timer = setTimeout(() => controller.abort(), 20000)
    try {
      const data = await apiRequest('/api/events/join', {
        method: 'POST',
        signal: controller.signal,
        body: JSON.stringify({ invitation, access_code: code.trim() }),
      })
      if (!data.event?.id) throw new Error('לא התקבל מזהה אירוע.')
      onJoined(data.event)
    } catch (err) {
      setError(err.name === 'AbortError' || err instanceof TypeError || err instanceof SyntaxError
        ? 'לא התקבלה תשובה תקינה מהשרת. נסו שוב.' : err.message)
    } finally {
      clearTimeout(timer)
      setBusy(false)
    }
  }

  return (
    <section className="card" dir="rtl">
      <h2>כניסה לאירוע</h2>
      <p className="hint">הזינו את הקוד שקיבלתם ממארגן האירוע.</p>
      <form className="auth-form" onSubmit={submit}>
        <label>קוד כניסה
          <input style={{ width: '100%', marginTop: 6 }} type="password"
            autoComplete="off" value={code} required disabled={busy}
            onChange={e => setCode(e.target.value)} />
        </label>
        <button className="btn btn-primary" disabled={busy || !code.trim()}>
          {busy ? 'בודק את הקוד…' : 'כניסה לאירוע'}
        </button>
      </form>
      {error && <p className="alert" role="alert">{error}</p>}
    </section>
  )
}
