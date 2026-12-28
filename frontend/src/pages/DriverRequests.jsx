import { useState } from 'react'
import { apiRequest } from '../api'

const direction = { outbound: 'הלוך', return: 'חזור', both: 'הלוך וחזור' }
const status = { pending: 'ממתינה', approved: 'אושרה', rejected: 'נדחתה', cancelled: 'בוטלה' }

// AB#93 - Render incoming requests only for a ride owned by the driver.
export default function DriverRequests({ rideId }) {
  const [items, setItems] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function load() {
    setBusy(true)
    setError('')
    try {
      const data = await apiRequest('/api/rides/' + rideId + '/requests')
      setItems(data.items)
    } catch (err) {
      setItems(null)
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <section dir="rtl" aria-label="בקשות הצטרפות לנסיעה">
      <button type="button" className="btn btn-primary" onClick={load} disabled={busy}>
        {busy ? 'טוען בקשות…' : items ? 'רענון בקשות' : 'הצגת בקשות הצטרפות'}
      </button>
      {error && <p role="alert" className="alert">{error}</p>}
      {items && (
        <>
          <h4 role="status">{items.length ? `בקשות הצטרפות (${items.length})` : 'עדיין לא התקבלו בקשות לנסיעה זו.'}</h4>
          <ul className="checks-list">
            {items.map(item => (
              <li key={item.id}>
                <strong>{item.passenger_name || 'נוסע'}</strong>
                <span>{direction[item.direction]} · מקומות מבוקשים: {item.seats_requested}</span>
                <span>{status[item.status] || item.status}</span>
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  )
}
