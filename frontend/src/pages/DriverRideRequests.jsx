import { useEffect, useState } from 'react'
import { apiRequest } from '../api'
import { directionLabels } from '../rideDirections'

const statuses = {
  pending: 'ממתינה לאישור',
  approved: 'אושרה',
  rejected: 'נדחתה',
  cancelled: 'בוטלה',
}

export default function DriverRideRequests({
  ride,
  refreshKey,
  disabled,
  onChanged,
}) {
  const [expanded, setExpanded] = useState(false)
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [acting, setActing] = useState('')
  const [reload, setReload] = useState(0)

  useEffect(() => {
    if (!expanded) return
    let current = true
    setLoading(true)
    setError('')
    apiRequest(`/api/driver/requests?ride_id=${encodeURIComponent(ride.id)}`)
      .then((data) => {
        if (current) setItems(data.items)
      })
      .catch((err) => {
        if (current) setError(err.message)
      })
      .finally(() => {
        if (current) setLoading(false)
      })
    return () => {
      current = false
    }
  }, [expanded, ride.id, refreshKey, reload])

  async function respond(request, action) {
    setActing(request.id)
    setError('')
    setMessage('')
    try {
      await apiRequest(`/api/ride-requests/${request.id}/${action}`, {
        method: 'PATCH',
      })
      setMessage(
        action === 'approve'
          ? `הבקשה של ${request.passenger_name} אושרה. המקומות עודכנו ופרטי הקשר זמינים במסך אנשי קשר מאושרים.`
          : `הבקשה של ${request.passenger_name} נדחתה. מספר המקומות לא השתנה.`,
      )
      onChanged()
    } catch (err) {
      setError(err.message)
    } finally {
      setActing('')
    }
  }

  return (
    <section
      className="driver-requests"
      aria-label={`בקשות לנסיעה מ${ride.origin}`}
    >
      <button
        className="btn btn-secondary"
        type="button"
        aria-expanded={expanded}
        disabled={disabled || Boolean(acting)}
        onClick={() => setExpanded((value) => !value)}
      >
        {expanded ? 'הסתר בקשות' : `בקשות הצטרפות לנסיעה מ${ride.origin}`}
      </button>
      {expanded && (
        <>
          <h4>בקשות הצטרפות</h4>
          <p className="hint">
            פרטי קשר נחשפים רק לאחר אישור, במסך אנשי קשר מאושרים.
          </p>
          <button
            type="button"
            className="btn btn-secondary"
            disabled={disabled || loading || Boolean(acting)}
            onClick={() => setReload((key) => key + 1)}
          >
            רענן בקשות
          </button>
          {loading && <p role="status">טוען בקשות...</p>}
          {error && (
            <div className="alert" role="alert">
              {error}
            </div>
          )}
          {message && (
            <p className="alert success" role="status">
              {message}
            </p>
          )}
          {!loading && !error && items.length === 0 && (
            <p>אין בקשות הצטרפות לנסיעה הזו.</p>
          )}
          <ul className="ride-list">
            {items.map((request) => (
              <li className="ride-card" key={request.id}>
                <h4>{request.passenger_name}</h4>
                <p>
                  {directionLabels[request.direction]} ·{' '}
                  {request.seats_requested} מקומות
                </p>
                {request.note && <p>הערה: {request.note}</p>}
                <p>מצב הבקשה: {statuses[request.status] || request.status}</p>
                {request.status === 'pending' && ride.status === 'active' && (
                  <div className="ride-actions">
                    <button
                      type="button"
                      className="btn btn-primary"
                      disabled={disabled || loading || Boolean(acting)}
                      onClick={() => respond(request, 'approve')}
                    >
                      {acting === request.id
                        ? 'מעדכן...'
                        : `אשר בקשה של ${request.passenger_name}`}
                    </button>
                    <button
                      type="button"
                      className="btn btn-secondary"
                      disabled={disabled || loading || Boolean(acting)}
                      onClick={() => respond(request, 'reject')}
                    >
                      דחה בקשה של {request.passenger_name}
                    </button>
                  </div>
                )}
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  )
}
