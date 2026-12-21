export default function EventS4({
  eventId,
  onSelectPassenger,
  onSelectDriver,
  currentUser,
}) {
  return (
    <section className="card">
      <h2>הנסיעה שלך לאירוע</h2>
      {!eventId && (
        <p className="alert">
          כדי לבחור נסיעה, פתחו את קישור האירוע שקיבלתם מהמארגן.
        </p>
      )}
      {eventId && !currentUser && (
        <p className="hint">יש להתחבר לחשבון כדי להשתתף בנסיעות לאירוע.</p>
      )}
      <div style={{ display: 'flex', gap: '12px', marginTop: '16px' }}>
        <button
          type="button"
          className="btn btn-primary"
          disabled={!eventId || !currentUser}
          onClick={() => onSelectDriver(eventId)}
        >
          נהג - הצע נסיעה
        </button>
        <button
          type="button"
          className="btn btn-primary"
          disabled={!eventId || !currentUser}
          onClick={() => onSelectPassenger(eventId)}
        >
          טרמפיסט
        </button>
      </div>
    </section>
  )
}
