import { useEffect, useState } from 'react'
import { apiRequest } from '../api'
import {
  directionLabels,
  getDefaultRequestDirection,
  getRequestDirections,
} from '../rideDirections'

export default function DriversListS6({ eventId, onBack, passengerId = '' }) {
  const [rides, setRides] = useState([])
  const [loading, setLoading] = useState(Boolean(eventId))
  const [loadError, setLoadError] = useState('')
  const [selectedRideId, setSelectedRideId] = useState('')
  const [requestDirection, setRequestDirection] = useState('')
  const [requestedRideIds, setRequestedRideIds] = useState([])
  const [submitting, setSubmitting] = useState(false)
  const [successMsg, setSuccessMsg] = useState('')
  const [errorMsg, setErrorMsg] = useState('')

  // AB#101 & AB#102 - Filters
  const [directionFilter, setDirectionFilter] = useState('')
  const [departureFrom, setDepartureFrom] = useState('')
  const [departureTo, setDepartureTo] = useState('')

  // AB#118 - AI Recommendation
  const [prefOrigin, setPrefOrigin] = useState('')
  const [prefTime, setPrefTime] = useState('')
  const [recommendation, setRecommendation] = useState(null)
  const [recLoading, setRecLoading] = useState(false)
  const [recError, setRecError] = useState('')
  const [recRequested, setRecRequested] = useState(false)

  const hasActiveFilters = Boolean(directionFilter || departureFrom || departureTo)
  const selectedRide = rides.find((ride) => ride.id === selectedRideId)
  const availableDirections = selectedRide
    ? getRequestDirections(selectedRide)
    : []

  useEffect(() => {
    let cancelled = false
    setRides([])
    setSelectedRideId('')
    setRequestDirection('')
    setSuccessMsg('')
    setErrorMsg('')
    setLoadError('')
    setLoading(Boolean(eventId))

    if (!eventId) {
      setLoadError('יש לפתוח את קישור האירוע כדי לצפות בנסיעות.')
      return
    }

    const params = new URLSearchParams()
    if (directionFilter) params.set('direction', directionFilter)
    if (departureFrom) params.set('departure_from', departureFrom)
    if (departureTo) params.set('departure_to', departureTo)
    const queryString = params.toString()
    const url = `/api/events/${encodeURIComponent(eventId)}/rides${
      queryString ? `?${queryString}` : ''
    }`

    apiRequest(url)
      .then((data) => {
        if (!cancelled) setRides(Array.isArray(data.items) ? data.items : [])
      })
      .catch((err) => {
        if (!cancelled) setLoadError(err.message)
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })

    return () => {
      cancelled = true
    }
    apiRequest('/api/ride-requests/my')
      .then((data) => {
        if (cancelled) return
        const activeIds = (Array.isArray(data.items) ? data.items : [])
          .filter(
            (req) =>
              req.event_id === eventId &&
              (req.status === 'pending' || req.status === 'approved'),
          )
          .map((req) => req.ride_id)
        setRequestedRideIds(activeIds)
      })
      .catch(() => {
        // לא חוסמים את הצגת הנהגים אם שליפת הבקשות הקיימות נכשלה
      })
  }, [eventId, directionFilter, departureFrom, departureTo])

  function clearFilters() {
    setDirectionFilter('')
    setDepartureFrom('')
    setDepartureTo('')
  }

  function chooseRide(ride) {
    setSelectedRideId(ride.id)
    setRequestDirection(getDefaultRequestDirection(ride))
    setSuccessMsg('')
    setErrorMsg('')
  }
  async function handleGetRecommendation() {
  if (!eventId) return
  setRecLoading(true)
  setRecError('')
  setRecRequested(true)

  const params = new URLSearchParams()
  if (prefOrigin.trim()) params.set('preferred_origin', prefOrigin.trim())
  if (directionFilter) params.set('direction', directionFilter)
  if (prefTime) params.set('preferred_time', prefTime)

  const qs = params.toString()
  try {
    const data = await apiRequest(
      `/api/events/${encodeURIComponent(eventId)}/rides/recommend${qs ? `?${qs}` : ''}`,
    )
    setRecommendation(data.recommended || null)
  } catch (err) {
    setRecError(err.message || 'שגיאה בקבלת המלצה')
    setRecommendation(null)
  } finally {
    setRecLoading(false)
  }
  }
  async function handleSendRideRequest(event) {
    event.preventDefault()
    if (
      submitting ||
      !selectedRide ||
      !passengerId ||
      !availableDirections.includes(requestDirection)
    )
      return
    setSubmitting(true)
    setSuccessMsg('')
    setErrorMsg('')
    try {
      const data = await apiRequest('/api/ride-requests', {
        method: 'POST',
        body: JSON.stringify({
          ride_id: selectedRide.id,
          event_id: eventId,
          passenger_id: passengerId,
          direction: requestDirection,
          seats_requested: 1,
        }),
      })
      if (!data.created?.id) throw new Error('לא התקבל אישור לשמירת הבקשה.')
      setRequestedRideIds((ids) =>
      ids.includes(selectedRide.id) ? ids : [...ids, selectedRide.id],
    )
    setSelectedRideId('')
    setRequestDirection('')
      setSuccessMsg(
        `בקשת הצטרפות ל${directionLabels[requestDirection]} נשלחה וממתינה לאישור הנהג.`,
      )
    } catch (err) {
      setErrorMsg(err.message)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <section className="card">
      <h2>רשימת נהגים זמינים</h2>
      <p className="hint">
        בחרו נסיעה ואת הכיוון שאליו תרצו להצטרף. פרטי קשר נחשפים לאחר אישור
        הנהג.
      </p>

      {/* AB#101 & AB#102 - סרגל סינון */}
      <div
        className="rides-filters"
        style={{
          display: 'flex',
          flexWrap: 'wrap',
          gap: '12px',
          alignItems: 'end',
          marginBottom: '16px',
        }}
      >
        <label>
          כיוון נסיעה
          <select
            aria-label="סינון לפי כיוון נסיעה"
            value={directionFilter}
            onChange={(event) => setDirectionFilter(event.target.value)}
          >
            <option value="">הכל</option>
            <option value="outbound">הלוך</option>
            <option value="return">חזור</option>
            <option value="both">הלוך וחזור</option>
          </select>
        </label>

        <label>
          משעת יציאה
          <input
            type="time"
            aria-label="סינון משעת יציאה"
            value={departureFrom}
            onChange={(event) => setDepartureFrom(event.target.value)}
          />
        </label>

        <label>
          עד שעת יציאה
          <input
            type="time"
            aria-label="סינון עד שעת יציאה"
            value={departureTo}
            onChange={(event) => setDepartureTo(event.target.value)}
          />
        </label>

        {hasActiveFilters && (
          <button
            type="button"
            className="btn btn-secondary"
            onClick={clearFilters}
          >
            נקה סינון
          </button>
        )}
      </div>
      {/* AB#118 - כרטיס המלצת AI */}
<div
  className="ai-recommend-card"
  style={{
    border: '1px solid #0b5ed7',
    borderRadius: '10px',
    padding: '14px',
    marginBottom: '16px',
    backgroundColor: '#f0f7ff',
  }}
>
  <h3 style={{ marginTop: 0 }}>המלצת נסיעה חכמה (AI)</h3>
  <div
    style={{
      display: 'flex',
      flexWrap: 'wrap',
      gap: '10px',
      alignItems: 'end',
      marginBottom: '10px',
    }}
  >
    <label>
      מוצא מועדף
      <input
        type="text"
        placeholder="לדוגמה: תל אביב"
        value={prefOrigin}
        onChange={(event) => setPrefOrigin(event.target.value)}
      />
    </label>
    <label>
      שעת יציאה מועדפת
      <input
        type="time"
        value={prefTime}
        onChange={(event) => setPrefTime(event.target.value)}
      />
    </label>
    <button
      type="button"
      className="btn btn-primary"
      onClick={handleGetRecommendation}
      disabled={recLoading || !eventId}
    >
      {recLoading ? 'מחשב התאמה...' : 'קבל המלצת AI'}
    </button>
  </div>

  {recError && (
    <div className="alert" role="alert">
      {recError}
    </div>
  )}

  {!recLoading && recRequested && !recError && !recommendation && (
    <p className="hint" style={{ marginBottom: 0 }}>
      לא נמצאה כרגע נסיעה פנויה שמתאימה להעדפות שלך.
    </p>
  )}

  {recommendation && (
    <div style={{ marginTop: '8px' }}>
      <p style={{ margin: '4px 0' }}>
        <strong>
          {recommendation.origin} · {directionLabels[recommendation.direction]}
        </strong>{' '}
        — התאמה של <strong>{recommendation.match_score}%</strong>
      </p>
      <ul style={{ margin: '6px 0' }}>
        {(recommendation.reasons || []).map((reason, idx) => (
          <li key={idx}>{reason}</li>
        ))}
      </ul>
      <button
        type="button"
        className="btn btn-secondary"
        disabled={requestedRideIds.includes(recommendation.id)}
        onClick={() => chooseRide(recommendation)}
      >
        {requestedRideIds.includes(recommendation.id)
          ? 'כבר נשלחה בקשה לנסיעה זו'
          : 'בחר נסיעה מומלצת זו'}
      </button>
    </div>
  )}
</div>
      {loading && <p role="status">טוען נהגים זמינים...</p>}
      {loadError && (
        <div className="alert" role="alert">
          {loadError}
        </div>
      )}
      {!loading && !loadError && rides.length === 0 && (
        <p>
          {hasActiveFilters
            ? 'לא נמצאו נסיעות התואמות לסינון שבחרת.'
            : 'עדיין לא פורסמו נסיעות לאירוע הזה.'}
        </p>
      )}
      <ul className="ride-list">
        {rides.map((ride) => {
          const isOwnRide = ride.driver_id === passengerId
          const hasSeats = getRequestDirections(ride).length > 0
          const alreadyRequested = requestedRideIds.includes(ride.id)
          return (
            <li
              className="ride-card"
              key={ride.id}
              style={{
                borderColor: selectedRideId === ride.id ? '#0b5ed7' : undefined,
              }}
            >
              <h3>
                {ride.origin} · {directionLabels[ride.direction]}
              </h3>
              {ride.direction !== 'return' && (
                <p>שעת יציאה בהלוך: {ride.departure_time?.slice(0, 5)}</p>
              )}
              {ride.direction !== 'outbound' && (
                <p>
                  שעת חזרה:{' '}
                  {(ride.direction === 'both'
                    ? ride.return_time
                    : ride.departure_time
                  )?.slice(0, 5)}
                </p>
              )}
              {ride.direction !== 'return' && (
                <p>מקומות פנויים בהלוך: {ride.seats_outbound}</p>
              )}
              {ride.direction !== 'outbound' && (
                <p>מקומות פנויים בחזור: {ride.seats_return}</p>
              )}
              {ride.pickup_notes && <p>נקודות איסוף: {ride.pickup_notes}</p>}
              <label>
                <input
                  type="radio"
                  name="selected-ride"
                  aria-label={`בחר נסיעה מ${ride.origin}`}
                  checked={selectedRideId === ride.id}
                 disabled={submitting || isOwnRide || !hasSeats || alreadyRequested}
                  onChange={() => chooseRide(ride)}
                />
                {isOwnRide
                  ? 'זו הנסיעה שלך'
                  : alreadyRequested
                    ? 'כבר נשלחה בקשה לנסיעה זו'
                    : !hasSeats
                      ? 'אין מקומות פנויים'
                      : 'בחרו בנסיעה זו'}
              </label>
              {requestedRideIds.includes(ride.id) && (
                <p>נשלחה בקשה הממתינה לאישור.</p>
              )}
            </li>
          )
        })}
      </ul>
      <form className="passenger-request-form" onSubmit={handleSendRideRequest}>
        {selectedRide && availableDirections.length > 0 && (
          <label className="passenger-request-direction">
            כיוון הבקשה
            <select
              aria-label="כיוון הבקשה"
              value={requestDirection}
              disabled={submitting || requestedRideIds.includes(selectedRideId)}
              onChange={(event) => {
                setRequestDirection(event.target.value)
                setSuccessMsg('')
                setErrorMsg('')
              }}
            >
              {availableDirections.map((direction) => (
                <option key={direction} value={direction}>
                  {directionLabels[direction]}
                </option>
              ))}
            </select>
          </label>
        )}
        <button
          type="submit"
          className="btn btn-primary"
          disabled={
            loading ||
            submitting ||
            !passengerId ||
            !availableDirections.includes(requestDirection) ||
            requestedRideIds.includes(selectedRideId)
          }
        >
          {submitting ? 'שולח בקשה...' : 'שלח בקשת הצטרפות'}
        </button>
        <button
          type="button"
          className="btn btn-secondary"
          onClick={onBack}
          disabled={submitting}
        >
          חזרה לאירוע
        </button>
      </form>
      {successMsg && (
        <p className="alert success" role="status">
          {successMsg}
        </p>
      )}
      {errorMsg && (
        <div className="alert" role="alert">
          {errorMsg}
        </div>
      )}
    </section>
  )
}