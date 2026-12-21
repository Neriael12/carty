export default function EventS4({ eventId = '1', onSelectPassenger }) {
  return (
    <section className="card">
      <h2>מסך אירוע (S4)</h2>
      <p className="hint">מזהה אירוע נוכחי: <code>{eventId}</code></p>
      <div style={{ display: 'flex', gap: '12px', marginTop: '16px' }}>
        <button
          type="button"
          className="btn btn-primary"
          onClick={() => onSelectPassenger(eventId)}
        >
          טרמפיסט
        </button>
      </div>
    </section>
  )
}