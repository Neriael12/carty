import DriverRequests from './DriverRequests'
import { useEffect, useState } from 'react'
import { apiRequest } from '../api'

const directions = { outbound: 'הלוך', return: 'חזור', both: 'הלוך וחזור' }
const preferences = { any: 'ללא העדפה', male: 'גברים', female: 'נשים' }

export default function EventRides({ eventId, refreshKey = 0, driverId }) {
  const [rides, setRides] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    setRides([])
    setError('')
    setLoading(true)
    apiRequest(`/api/events/${encodeURIComponent(eventId)}/rides`)
      .then((data) => {
        if (active) setRides(data.items)
      })
      .catch((err) => {
        if (active) setError(err.message)
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [eventId, refreshKey])

  return (
    <section className="card">
      <h2>הנסיעות באירוע</h2>
      <p className="hint">פרטי הקשר נחשפים רק לאחר אישור בקשת הצטרפות.</p>
      {loading && <p role="status">טוען נסיעות...</p>}
      {error && (
        <div className="alert" role="alert">
          {error}
        </div>
      )}
      {!loading && !error && rides.length === 0 && (
        <p>עדיין לא פורסמו נסיעות לאירוע הזה.</p>
      )}
      <ul className="ride-list">
        {rides.map((ride) => (
          <li className="ride-card" key={ride.id}>
            <h3>
              {ride.origin} · {directions[ride.direction]}
            </h3>
            <p>
              {ride.direction === 'return' ? 'שעת חזרה' : 'שעת יציאה'}:{' '}
              {ride.departure_time.slice(0, 5)}
            </p>
            {ride.direction === 'both' && (
              <p>שעת חזרה: {ride.return_time?.slice(0, 5)}</p>
            )}
            {ride.direction !== 'return' && (
              <p>מקומות פנויים בהלוך: {ride.seats_outbound}</p>
            )}
            {ride.direction !== 'outbound' && (
              <p>מקומות פנויים בחזור: {ride.seats_return}</p>
            )}
            {ride.pickup_notes && <p>נקודות איסוף: {ride.pickup_notes}</p>}
            <p>
              {ride.has_fee
                ? `השתתפות בהוצאות: ₪${ride.fee_amount}`
                : 'ללא תשלום'}
            </p>
            <p>העדפת נוסעים: {preferences[ride.gender_preference]}</p>
            {driverId && ride.driver_id === driverId && <DriverRequests rideId={ride.id} />}
          </li>
        ))}
      </ul>
    </section>
  )
}
