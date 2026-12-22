import { useState } from 'react'

export default function DriversListS6({ eventId, onBack, rideId = '', passengerId = '' }) {
  const [submitting, setSubmitting] = useState(false)
  const [successMsg, setSuccessMsg] = useState('')
  const [errorMsg, setErrorMsg] = useState('')

  async function handleSendRideRequest() {
    setSubmitting(true)
    setSuccessMsg('')
    setErrorMsg('')

    try {
      const res = await fetch('/api/ride-requests', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          ride_id: rideId,
          event_id: eventId,
          passenger_id: passengerId,
          direction: 'outbound',
          seats_requested: 1,
        }),
      })

      const data = await res.json()
      if (!res.ok) {
        setErrorMsg(data.detail || `שגיאה בשליחת הבקשה (${res.status})`)
        return
      }

      setSuccessMsg('בקשת ההצטרפות נשלחה בהצלחה וממתינה לאישור הנהג (pending).')
    } catch (err) {
      setErrorMsg(`שגיאה בחיבור לשרת: ${err.message}`)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <section className="card">
      <h2>רשימת נהגים זמינים (S6)</h2>
      <p className="hint">
        נטען עבור אירוע: <code>{eventId}</code>
      </p>

      <div style={{ display: 'flex', gap: '12px', marginTop: '16px', flexWrap: 'wrap' }}>
        <button
          type="button"
          className="btn btn-primary"
          onClick={handleSendRideRequest}
          disabled={submitting || !rideId || !passengerId}
        >
          {submitting ? 'שולח בקשה...' : 'שלח בקשת הצטרפות'}
        </button>
        <button type="button" className="btn" onClick={onBack}>
          חזרה ל-S4
        </button>
      </div>

      {successMsg && (
        <div className="status-box ok" style={{ marginTop: '16px' }}>
          {successMsg}
        </div>
      )}
      {errorMsg && (
        <div className="alert" style={{ marginTop: '16px' }}>
          {errorMsg}
        </div>
      )}
    </section>
  )
}