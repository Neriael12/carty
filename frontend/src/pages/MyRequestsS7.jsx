import { useEffect, useState } from 'react'

const STATUS_LABELS = {
  pending: { text: 'ממתינה לאישור', bg: '#fff3cd', color: '#664d03' },
  approved: { text: 'אושרה', bg: '#d1e7dd', color: '#0f5132' },
  rejected: { text: 'נדחתה', bg: '#f8d7da', color: '#842029' },
  cancelled: { text: 'בוטלה', bg: '#e2e3e5', color: '#41464b' },
}

const DIRECTION_LABELS = {
  outbound: 'הלוך',
  return: 'חזור',
  both: 'דו-כיווני (הלוך וחזור)',
}

function getToken() {
  return (
    localStorage.getItem('carty_token') ||
    localStorage.getItem('token') ||
    localStorage.getItem('access_token') ||
    ''
  )
}

export default function MyRequestsS7({ onBack, onExpired }) {
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(false)
  const [errorMsg, setErrorMsg] = useState('')
  const [successMsg, setSuccessMsg] = useState('')
  const [cancellingId, setCancellingId] = useState('')

  async function fetchMyRequests() {
    setLoading(true)
    setErrorMsg('')

    const token = getToken()

    try {
      const res = await fetch('/api/ride-requests/my', {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      })
      const data = await res.json().catch(() => ({}))

      if (!res.ok) {
        if (res.status === 401) {
          if (onExpired) onExpired()
          throw new Error('נדרשת התחברות מחדש כדי לצפות בבקשות שלך.')
        }
        throw new Error(data.detail || `שגיאה בטעינת הבקשות (${res.status})`)
      }

      setItems(Array.isArray(data.items) ? data.items : [])
    } catch (err) {
      setErrorMsg(err.message || 'שגיאה בחיבור לשרת')
    } finally {
      setLoading(false)
    }
  }

  async function handleCancelPending(requestId) {
    setCancellingId(requestId)
    setErrorMsg('')
    setSuccessMsg('')

    const token = getToken()

    try {
      const res = await fetch(`/api/ride-requests/${requestId}/cancel`, {
        method: 'PATCH',
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      })
      const data = await res.json().catch(() => ({}))

      if (!res.ok) {
        if (res.status === 401) {
          if (onExpired) onExpired()
          throw new Error('נדרשת התחברות מחדש כדי לבטל בקשה.')
        }
        throw new Error(data.detail || `שגיאה בביטול הבקשה (${res.status})`)
      }

      setSuccessMsg('הבקשה בוטלה בהצלחה.')
      setItems((prev) =>
        prev.map((item) =>
          item.id === requestId ? { ...item, status: 'cancelled' } : item
        )
      )
    } catch (err) {
      setErrorMsg(err.message || 'שגיאה בחיבור לשרת')
    } finally {
      setCancellingId('')
    }
  }

  useEffect(() => {
    fetchMyRequests()
  }, [])

  return (
    <section className="card">
      <h2>הבקשות שלי (S7)</h2>
      <p className="hint">מעקב אחרי סטטוס בקשות ההצטרפות ששלחת לנסיעות.</p>

      <div style={{ display: 'flex', gap: '12px', marginTop: '12px', flexWrap: 'wrap' }}>
        <button
          type="button"
          className="btn btn-primary"
          onClick={fetchMyRequests}
          disabled={loading}
        >
          {loading ? 'טוען...' : 'רענן רשימה'}
        </button>
        <button type="button" className="btn" onClick={onBack}>
          חזרה למסך הראשי
        </button>
      </div>

      {loading && <p style={{ marginTop: '16px' }}>טוען את הבקשות שלך...</p>}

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

      {!loading && !errorMsg && items.length === 0 && (
        <div className="status-box" style={{ marginTop: '16px' }}>
          עדיין לא שלחת בקשות הצטרפות לנסיעות.
        </div>
      )}

      {!loading && !errorMsg && items.length > 0 && (
        <div style={{ display: 'grid', gap: '12px', marginTop: '16px' }}>
          {items.map((req) => {
            const statusInfo = STATUS_LABELS[req.status] || {
              text: req.status || 'לא ידוע',
              bg: '#e2e3e5',
              color: '#41464b',
            }
            const ride = req.ride || {}
            const event = req.event || {}

            return (
              <div
                key={req.id}
                style={{
                  border: '1px solid #d0d7de',
                  borderRadius: '8px',
                  padding: '14px',
                  display: 'grid',
                  gap: '6px',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '8px' }}>
                  <strong>{event.title || 'אירוע'}</strong>
                  <span
                    style={{
                      backgroundColor: statusInfo.bg,
                      color: statusInfo.color,
                      padding: '2px 10px',
                      borderRadius: '999px',
                      fontSize: '0.85rem',
                      fontWeight: 600,
                    }}
                  >
                    {statusInfo.text}
                  </span>
                </div>

                {event.event_date && (
                  <div>
                    <strong>תאריך אירוע:</strong> {event.event_date}
                    {event.location ? ` • ${event.location}` : ''}
                  </div>
                )}

                <div>
                  <strong>נקודת מוצא:</strong> {ride.origin || '—'}
                </div>

                <div>
                  <strong>שעת יציאה:</strong>{' '}
                  {ride.departure_time ? String(ride.departure_time).slice(0, 5) : '—'}
                </div>

                <div>
                  <strong>כיוון:</strong> {DIRECTION_LABELS[req.direction] || req.direction || '—'}
                  {' • '}
                  <strong>מקומות:</strong> {req.seats_requested ?? 1}
                </div>

                {req.note && (
                  <div>
                    <strong>הערה לנהג:</strong> {req.note}
                  </div>
                )}

                {req.status === 'pending' && (
                  <div style={{ marginTop: '6px' }}>
                    <button
                      type="button"
                      className="btn"
                      onClick={() => handleCancelPending(req.id)}
                      disabled={cancellingId === req.id}
                    >
                      {cancellingId === req.id ? 'מבטל בקשה...' : 'בטל בקשה'}
                    </button>
                  </div>
                )}
                        {req.status === 'approved' && (
              <div style={{ marginTop: '6px' }}>
                <button
                  type="button"
                  className="btn"
                  onClick={() => handleLeaveApproved(req.id)}
                  disabled={cancellingId === req.id}
                >
                  {cancellingId === req.id ? 'מבטל השתתפות...' : 'בטל השתתפות בנסיעה'}
                </button>
              </div>
            )}
              </div>
            )
          })}
        </div>
      )}
    </section>
  )
}

async function handleLeaveApproved(requestId) {
  setCancellingId(requestId)
  setErrorMsg('')
  setSuccessMsg('')

  const token = getToken()

  try {
    const res = await fetch(`/api/ride-requests/${requestId}/leave`, {
      method: 'PATCH',
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    })
    const data = await res.json().catch(() => ({}))

    if (!res.ok) {
      if (res.status === 401) {
        if (onExpired) onExpired()
        throw new Error('נדרשת התחברות מחדש כדי לבטל השתתפות.')
      }
      throw new Error(data.detail || `שגיאה בביטול ההשתתפות (${res.status})`)
    }

    setSuccessMsg('ההשתתפות בוטלה והמקום הפנוי הוחזר לרכב.')
    setItems((prev) =>
      prev.map((item) =>
        item.id === requestId ? { ...item, status: 'cancelled' } : item
      )
    )
  } catch (err) {
    setErrorMsg(err.message || 'שגיאה בחיבור לשרת')
  } finally {
    setCancellingId('')
  }
}