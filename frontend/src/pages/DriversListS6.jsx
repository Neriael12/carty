export default function DriversListS6({ eventId, onBack }) {
  return (
    <section className="card">
      <h2>רשימת נהגים זמינים (S6)</h2>
      <p className="hint">
        נטען עבור אירוע: <code>{eventId}</code>
      </p>
      <p>כאן יוצגו כרטיסי הנהגים (מוצא, שעה, מקומות) במשימה AB#82.</p>
      <button type="button" className="btn btn-primary" onClick={onBack}>
        חזרה ל-S4
      </button>
    </section>
  )
}