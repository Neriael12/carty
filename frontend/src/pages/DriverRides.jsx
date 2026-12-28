import { useEffect, useState } from 'react'
import { apiRequest } from '../api'
import { directionLabels } from '../rideDirections'
import RideForm from './RideForm'
import DriverRideRequests from './DriverRideRequests'

export default function DriverRides({ eventId, refreshKey, onChanged }) {
  const [rides, setRides] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [editing, setEditing] = useState(null)
  const [busy, setBusy] = useState(false)
  const [cancelling, setCancelling] = useState('')

  useEffect(() => {
    let current = true
    setLoading(true)
    setError('')
    apiRequest(`/api/driver/rides?event_id=${encodeURIComponent(eventId)}`)
      .then((data) => {
        if (current) setRides(data.items)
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
  }, [eventId, refreshKey])

  async function save(payload) {
    setBusy(true)
    setError('')
    try {
      await apiRequest(`/api/rides/${editing.id}`, {
        method: 'PUT',
        body: JSON.stringify(payload),
      })
      setEditing(null)
      setMessage('פרטי הנסיעה עודכנו בהצלחה.')
      onChanged()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  async function cancel(ride) {
    setBusy(true)
    setError('')
    setMessage('')
    try {
      const result = await apiRequest(`/api/rides/${ride.id}/cancel`, {
        method: 'PATCH',
      })
      setCancelling('')
      setMessage(
        `הנסיעה בוטלה. ${result.cancelled_requests} בקשות הצטרפות בוטלו יחד איתה.`,
      )
      onChanged()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="card">
      <h2>ניהול הנסיעות שלי באירוע</h2>
      {loading && <p role="status">טוען את הנסיעות שלך...</p>}
      {error && !editing && (
        <div className="alert" role="alert">
          {error}
        </div>
      )}
      {message && (
        <p className="alert success" role="status">
          {message}
        </p>
      )}
      {!loading && !error && rides.length === 0 && (
        <p>עדיין לא פרסמת נסיעה לאירוע הזה.</p>
      )}
      {editing ? (
        <div>
          <h3>עריכת הנסיעה מ{editing.origin}</h3>
          <RideForm
            key={editing.id}
            initialValues={{
              ...editing,
              seats_outbound:
                editing.seats_outbound + editing.approved_outbound,
              seats_return: editing.seats_return + editing.approved_return,
            }}
            approved={{
              outbound: editing.approved_outbound,
              return: editing.approved_return,
            }}
            busy={busy}
            error={error}
            onSubmit={save}
            submitLabel="שמור שינויים"
            editing
          />
          <div className="ride-actions">
            <button
              className="btn btn-secondary"
              type="button"
              disabled={busy}
              onClick={() => {
                setEditing(null)
                setError('')
              }}
            >
              סגור עריכה
            </button>
          </div>
        </div>
      ) : (
        <ul className="ride-list">
          {rides.map((ride) => (
            <li className="ride-card" key={ride.id}>
              <h3>
                {ride.origin} · {directionLabels[ride.direction]}
              </h3>
              {ride.status === 'cancelled' && <p role="status">הנסיעה בוטלה</p>}
              <p>
                {ride.direction === 'return' ? 'שעת חזרה' : 'שעת יציאה'}:{' '}
                {ride.departure_time?.slice(0, 5)}
                {ride.return_time && ` · חזרה: ${ride.return_time.slice(0, 5)}`}
              </p>
              {ride.direction !== 'return' && (
                <p>
                  בהלוך: {ride.seats_outbound} מקומות פנויים,{' '}
                  {ride.approved_outbound} מאושרים
                </p>
              )}
              {ride.direction !== 'outbound' && (
                <p>
                  בחזור: {ride.seats_return} מקומות פנויים,{' '}
                  {ride.approved_return} מאושרים
                </p>
              )}
              {ride.status === 'active' && (
                <>
                  <div className="ride-actions">
                    <button
                      className="btn btn-secondary"
                      type="button"
                      disabled={busy || loading}
                      onClick={() => {
                        setEditing(ride)
                        setCancelling('')
                        setError('')
                        setMessage('')
                      }}
                    >
                      ערוך נסיעה מ{ride.origin}
                    </button>
                    <button
                      className="btn btn-secondary"
                      type="button"
                      disabled={busy || loading}
                      onClick={() => {
                        setCancelling(ride.id)
                        setError('')
                        setMessage('')
                      }}
                    >
                      בטל נסיעה מ{ride.origin}
                    </button>
                  </div>
                  {cancelling === ride.id && (
                    <div
                      className="alert ride-cancel-confirmation"
                      role="group"
                      aria-label="אישור ביטול הנסיעה"
                    >
                      <p>
                        לבטל את הנסיעה מ{ride.origin}? גם הבקשות הממתינות
                        והמאושרות יבוטלו.
                      </p>
                      <div className="ride-actions">
                        <button
                          className="btn btn-primary"
                          type="button"
                          disabled={busy}
                          onClick={() => cancel(ride)}
                        >
                          {busy ? 'מבטל...' : 'אשר ביטול נסיעה'}
                        </button>
                        <button
                          className="btn btn-secondary"
                          type="button"
                          disabled={busy}
                          onClick={() => setCancelling('')}
                        >
                          חזור לניהול
                        </button>
                      </div>
                    </div>
                  )}
                </>
              )}
              <DriverRideRequests
                ride={ride}
                refreshKey={refreshKey}
                disabled={busy || loading}
                onChanged={onChanged}
              />
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
