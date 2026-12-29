import EventCodeGate from './pages/EventCodeGate'
import CreateEventS3 from './pages/CreateEventS3'
import EventS4 from './pages/EventS4'
import DriversListS6 from './pages/DriversListS6'
import InfraStats from './InfraStats'
import InfraUpdate from './InfraUpdate'
import PublishRideS5 from './pages/PublishRideS5'
import ApprovedContacts from './pages/ApprovedContacts'
import ProfileS8 from './pages/ProfileS8'
import MyRequestsS7 from './pages/MyRequestsS7'

import { useEffect, useState } from 'react'

function invitationFromLink() {
  const path = window.location.pathname.match(/^\/events?\/([a-zA-Z0-9_-]{1,128})\/?$/)
  return path?.[1] || new URLSearchParams(window.location.search).get('event_id') || ''
}

export default function App() {
  // S1 Auth state (AB#72, AB#73)
  const [authMode, setAuthMode] = useState('login')
  const [currentUser, setCurrentUser] = useState(() => {
    try {
      const saved = localStorage.getItem('carty_user')
      return saved ? JSON.parse(saved) : null
    } catch {
      return null
    }
  })
  const [loginEmail, setLoginEmail] = useState('')
  const [loginPassword, setLoginPassword] = useState('')
  const [regFullName, setRegFullName] = useState('')
  const [regEmail, setRegEmail] = useState('')
  const [regPhone, setRegPhone] = useState('')
  const [regPassword, setRegPassword] = useState('')
  const [authLoading, setAuthLoading] = useState(false)
  const [authError, setAuthError] = useState('')
  const [authSuccess, setAuthSuccess] = useState('')

  const [health, setHealth] = useState(null)
  const [healthError, setHealthError] = useState('')
  const [checks, setChecks] = useState([])
  const [checksStatus, setChecksStatus] = useState('')
  const [memberName, setMemberName] = useState('נריה אלבז')
  const [actionNote, setActionNote] = useState('בדיקת חיבור Frontend -> Backend -> Supabase')
  const [submitting, setSubmitting] = useState(false)
  const [recordsCount, setRecordsCount] = useState(null)

  // E2E - אייל מרסיאנו - חיפוש לפי שם חבר צוות
  const [searchName, setSearchName] = useState('')
  const [searchResults, setSearchResults] = useState(null)
  const [searchError, setSearchError] = useState('')
  const [searching, setSearching] = useState(false)

  // Keep the invitation's event when switching between driver and passenger flows.
  const [invitation, setInvitation] = useState(invitationFromLink)
  const [currentScreen, setCurrentScreen] = useState(() => invitation ? 'S4' : 'infra')
  // AB#77 - Keep the verified event when returning from S5 or S6.
  const [selectedEvent, setSelectedEvent] = useState(null)
  const selectedEventId = selectedEvent?.id || ''

  function handleGoToPublishRide(eventId) {
    if (!eventId || eventId !== selectedEventId) return
    setCurrentScreen('S5')
  }

  function handleGoToDrivers(eventId) {
    if (!eventId || eventId !== selectedEventId) return
    setCurrentScreen('S6')
  }
  async function searchInfraChecks(e) {
    e.preventDefault()

    const name = searchName.trim()
    if (!name) return

    setSearching(true)
    setSearchError('')
    setSearchResults(null)

    try {
      const res = await fetch(
        `/api/infra-checks/search?name=${encodeURIComponent(name)}`
      )

      const data = await res.json()

      if (!res.ok) {
        throw new Error(
          typeof data.detail === 'string'
            ? data.detail
            : `HTTP ${res.status}`
        )
      }

      setSearchResults(data.items || [])
    } catch (err) {
      setSearchError(`שגיאה בחיפוש: ${err.message}`)
    } finally {
      setSearching(false)
    }
  }

  async function fetchRecordsCount() {
    try {
      const res = await fetch('/api/infra-checks/count')
      const data = await res.json()
      if (res.ok) {
        setRecordsCount(data.count)
      }
    } catch (err) {
      setChecksStatus(`שגיאה בספירת רשומות: ${err.message}`)
    }
  }

  async function loadStatusAndChecks() {
    setHealthError('')
    try {
      const res = await fetch('/api/health')
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      const data = await res.json()
      setHealth(data)

      if (data.supabase_configured) {
        await loadInfraChecks()
      } else {
        setChecksStatus('Supabase עדיין לא הוגדר בקובץ .env (השרת פועל, ממתין למפתחות).')
      }
    } catch (err) {
      setHealth(null)
      setHealthError(`לא ניתן להתחבר לשרת Backend (${err.message})`)
    }
  }

  async function loadInfraChecks() {
    try {
      const res = await fetch('/api/infra-checks')
      const data = await res.json()
      if (!res.ok) {
        setChecksStatus(data.detail || `שגיאה (${res.status})`)
        return
      }
      setChecks(data.items || [])
      setChecksStatus('')
    } catch (err) {
      setChecksStatus(`שגיאה בטעינת נתונים מ-Supabase: ${err.message}`)
    }
  }

  async function handleSubmit(e) {
    e.preventDefault()
    if (!memberName.trim() || !actionNote.trim()) return
    setSubmitting(true)
    setChecksStatus('')
    try {
      const res = await fetch('/api/infra-checks', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          member_name: memberName.trim(),
          action_note: actionNote.trim(),
        }),
      })
      const data = await res.json()
      if (!res.ok) {
        setChecksStatus(data.detail || `שגיאה בשליחה (${res.status})`)
      } else {
        setActionNote('')
        await loadInfraChecks()
      }
    } catch (err) {
      setChecksStatus(`שגיאה בשליחה לשרת: ${err.message}`)
    } finally {
      setSubmitting(false)
    }
  }

  async function handleRegister(e) {
    e.preventDefault()
    setAuthError('')
    setAuthSuccess('')
    setAuthLoading(true)
    try {
      const res = await fetch('/api/auth/register', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          full_name: regFullName.trim(),
          email: regEmail.trim(),
          phone: regPhone.trim(),
          password: regPassword,
        }),
      })
      const data = await res.json()
      if (!res.ok) {
        throw new Error(
          typeof data.detail === 'string'
            ? data.detail
            : `שגיאה בהרשמה (HTTP ${res.status})`
        )
      }
      localStorage.setItem('carty_token', data.access_token)
      localStorage.setItem('carty_user', JSON.stringify(data.user))
      setCurrentUser(data.user)
      setAuthSuccess(`ברוך הבא ל-CARTY, ${data.user.full_name}!`)
      setRegPassword('')
    } catch (err) {
      setAuthError(err.message)
    } finally {
      setAuthLoading(false)
    }
  }

  async function handleLogin(e) {
    e.preventDefault()
    setAuthError('')
    setAuthSuccess('')
    setAuthLoading(true)
    try {
      const res = await fetch('/api/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          email: loginEmail.trim(),
          password: loginPassword,
        }),
      })
      const data = await res.json()
      if (!res.ok) {
        throw new Error(
          typeof data.detail === 'string'
            ? data.detail
            : `שגיאה בהתחברות (HTTP ${res.status})`
        )
      }
      localStorage.setItem('carty_token', data.access_token)
      localStorage.setItem('carty_user', JSON.stringify(data.user))
      setCurrentUser(data.user)
      setAuthSuccess(`התחברת בהצלחה, ${data.user.full_name}!`)
      setLoginPassword('')
    } catch (err) {
      setAuthError(err.message)
    } finally {
      setAuthLoading(false)
    }
  }

  function handleLogout() {
    setSelectedEvent(null)
    setCurrentScreen(invitation ? 'S4' : 'infra')
    localStorage.removeItem('carty_token')
    localStorage.removeItem('carty_user')
    setCurrentUser(null)
    setAuthSuccess('')
    setAuthError('')
  }

  useEffect(() => {
    loadStatusAndChecks()
    const token = localStorage.getItem('carty_token')
    if (token) {
      fetch('/api/auth/me', {
        headers: { Authorization: `Bearer ${token}` },
      })
        .then((res) => (res.ok ? res.json() : Promise.reject()))
        .then((data) => {
          if (data?.user) {
            setCurrentUser(data.user)
            localStorage.setItem('carty_user', JSON.stringify(data.user))
          }
        })
        .catch(() => {
          localStorage.removeItem('carty_token')
          localStorage.removeItem('carty_user')
          setCurrentUser(null)
        })
    }
  }, [])

  if (currentScreen === 'S3' && currentUser) {
    return (
      <CreateEventS3
        organizer={currentUser.full_name}
        onBack={() => setCurrentScreen('infra')}
        onUpdated={event => setSelectedEvent(prev => {
          if (prev?.id !== event.id) return prev
          return event.status === 'cancelled' ? null : event
        })}
        onCreated={id => {
          setInvitation('')
          window.history.replaceState(null, '', '/')
          setSelectedEvent({ id })
        }}
        onExpired={() => {
          handleLogout()
          setCurrentScreen('infra')
          setAuthMode('login')
          setAuthError('יש להתחבר מחדש כדי ליצור אירוע.')
        }}
      />
    )
  }

  return (
    <div className="page">
      <header className="hero">
        <div className="badge">Sprint 1 – מערכת CARTY</div>
        <h1>CARTY</h1>
        <p className="subtitle">
          אפליקציית קארפול חכמה לאירועים — חיבור מאובטח ונוח בין נהגים לטרמפיסטים
        </p>
        <div className="hero-actions">
          {currentUser && (
            <button
              className="btn btn-primary"
              type="button"
              onClick={() => setCurrentScreen('S3')}
            >
              יצירה וניהול אירועים
            </button>
          )}
              {currentUser && (
          <button
            className="btn btn-primary"
            type="button"
            onClick={() => setCurrentScreen('S7')}
          >
            הבקשות שלי (S7)
          </button>
        )}
          {currentUser && (
            <button
              className="btn btn-primary"
              type="button"
              onClick={() => setCurrentScreen('contacts')}
            >
              אנשי קשר מאושרים
            </button>
          )}
          {currentUser && (
            <button
              className="btn btn-primary"
              type="button"
              onClick={() => setCurrentScreen('S8')}
            >
              פרופיל אישי (S8)
            </button>
          )}
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => setCurrentScreen(currentScreen === 'infra' ? 'S4' : 'infra')}
          >
            {currentScreen === 'infra' ? 'מעבר למסך אירוע (S4)' : 'חזרה למסך הראשי'}
          </button>
          {currentScreen === 'infra' && (
            <button className="btn btn-primary" onClick={loadStatusAndChecks}>
              רענן סטטוס מערכת
            </button>
          )}
        </div>
      </header>

      <main className="container">
        {currentScreen === 'contacts' && currentUser && (
          <ApprovedContacts
            onBack={() => setCurrentScreen('infra')}
            onExpired={() => {
              handleLogout()
              setCurrentScreen('infra')
              setAuthMode('login')
              setAuthError('יש להתחבר מחדש כדי לצפות באנשי קשר.')
            }}
          />
        )}
        {currentScreen === 'S8' && currentUser && (
          <ProfileS8
            currentUser={currentUser}
            onUpdated={setCurrentUser}
            onBack={() => setCurrentScreen('infra')}
            onExpired={() => {
              handleLogout()
              setCurrentScreen('infra')
              setAuthMode('login')
              setAuthError('יש להתחבר מחדש כדי לעדכן פרופיל.')
            }}
          />
        )}
            {currentScreen === 'S7' && currentUser && (
          <MyRequestsS7
            onBack={() => setCurrentScreen('infra')}
            onExpired={() => {
              handleLogout()
              setCurrentScreen('infra')
              setAuthMode('login')
              setAuthError('יש להתחבר מחדש כדי לצפות בבקשות.')
            }}
          />
        )}
        {currentScreen === 'S4' && invitation && !selectedEventId && (
          <EventCodeGate invitation={invitation}
            onJoined={setSelectedEvent} />
        )}
        {currentScreen === 'S4' && (!invitation || selectedEventId) && (
          <EventS4
            details={selectedEvent}
            eventId={selectedEventId}
            currentUser={currentUser}
            onSelectPassenger={handleGoToDrivers}
            onSelectDriver={handleGoToPublishRide}
          />
        )}
        {currentScreen === 'S5' && (
          <PublishRideS5
            key={`${selectedEventId}:${currentUser?.id || ''}`}
            eventId={selectedEventId}
            currentUser={currentUser}
            onBack={() => setCurrentScreen('S4')}
          />
        )}
        {currentScreen === 'S6' && (
          <DriversListS6
            key={`${selectedEventId}:${currentUser?.id || ''}`}
            eventId={selectedEventId}
            passengerId={currentUser?.id || ''}
            onBack={() => setCurrentScreen('S4')}
          />
        )}
        {/* S1: התחברות והרשמה לחשבון (AB#72, AB#73) */}
        <section className="card">
          <h2>כניסה והצטרפות ל-CARTY</h2>
          {currentUser ? (
            <div className="user-banner">
              <div>
                <strong>מחובר בתור: {currentUser.full_name}</strong>
                <p style={{ margin: '4px 0 0', color: '#475569', fontSize: '0.9rem' }}>
                  {currentUser.email} • {currentUser.phone}
                </p>
              </div>
              <button type="button" className="btn btn-secondary" onClick={handleLogout}>
                התנתק
              </button>
            </div>
          ) : (
            <>
              <div className="auth-tabs">
                <button
                  type="button"
                  className={`tab-btn ${authMode === 'login' ? 'active' : ''}`}
                  onClick={() => {
                    setAuthMode('login')
                    setAuthError('')
                    setAuthSuccess('')
                  }}
                >
                  התחברות
                </button>
                <button
                  type="button"
                  className={`tab-btn ${authMode === 'register' ? 'active' : ''}`}
                  onClick={() => {
                    setAuthMode('register')
                    setAuthError('')
                    setAuthSuccess('')
                  }}
                >
                  הרשמה חדשה
                </button>
              </div>

              {authMode === 'login' ? (
                <form className="auth-form" onSubmit={handleLogin}>
                  <input
                    type="email"
                    placeholder="כתובת אימייל"
                    value={loginEmail}
                    onChange={(e) => setLoginEmail(e.target.value)}
                    required
                  />
                  <input
                    type="password"
                    placeholder="סיסמה"
                    value={loginPassword}
                    onChange={(e) => setLoginPassword(e.target.value)}
                    required
                  />
                  <button
                    type="submit"
                    className="btn btn-primary"
                    disabled={authLoading || !health?.supabase_configured}
                  >
                    {authLoading ? 'מתחבר...' : 'התחברות ל-CARTY'}
                  </button>
                </form>
              ) : (
                <form className="auth-form" onSubmit={handleRegister}>
                  <input
                    type="text"
                    placeholder="שם מלא"
                    value={regFullName}
                    onChange={(e) => setRegFullName(e.target.value)}
                    minLength={2}
                    required
                  />
                  <input
                    type="email"
                    placeholder="כתובת אימייל"
                    value={regEmail}
                    onChange={(e) => setRegEmail(e.target.value)}
                    required
                  />
                  <input
                    type="tel"
                    placeholder="מספר טלפון (למשל 0501234567)"
                    value={regPhone}
                    onChange={(e) => setRegPhone(e.target.value)}
                    minLength={9}
                    required
                  />
                  <input
                    type="password"
                    placeholder="סיסמה (לפחות 6 תווים)"
                    value={regPassword}
                    onChange={(e) => setRegPassword(e.target.value)}
                    minLength={6}
                    required
                  />
                  <button
                    type="submit"
                    className="btn btn-primary"
                    disabled={authLoading || !health?.supabase_configured}
                  >
                    {authLoading ? 'רושם חשבון...' : 'הרשמה ל-CARTY'}
                  </button>
                </form>
              )}
            </>
          )}
          {authError && <div className="alert">{authError}</div>}
          {authSuccess && <div className="alert success">{authSuccess}</div>}
        </section>

        {currentScreen === 'infra' && <>
        <section className="card">
          <h2>סטטוס תשתית (Frontend ↔ Backend ↔ Supabase)</h2>
          <div className="status-grid">
            <div className="status-box ok">
              <span className="dot" />
              <div>
                <strong>Frontend (React + Vite)</strong>
                <p>פעיל ב-Docker Container (פורט 5173)</p>
              </div>
            </div>

            <div className={`status-box ${health ? 'ok' : 'err'}`}>
              <span className="dot" />
              <div>
                <strong>Backend (Python FastAPI)</strong>
                <p>
                  {health
                    ? 'מחובר ופעיל (פורט 8000)'
                    : healthError || 'בודק חיבור...'}
                </p>
              </div>
            </div>

            <div
              className={`status-box ${
                health?.supabase_configured ? 'ok' : 'warn'
              }`}
            >
              <span className="dot" />
              <div>
                <strong>Supabase (Cloud DB)</strong>
                <p>
                  {health?.supabase_configured
                    ? 'מוגדר בקובץ .env'
                    : 'ממתין להזנת SUPABASE_URL ו-SUPABASE_KEY בקובץ .env'}
                </p>
              </div>
            </div>
          </div>
        </section>

        <section className="card">
          <h2>בדיקת קריאה וכתיבה מקצה לקצה (End-to-End)</h2>
          <p className="hint">
            טופס זה שולח בקשת POST אל ה-Backend הכותבת לטבלת{' '}
            <code>infra_checks</code> ב-Supabase, וקורא ממנה את הרשומות העדכניות.
          </p>

          <form className="check-form" onSubmit={handleSubmit}>
            <input
              type="text"
              placeholder="שם חבר הצוות"
              value={memberName}
              onChange={(e) => setMemberName(e.target.value)}
              required
            />
            <input
              type="text"
              placeholder="תיאור פעולת הבדיקה"
              value={actionNote}
              onChange={(e) => setActionNote(e.target.value)}
              required
            />
            <button
              type="submit"
              className="btn btn-primary"
              disabled={submitting || !health}
            >
              {submitting ? 'שולח...' : 'בצע כתיבה ל-Supabase'}
            </button>
          </form>

          {checksStatus && <div className="alert">{checksStatus}</div>}

          {checks.length > 0 && (
            <ul className="checks-list">
              {checks.map((item) => (
                <li key={item.id}>
                  <span className="member">{item.member_name}</span>
                  <span className="note">{item.action_note}</span>
                  <span className="time">
                    {new Date(item.created_at).toLocaleString('he-IL')}
                  </span>
                </li>
              ))}
            </ul>
          )}

          <div style={{ marginTop: '16px', display: 'flex', alignItems: 'center', gap: '12px' }}>
            <button type="button" className="btn btn-primary" onClick={fetchRecordsCount} disabled={!health}>
              הצג מספר רשומות ב-infra_checks
            </button>
            {recordsCount !== null && (
              <strong>סה"כ רשומות: {recordsCount}</strong>
            )}
          </div>
        </section>

        <InfraStats configured={health?.supabase_configured} />

        {/* E2E - יוסף שמידט - עדכון רשומת בדיקה קיימת */}
        <InfraUpdate
          configured={health?.supabase_configured}
          checks={checks}
          onUpdated={loadInfraChecks}
        />

        {/* E2E - אייל מרסיאנו */}
        <section className="card">
          <h2>חיפוש רשומות לפי שם חבר צוות</h2>

          <p className="hint">
            חיפוש רשומות בטבלת infra_checks באמצעות
            בקשת GET לשרת ושליפת נתונים מ-Supabase.
          </p>

          <form className="check-form" onSubmit={searchInfraChecks}>
            <input
              type="text"
              placeholder="הזן שם חבר צוות"
              value={searchName}
              onChange={(e) => setSearchName(e.target.value)}
              maxLength={100}
              required
            />

            <button
              type="submit"
              className="btn btn-primary"
              disabled={
                searching ||
                !health?.supabase_configured ||
                !searchName.trim()
              }
            >
              {searching ? 'מחפש...' : 'חיפוש'}
            </button>
          </form>

          {searchError && (
            <div className="alert">{searchError}</div>
          )}

          {searchResults !== null && (
            <div>
              <p>נמצאו {searchResults.length} תוצאות</p>

              {searchResults.length === 0 && (
                <p>לא נמצאו רשומות מתאימות.</p>
              )}

              <ul className="checks-list">
                {searchResults.map((item) => (
                  <li key={item.id}>
                    <span className="member">
                      {item.member_name}
                    </span>
                    <span className="note">
                      {item.action_note}
                    </span>
                    <span className="time">
                      {new Date(item.created_at).toLocaleString('he-IL')}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </section>
        </>}
      </main>
    </div>
  )
}
