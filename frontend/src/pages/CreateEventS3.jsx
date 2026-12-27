import ManageEventsS3 from './ManageEventsS3'
import { useRef, useState } from 'react'

// AB#75 - Share only the public event slug, never the access code.
function EventShare({ slug }) {
  const linkField = useRef(null)
  const [message, setMessage] = useState('')
  if (!slug) {
    return <p role="alert">האירוע נשמר, אך לא התקבל מזהה לשיתוף.</p>
  }

  const link = new URL('/event/' + encodeURIComponent(slug), window.location.origin).href

  async function copyLink() {
    try {
      await navigator.clipboard.writeText(link)
      setMessage('הקישור הועתק בהצלחה')
    } catch {
      linkField.current?.select()
      setMessage('ההעתקה האוטומטית לא הצליחה. אפשר להעתיק את הקישור ידנית.')
    }
  }

  return (
    <section aria-label="שיתוף האירוע">
      <h2>שיתוף האירוע</h2>
      <p className="hint">שלחו למוזמנים את הקישור ואת קוד הכניסה בנפרד.</p>
      <div className="auth-form">
        <input ref={linkField} aria-label="קישור לאירוע" dir="ltr"
          value={link} readOnly onFocus={e => e.target.select()}
          style={{ width: '100%', minWidth: 0 }} />
        <button type="button" className="btn btn-primary" onClick={copyLink}>
          העתק קישור
        </button>
      </div>
      <div role="status" style={{ marginTop: '0.6rem' }}>{message}</div>
    </section>
  )
}

// AB#74 - Create an event for the signed-in organizer.
export default function CreateEventS3({ organizer, onBack, onCreated, onExpired, onUpdated }) {
  const [manage, setManage] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [created, setCreated] = useState(null)

  async function submit(e) {
    e.preventDefault()
    if (busy || created) return
    const token = localStorage.getItem('carty_token')
    if (!token) return onExpired()

    const payload = Object.fromEntries(new FormData(e.currentTarget))
    for (const key of Object.keys(payload)) {
      payload[key] = payload[key].trim()
      if (!payload[key]) return setError('יש למלא את כל השדות.')
    }

    setError('')
    setBusy(true)
    try {
      const response = await fetch('/api/events', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: 'Bearer ' + token,
        },
        body: JSON.stringify(payload),
      })
      if (response.status === 401) return onExpired()
      const data = await response.json()
      if (!response.ok) {
        setError(typeof data.detail === 'string'
          ? data.detail : 'יצירת האירוע נכשלה. בדקו את פרטי הטופס.')
        return
      }
      if (!data.created?.id) throw new Error('Missing event ID')
      setCreated({ ...data.created, title: payload.title })
      onCreated(data.created.id)
    } catch {
      setError('לא התקבל אישור מהשרת. בדקו אם האירוע נוצר לפני שליחה חוזרת.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="page s3" dir="rtl">
      <header className="hero">
        <div className="badge">CARTY</div>
        <h1>{manage ? 'ניהול אירועים' : 'יצירת אירוע חדש'}</h1>
        <p className="subtitle">מארגן האירוע · {organizer}</p>
      </header>
      <main className="container">
        <section className="card" hidden={manage}>
          <button type="button" className="btn btn-secondary" disabled={busy}
            style={{ marginBottom: '1rem' }} onClick={() => setManage(true)}>האירועים שלי</button>
          {created ? (
            <>
              <div role="status" className="alert success">
                האירוע ״{created.title}״ נוצר בהצלחה
              </div>
              <EventShare slug={created.share_slug} />
            </>
          ) : (
            <form onSubmit={submit}>
              <h2>פרטי האירוע</h2>
              <fieldset className="auth-form" disabled={busy}>
                <label>שם האירוע
                  <input name="title" placeholder="לדוגמה, ערב צוות" required />
                </label>
                <label>מיקום
                  <input name="location" placeholder="שם המקום או כתובת" required />
                </label>
                <label>תאריך
                  <input name="event_date" type="date" required />
                </label>
                <label>שעת התחלה
                  <input name="start_time" type="time" required />
                </label>
                <label className="s3-code">קוד כניסה למוזמנים
                  <input name="access_code" autoComplete="off" required />
                  <small>המוזמנים יזינו את הקוד כדי להיכנס לאירוע.</small>
                </label>
              </fieldset>
              {error && <div role="alert" className="alert">{error}</div>}
              <button type="submit" className="btn btn-primary" disabled={busy}>
                {busy ? 'שומר את האירוע…' : 'יצירת אירוע'}
              </button>
            </form>
          )}
          <button type="button" className="btn btn-secondary" disabled={busy} onClick={onBack}>
            חזרה לדף הבית
          </button>
        </section>
        {manage && (
          <ManageEventsS3 onUpdated={event => {
            setCreated(null)
            onUpdated(event)
          }} onBack={() => setManage(false)} />
        )}
        {manage && <button className="btn btn-secondary" onClick={onBack}>חזרה לדף הבית</button>}
      </main>
    </div>
  )
}
