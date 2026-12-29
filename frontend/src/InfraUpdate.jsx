import { useState } from 'react'

export default function InfraUpdate({ configured, checks, onUpdated }) {
  const [checkId, setCheckId] = useState('')
  const [actionNote, setActionNote] = useState('')
  const [updating, setUpdating] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')

  async function handleUpdate(event) {
    event.preventDefault()
    const parsedId = Number(checkId)
    const trimmedNote = actionNote.trim()

    if (!Number.isInteger(parsedId) || parsedId < 1) {
      setError('יש להזין מזהה רשומה תקין (מספר שלם חיובי).')
      setSuccess('')
      return
    }
    if (!trimmedNote) {
      setError('יש להזין טקסט חדש לתיאור הבדיקה.')
      setSuccess('')
      return
    }

    setUpdating(true)
    setError('')
    setSuccess('')

    try {
      const res = await fetch(`/api/infra-checks/${encodeURIComponent(parsedId)}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action_note: trimmedNote }),
      })
      const data = await res.json()
      if (!res.ok) {
        throw new Error(typeof data.detail === 'string' ? data.detail : `HTTP ${res.status}`)
      }
      setSuccess(`רשומה #${parsedId} עודכנה בהצלחה ב-Supabase.`)
      setActionNote('')
      if (onUpdated) {
        await onUpdated()
      }
    } catch (err) {
      setError(`שגיאה בעדכון רשומה: ${err.message}`)
    } finally {
      setUpdating(false)
    }
  }

  return (
    <section className="card">
      <h2>עדכון רשומת בדיקה קיימת</h2>
      <p className="hint">
        טופס זה שולח בקשת PATCH אל ה-Backend ומעדכן את השדה{' '}
        <code>action_note</code> בטבלת <code>infra_checks</code> ב-Supabase.
      </p>

      <form className="check-form" onSubmit={handleUpdate}>
        {checks?.length > 0 && (
          <select
            aria-label="בחירת רשומת בדיקה לעדכון"
            value={checks.some((item) => String(item.id) === String(checkId)) ? String(checkId) : ''}
            onChange={(event) => {
              const selectedId = event.target.value
              setCheckId(selectedId)
              const found = checks.find((item) => String(item.id) === selectedId)
              setActionNote(found ? found.action_note : '')
              setError('')
              setSuccess('')
            }}
          >
            <option value="">בחר רשומה מהרשימה...</option>
            {checks.map((item) => (
              <option key={item.id} value={item.id}>
                #{item.id} - {item.member_name} ({item.action_note})
              </option>
            ))}
          </select>
        )}

        <input
          type="number"
          min="1"
          aria-label="מזהה רשומת בדיקה"
          placeholder="מזהה רשומה (ID)"
          value={checkId}
          onChange={(event) => {
            setCheckId(event.target.value)
            setError('')
            setSuccess('')
          }}
          required
        />

        <input
          type="text"
          maxLength={300}
          aria-label="תיאור בדיקה חדש"
          placeholder="תיאור בדיקה חדש"
          value={actionNote}
          onChange={(event) => {
            setActionNote(event.target.value)
            setError('')
            setSuccess('')
          }}
          required
        />

        <button
          type="submit"
          className="btn btn-primary"
          disabled={updating || !configured || !checkId || !actionNote.trim()}
        >
          {updating ? 'מעדכן...' : 'עדכן רשומה ב-Supabase'}
        </button>
      </form>

      {error && <div className="alert" role="alert">{error}</div>}
      {success && <div className="alert success" role="status">{success}</div>}
    </section>
  )
}
