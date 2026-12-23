import { useEffect, useState } from 'react'

// AB#89 - חשיפת פרטי קשר מאובטחת רק לאחר אישור בקשת הצטרפות
export default function ApprovedContacts({ onBack, onExpired }) {
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let cancelled = false

    async function loadContacts() {
      const token = localStorage.getItem('carty_token')
      if (!token) {
        onExpired()
        return
      }

      setLoading(true)
      setError('')
      try {
        const res = await fetch('/api/ride-requests/approved-contacts', {
          headers: { Authorization: `Bearer ${token}` },
        })
        if (res.status === 401) {
          onExpired()
          return
        }
        const data = await res.json().catch(() => ({}))
        if (!res.ok) {
          throw new Error(data.detail || `שגיאה בטעינת אנשי קשר (${res.status})`)
        }
        if (!cancelled) {
          setItems(Array.isArray(data.items) ? data.items : [])
        }
      } catch (err) {
        if (!cancelled) {
          setError(err.message)
        }
      } finally {
        if (!cancelled) {
          setLoading(false)
        }
      }
    }

    loadContacts()
    return () => {
      cancelled = true
    }
  }, [])

  return (
    <section className="card" dir="rtl">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '12px' }}>
        <h2>אנשי קשר לנסיעות מאושרות</h2>
        <button type="button" className="btn btn-secondary" onClick={onBack}>
          חזרה לדף הבית
        </button>
      </div>
      <p className="hint">
        פרטי הטלפון והאימייל מוצגים רק עבור בקשות הצטרפות שאושרו.
      </p>

      {loading && <p>טוען פרטי קשר...</p>}
      {error && <div className="alert">{error}</div>}
      {!loading && !error && items.length === 0 && (
        <div className="status-box">אין עדיין נסיעות מאושרות לחשיפת פרטי קשר.</div>
      )}

      <div style={{ display: 'grid', gap: '10px', marginTop: '12px' }}>
        {items.map((item) => (
          <div key={item.request_id} className="status-box ok" style={{ flexDirection: 'column', gap: '4px' }}>
            <div>
              <strong>{item.full_name}</strong> ({item.contact_role === 'driver' ? 'נהג' : 'טרמפיסט'})
            </div>
            <div>טלפון: <code dir="ltr">{item.phone}</code> • אימייל: <code dir="ltr">{item.email}</code></div>
            <div style={{ fontSize: '0.9rem', color: '#475569' }}>
              מוצא: {item.origin} • שעה: {item.departure_time}
            </div>
          </div>
        ))}
      </div>
    </section>
  )
}
