import { useEffect, useState } from 'react'
import { apiRequest } from '../api'

// AB#91 - Load only the signed-in organizer's active events.
export default function ManageEventsS3({ onUpdated, onBack }) {
  const [items, setItems] = useState([])
  const [editing, setEditing] = useState(null)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [revision, setRevision] = useState(0)

  useEffect(() => {
    let active = true
    setLoading(true)
    setError('')
    apiRequest('/api/events/mine')
      .then(data => { if (active) setItems(data.items) })
      .catch(err => { if (active) setError(err.message) })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [revision])

  function select(item) {
    setNotice('')
    setError('')
    setEditing(item)
  }

  // AB#92 - Cancel only after explicit confirmation.
  async function cancel(item) {
    if (busy || !window.confirm(`לבטל את האירוע ״${item.title}״? לא ניתן יהיה להיכנס דרך ההזמנה.`)) return
    setError('')
    setNotice('')
    setBusy(true)
    try {
      const { event } = await apiRequest('/api/events/' + item.id + '/cancel', { method: 'PATCH' })
      setItems(list => list.filter(row => row.id !== event.id))
      onUpdated(event)
      setNotice(`האירוע ״${item.title}״ בוטל.`)
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  async function save(e) {
    e.preventDefault()
    if (busy) return
    const values = Object.fromEntries(new FormData(e.currentTarget))
    if (!values.title.trim() || !values.location.trim()) {
      setError('יש למלא שם ומיקום.')
      return
    }
    if (!values.access_code.trim()) delete values.access_code
    if (!values.end_time) values.end_time = null
    setBusy(true)
    setError('')
    try {
      const { event } = await apiRequest('/api/events/' + editing.id, {
        method: 'PUT', body: JSON.stringify(values),
      })
      setItems(list => list.map(item => item.id === event.id ? event : item))
      onUpdated(event)
      setEditing(null)
      setNotice('השינויים נשמרו. קישור ההזמנה נשאר בתוקף.')
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="card" dir="rtl">
      <h2>{editing ? 'עריכת אירוע' : 'האירועים שלי'}</h2>
      {error && <p className="alert" role="alert">{error}</p>}
      {notice && <p className="alert success" role="status">{notice}</p>}
      {editing ? (
        <form onSubmit={save}>
          <fieldset className="auth-form" disabled={busy}>
            <label>שם האירוע<input name="title" defaultValue={editing.title} required /></label>
            <label>מיקום<input name="location" defaultValue={editing.location} required /></label>
            <label>תאריך<input name="event_date" type="date" defaultValue={editing.event_date} required /></label>
            <label>שעת התחלה<input name="start_time" type="time" step="1" defaultValue={editing.start_time} required /></label>
            <label>שעת סיום (רשות)<input name="end_time" type="time" step="1" defaultValue={editing.end_time || ''} /></label>
            <label>קוד כניסה חדש<input name="access_code" autoComplete="off" />
              <small>השאירו ריק כדי לשמור את הקוד הנוכחי.</small>
            </label>
          </fieldset>
          <button className="btn btn-primary" disabled={busy}>{busy ? 'שומר…' : 'שמירת שינויים'}</button>
          <button type="button" className="btn btn-secondary" disabled={busy} onClick={() => select(null)}>חזרה ללא שמירה</button>
        </form>
      ) : (
        <>
          {loading ? <p role="status">טוען אירועים…</p> : (
            <>
              {!error && !items.length && <p>אין לך אירועים פעילים.</p>}
              {items.map(item => (
                <article key={item.id} style={{ borderBottom: '1px solid #dbe5ef', paddingBlock: '1rem' }}>
                  <strong>{item.title}</strong>
                  <p>{item.location} · {item.event_date.split('-').reverse().join('/')} · {item.start_time.slice(0, 5)}</p>
                  <button type="button" className="btn btn-primary" disabled={busy}
                    onClick={() => select(item)}>עריכת אירוע</button>
                  <button type="button" className="btn btn-secondary" disabled={busy}
                    style={{ color: '#991b1b', background: '#fff1f2' }}
                    onClick={() => cancel(item)}>ביטול אירוע</button>
                </article>
              ))}
            </>
          )}
          <button type="button" className="btn btn-secondary" disabled={busy || loading}
            onClick={() => setRevision(n => n + 1)}>רענון הרשימה</button>
          <button type="button" className="btn btn-secondary" disabled={busy} onClick={onBack}>חזרה ליצירת אירוע</button>
        </>
      )}
    </section>
  )
}
