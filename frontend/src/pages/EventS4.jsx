import './EventS4.css'

// AB#77 - Display the calendar date without converting it to a different time zone.
function formatDate(value) {
  return value.split('-').reverse().join('/')
}

function formatTime(value) {
  return value.replace(/^(\d):/, '0$1:').slice(0, 5)
}

export default function EventS4({
  eventId,
  details,
  onSelectPassenger,
  onSelectDriver,
  currentUser,
}) {
  if (!eventId) {
    return (
      <section className="card" dir="rtl">
        <h2>כניסה לאירוע</h2>
        <p className="alert">כדי לבחור נסיעה, פתחו את קישור האירוע שקיבלתם מהמארגן.</p>
      </section>
    )
  }

  const event = details?.id === eventId ? details : null
  return (
    <section className="card event-s4" dir="rtl" aria-labelledby="event-heading">
      <h2 id="event-heading">{event?.title || 'הנסיעה שלך לאירוע'}</h2>
      {event?.title && (
        <dl>
          <div><dt>מיקום</dt><dd>{event.location}</dd></div>
          <div><dt>תאריך</dt><dd dir="ltr">{formatDate(event.event_date)}</dd></div>
          <div>
            <dt>{event.end_time ? 'שעות האירוע' : 'שעת התחלה'}</dt>
            <dd dir="ltr">
              {formatTime(event.start_time)}
              {event.end_time && ' – ' + formatTime(event.end_time)}
            </dd>
          </div>
        </dl>
      )}
      <h3>איך תרצו להגיע?</h3>
      {!currentUser && (
        <p className="hint">כדי לבחור תפקיד, התחברו לחשבון בטופס למטה.</p>
      )}
      <div className="role-actions">
        <button type="button" className="btn btn-primary" disabled={!currentUser}
          onClick={() => onSelectDriver(eventId)}>
          הצע נסיעה (נהג)
        </button>
        <button type="button" className="btn btn-primary" disabled={!currentUser}
          onClick={() => onSelectPassenger(eventId)}>
          חפש נסיעה (טרמפיסט)
        </button>
      </div>
    </section>
  )
}
