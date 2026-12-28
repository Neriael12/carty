import { useState } from 'react'
import { apiRequest } from '../api'
import EventRides from './EventRides'

export default function PublishRideS5({ eventId, currentUser, onBack }) {
  const [direction, setDirection] = useState('outbound')
  const [hasFee, setHasFee] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')
  const [created, setCreated] = useState(null)

  async function publish(event) {
    event.preventDefault()
    const values = new FormData(event.currentTarget)
    setSubmitting(true)
    setError('')
    try {
      const data = await apiRequest('/api/rides', {
        method: 'POST',
        body: JSON.stringify({
          event_id: eventId,
          origin: values.get('origin').trim(),
          direction,
          departure_time: values.get('departure_time'),
          return_time: direction === 'both' ? values.get('return_time') : null,
          seats_outbound:
            direction === 'return' ? 0 : Number(values.get('seats_outbound')),
          seats_return:
            direction === 'outbound' ? 0 : Number(values.get('seats_return')),
          pickup_notes: values.get('pickup_notes').trim() || null,
          has_fee: hasFee,
          fee_amount: hasFee ? values.get('fee_amount') : '0',
          gender_preference: values.get('gender_preference'),
        }),
      })
      setCreated(data.created)
    } catch (err) {
      setError(err.message)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <>
      <section className="card">
        <h2>פרסום נסיעה לאירוע</h2>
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
          <p className="alert success" role="status">
            הנסיעה פורסמה בהצלחה ומופיעה ברשימת הנסיעות של האירוע.
          </p>
        ) : (
          <form className="ride-form" onSubmit={publish}>
            <label>
              מיקום יציאה
              <input name="origin" required maxLength={200} />
            </label>
            <label>
              כיוון הנסיעה
              <select
                aria-label="כיוון הנסיעה"
                value={direction}
                onChange={(event) => setDirection(event.target.value)}
              >
                <option value="outbound">הלוך</option>
                <option value="return">חזור</option>
                <option value="both">הלוך וחזור</option>
              </select>
            </label>
            <label>
              {direction === 'return' ? 'שעת חזרה' : 'שעת יציאה'}
              <input type="time" name="departure_time" required />
            </label>
            {direction === 'both' && (
              <label>
                שעת חזרה
                <input type="time" name="return_time" required />
              </label>
            )}
            {direction !== 'return' && (
              <label>
                מקומות פנויים בהלוך
                <input
                  type="number"
                  name="seats_outbound"
                  min="1"
                  max="8"
                  defaultValue="1"
                  required
                />
              </label>
            )}
            {direction !== 'outbound' && (
              <label>
                מקומות פנויים בחזור
                <input
                  type="number"
                  name="seats_return"
                  min="1"
                  max="8"
                  defaultValue="1"
                  required
                />
              </label>
            )}
            <label>
              נקודות איסוף בדרך (רשות)
              <textarea name="pickup_notes" maxLength={500} rows={3} />
            </label>
            <label>
              העדפת נוסעים
              <select
                aria-label="העדפת נוסעים"
                name="gender_preference"
                defaultValue="any"
              >
                <option value="any">ללא העדפה</option>
                <option value="male">גברים</option>
                <option value="female">נשים</option>
              </select>
            </label>
            <label className="checkbox-label">
              <input
                type="checkbox"
                checked={hasFee}
                onChange={(event) => setHasFee(event.target.checked)}
              />
              השתתפות בהוצאות
            </label>
            {hasFee && (
              <label>
                סכום בשקלים
                <input
                  type="number"
                  name="fee_amount"
                  min="0.01"
                  max="999999.99"
                  step="0.01"
                  required
                />
              </label>
            )}
            {error && (
              <div className="alert" role="alert">
                {error}
              </div>
            )}
            <button className="btn btn-primary" disabled={submitting}>
              {submitting ? 'מפרסם...' : 'פרסם נסיעה'}
            </button>
          </form>
        )}
      </section>
      {currentUser && <EventRides driverId={currentUser.id} eventId={eventId} refreshKey={created?.id} />}
    </>
  )
}
