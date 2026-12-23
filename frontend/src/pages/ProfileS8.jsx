import { useState } from 'react'

// AB#88 - עדכון פרטי פרופיל אישי (מסך S8)
export default function ProfileS8({ currentUser, onUpdated, onBack, onExpired }) {
  const [fullName, setFullName] = useState(currentUser?.full_name || '')
  const [phone, setPhone] = useState(currentUser?.phone || '')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')

  async function handleSave(e) {
    e.preventDefault()
    const token = localStorage.getItem('carty_token')
    if (!token) {
      onExpired()
      return
    }

    setBusy(true)
    setError('')
    setSuccess('')

    try {
      const res = await fetch('/api/auth/profile', {
        method: 'PUT',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          full_name: fullName.trim(),
          phone: phone.trim(),
        }),
      })

      if (res.status === 401) {
        onExpired()
        return
      }

      const data = await res.json().catch(() => ({}))
      if (!res.ok) {
        throw new Error(
          typeof data.detail === 'string'
            ? data.detail
            : `שגיאה בעדכון הפרופיל (HTTP ${res.status})`
        )
      }

      if (data.access_token) {
        localStorage.setItem('carty_token', data.access_token)
      }
      if (data.user) {
        localStorage.setItem('carty_user', JSON.stringify(data.user))
        onUpdated(data.user)
      }
      setSuccess('פרטי הפרופיל עודכנו בהצלחה!')
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="card" dir="rtl">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '12px' }}>
        <h2>עדכון פרופיל אישי (S8)</h2>
        <button type="button" className="btn btn-secondary" onClick={onBack} disabled={busy}>
          חזרה לדף הבית
        </button>
      </div>
      <p className="hint">
        אימייל החשבון: <code>{currentUser?.email}</code>
      </p>

      <form className="auth-form" onSubmit={handleSave}>
        <input
          type="text"
          placeholder="שם מלא"
          value={fullName}
          onChange={(e) => setFullName(e.target.value)}
          minLength={2}
          required
          disabled={busy}
        />
        <input
          type="tel"
          placeholder="מספר טלפון"
          value={phone}
          onChange={(e) => setPhone(e.target.value)}
          minLength={9}
          required
          disabled={busy}
        />
        <button type="submit" className="btn btn-primary" disabled={busy}>
          {busy ? 'שומר...' : 'שמור שינויים'}
        </button>
      </form>

      {error && <div className="alert" style={{ marginTop: '12px' }}>{error}</div>}
      {success && <div className="alert success" style={{ marginTop: '12px' }}>{success}</div>}
    </section>
  )
}
