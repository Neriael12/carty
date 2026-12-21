import { useState } from 'react'

export default function InfraStats({ configured }) {
  const [memberName, setMemberName] = useState('מאיר פיינטוך')
  const [stats, setStats] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  async function loadStats(event) {
    event.preventDefault()
    setLoading(true)
    setError('')
    setStats(null)
    try {
      const res = await fetch(`/api/infra-checks/stats?member_name=${encodeURIComponent(memberName.trim())}`)
      const data = await res.json()
      if (!res.ok) throw new Error(typeof data.detail === 'string' ? data.detail : `HTTP ${res.status}`)
      setStats(data)
    } catch (err) {
      setError(`לא ניתן לטעון את הסטטיסטיקה: ${err.message}`)
    } finally {
      setLoading(false)
    }
  }

  return (
    <section className="card">
      <h2>סטטיסטיקת בדיקות לפי חבר צוות</h2>
      <form className="check-form" onSubmit={loadStats}>
        <input
          aria-label="שם חבר צוות לסטטיסטיקה"
          value={memberName}
          onChange={(event) => { setMemberName(event.target.value); setStats(null) }}
          maxLength={100}
          required
        />
        <button className="btn btn-primary" disabled={loading || !configured || !memberName.trim()}>
          {loading ? 'טוען...' : 'הצג סטטיסטיקה'}
        </button>
      </form>
      {error && <div className="alert" role="alert">{error}</div>}
      {stats && (
        <p role="status">
          סך הכול {stats.total_count} בדיקות; מתוכן {stats.member_count} של {stats.member_name}.
        </p>
      )}
    </section>
  )
}
