import { useEffect, useState } from 'react'

const DIRECTION_LABELS = {
  outbound: 'הלוך',
  return: 'חזור',
  both: 'הלוך וחזור',
}

export default function DriversListS6({ eventId, onBack, passengerId = '', token = '' }) {
  const [rides, setRides] = useState([])
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState('')
  const [submittingRideId, setSubmittingRideId] = useState(null)
  const [requestedRideIds, setRequestedRideIds] = useState([])
  const [actionError, setActionError] = useState('')

  useEffect(() => {
    let cancelled = false

    async function fetchRides() {
      setLoading(true)
      setLoadError('')
      try {
        const headers = {}
        const authToken =
          token ||
          localStorage.getItem('carty_token') ||
          localStorage.getItem('token') ||
          localStorage.getItem('access_token')
        if (authToken) {
          headers.Authorization = `Bearer ${authToken}`
        }

        const res = await fetch(`/api/events/${eventId}/rides`, { headers })
        const data = await res.json()

        if (!res.ok) {
          if (res.status === 401) {
            throw new Error('נדרשת התחברות למערכת כדי לצפות ברשימת הנהגים.')
          }
          throw new Error(data.detail || `שגיאה בטעינת הנהגים (${res.status})`)
        }

        if (!cancelled) {
          setRides(data.items || [])
        }
      } catch (err) {
        if (!cancelled) {
          setLoadError(err.message)
        }
      } finally {
        if (!cancelled) {
          setLoading(false)
        }
      }
    }

    if (eventId) {
      fetchRides()
    } else {
      setLoading(false)
      setLoadError('חסר מזהה אירוע (event_id).')
    }

    return () => {
      cancelled = true
    }
  }, [eventId, token])

  async function handleSendRideRequest(ride) {
    setSubmittingRideId(ride.id)
    setActionError('')

    try {
      let effectivePassengerId = passengerId
      if (!effectivePassengerId) {
        try {
          effectivePassengerId = JSON.parse(localStorage.getItem('carty_user') || 'null')?.id || ''
        } catch {
          effectivePassengerId = ''
        }
      }
      const res = await fetch('/api/ride-requests', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          ride_id: ride.id,
          event_id: eventId,
          passenger_id: effectivePassengerId,
          direction: ride.direction || 'outbound',
          seats_requested: 1,
        }),
      })

      const data = await res.json()
      if (!res.ok) {
        setActionError(data.detail || `שגיאה בשליחת הבקשה (${res.status})`)
        return
      }

      setRequestedRideIds((prev) => [...prev, ride.id])
    } catch (err) {
      setActionError(`שגיאה בחיבור לשרת: ${err.message}`)
    } finally {
      setSubmittingRideId(null)
    }
  }

  return (
    <section className="card">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '12px' }}>
        <div>
          <h2>רשימת נהגים זמינים (S6)</h2>
          <p className="hint">
            אירוע: <code>{eventId}</code>
          </p>
        </div>
        <button type="button" className="btn" onClick={onBack}>
          חזרה ל-S4
        </button>
      </div>

      {loading && <p>טוען נהגים זמינים...</p>}
      {loadError && <div className="alert" style={{ marginTop: '12px' }}>{loadError}</div>}
      {actionError && <div className="alert" style={{ marginTop: '12px' }}>{actionError}</div>}

      {!loading && !loadError && rides.length === 0 && (
        <p style={{ marginTop: '16px' }}>לא נמצאו נהגים זמינים לאירוע זה כרגע.</p>
      )}

      <div style={{ display: 'grid', gap: '12px', marginTop: '16px' }}>
        {rides.map((ride) => {
          const isRequested = requestedRideIds.includes(ride.id)
          const isSubmitting = submittingRideId === ride.id

          return (
            <div key={ride.id} className="status-box ok" style={{ flexDirection: 'column', alignItems: 'stretch', gap: '8px' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: '8px' }}>
                <strong>מוצא: {ride.origin}</strong>
                <span>כיוון: {DIRECTION_LABELS[ride.direction] || ride.direction}</span>
              </div>

              <div style={{ display: 'flex', gap: '16px', flexWrap: 'wrap', fontSize: '0.95rem' }}>
                {ride.departure_time && <span>שעת יציאה: {ride.departure_time}</span>}
                {ride.return_time && <span>שעת חזרה: {ride.return_time}</span>}
                {ride.seats_outbound != null && <span>מקומות הלוך: {ride.seats_outbound}</span>}
                {ride.seats_return != null && <span>מקומות חזור: {ride.seats_return}</span>}
                {ride.has_fee && ride.fee_amount != null && <span>השתתפות: ₪{ride.fee_amount}</span>}
              </div>

              {ride.pickup_notes && <p className="hint" style={{ margin: 0 }}>הערות איסוף: {ride.pickup_notes}</p>}

              <div style={{ marginTop: '6px' }}>
                {isRequested ? (
                  <span style={{ fontWeight: 'bold' }}>✓ בקשת ההצטרפות נשלחה (pending)</span>
                ) : (
                  <button
                    type="button"
                    className="btn btn-primary"
                    onClick={() => handleSendRideRequest(ride)}
                    disabled={isSubmitting || !passengerId}
                  >
                    {isSubmitting ? 'שולח בקשה...' : 'שלח בקשת הצטרפות'}
                  </button>
                )}
              </div>
            </div>
          )
        })}
      </div>
    </section>
  )
}