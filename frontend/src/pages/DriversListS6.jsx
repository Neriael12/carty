import { useEffect, useState } from 'react'

export default function DriversListS6({ eventId, onBack, passengerId = '' }) {
  const [rides, setRides] = useState([])
  const [loading, setLoading] = useState(false)
  const [loadError, setLoadError] = useState('')

  const [selectedRideId, setSelectedRideId] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [successMsg, setSuccessMsg] = useState('')
  const [errorMsg, setErrorMsg] = useState('')
  const effectivePassengerId = (() => {
      if (passengerId) return passengerId
      try {
        const user = JSON.parse(localStorage.getItem('carty_user') || '{}')
        return user.id || ''
      } catch {
        return ''
      }
  })()
  useEffect(() => {
    if (!eventId) return

    let cancelled = false

    async function fetchRides() {
      setLoading(true)
      setLoadError('')
      setRides([])
      setSelectedRideId('')

      const token =
        localStorage.getItem('carty_token') ||
        localStorage.getItem('token') ||
        localStorage.getItem('access_token') ||
        ''

      try {
        const res = await fetch(`/api/events/${eventId}/rides`, {
          headers: token ? { Authorization: `Bearer ${token}` } : {},
        })

        const data = await res.json().catch(() => ({}))

        if (!res.ok) {
          if (res.status === 401) {
            throw new Error('נדרשת התחברות כדי לצפות ברשימת הנהגים הזמינים.')
          }
          throw new Error(data.detail || `שגיאה בטעינת הנהגים (${res.status})`)
        }

        if (!cancelled) {
          setRides(Array.isArray(data.items) ? data.items : [])
        }
      } catch (err) {
        if (!cancelled) {
          setLoadError(err.message || 'שגיאה בטעינת הנהגים')
        }
      } finally {
        if (!cancelled) {
          setLoading(false)
        }
      }
    }

    fetchRides()
    return () => {
      cancelled = true
    }
  }, [eventId])

  async function handleSendRideRequest(rideIdToRequest) {
    if (!rideIdToRequest) return
    setSubmitting(true)
    setSuccessMsg('')
    setErrorMsg('')

    try {
      const res = await fetch('/api/ride-requests', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          ride_id: rideIdToRequest,
          event_id: eventId,
          passenger_id: effectivePassengerId,
          direction: 'outbound',
          seats_requested: 1,
        }),
      })

      const data = await res.json().catch(() => ({}))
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

      {loading && <p style={{ marginTop: '16px' }}>טוען נהגים זמינים...</p>}

      {loadError && (
        <div className="alert" style={{ marginTop: '16px' }}>
          {loadError}
        </div>
      )}

      {!loading && !loadError && rides.length === 0 && (
        <div className="status-box" style={{ marginTop: '16px' }}>
          לא נמצאו נהגים זמינים לאירוע זה כרגע.
        </div>
      )}

      {!loading && !loadError && rides.length > 0 && (
        <div style={{ display: 'grid', gap: '12px', marginTop: '16px' }}>
          {rides.map((ride) => {
            const isSelected = selectedRideId === ride.id
            return (
              <div
                key={ride.id}
                onClick={() => setSelectedRideId(ride.id)}
                style={{
                  border: isSelected ? '2px solid #0b5ed7' : '1px solid #d0d7de',
                  borderRadius: '8px',
                  padding: '12px',
                  cursor: 'pointer',
                }}
              >
                <div><strong>נקודת מוצא:</strong> {ride.origin || ride.origin_address || '—'}</div>
                <div><strong>שעת יציאה:</strong> {ride.departure_time ? String(ride.departure_time).slice(0, 5) : '—'}</div>
                <div><strong>מקומות פנויים:</strong> {ride.seats_outbound ?? '—'}</div>
              </div>
            )
          })}
        </div>
      )}

      <div style={{ display: 'flex', gap: '12px', marginTop: '16px', flexWrap: 'wrap' }}>
        <button
          type="button"
          className="btn btn-primary"
          onClick={() => handleSendRideRequest(selectedRideId)}
          disabled={submitting || !selectedRideId || !effectivePassengerId}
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