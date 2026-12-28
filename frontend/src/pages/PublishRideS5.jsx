import { useState } from 'react'
import { apiRequest } from '../api'
import DriverRides from './DriverRides'
import EventRides from './EventRides'
import RideForm from './RideForm'

export default function PublishRideS5({ eventId, currentUser, onBack }) {
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')
  const [created, setCreated] = useState(null)
  const [refreshKey, setRefreshKey] = useState(0)
  const refresh = () => setRefreshKey((key) => key + 1)

  async function publish(payload) {
    setSubmitting(true)
    setError('')
    try {
      const data = await apiRequest('/api/rides', {
        method: 'POST',
        body: JSON.stringify({ event_id: eventId, ...payload }),
      })
      setCreated(data.created)
      refresh()
    } catch (err) {
      setError(err.message)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <>
      <section className="card">
        <h2>פרסום וניהול נסיעות לאירוע</h2>
        <button
          type="button"
          className="btn btn-secondary"
          onClick={onBack}
          disabled={submitting}
        >
          חזרה לאירוע
        </button>
        {!currentUser ? (
          <p className="alert">יש להתחבר לחשבון לפני פרסום נסיעה.</p>
        ) : created ? (
          <>
            <p className="alert success" role="status">
              הנסיעה פורסמה בהצלחה ומופיעה ברשימת הנסיעות של האירוע.
            </p>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => setCreated(null)}
            >
              פרסם נסיעה נוספת
            </button>
          </>
        ) : (
          <RideForm busy={submitting} error={error} onSubmit={publish} />
        )}
      </section>
      {currentUser && (
        <>
          <DriverRides
            eventId={eventId}
            refreshKey={refreshKey}
            onChanged={refresh}
          />
          <EventRides
            driverId={currentUser.id}
            eventId={eventId}
            refreshKey={refreshKey}
          />
        </>
      )}
    </>
  )
}
