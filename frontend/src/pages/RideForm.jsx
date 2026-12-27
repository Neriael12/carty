import { useState } from 'react'

export default function RideForm({
  initialValues = {},
  approved = {},
  busy,
  error,
  onSubmit,
  submitLabel = 'פרסם נסיעה',
  editing = false,
}) {
  const [values, setValues] = useState(() => ({
    origin: initialValues.origin || '',
    direction: initialValues.direction || 'outbound',
    departure_time: initialValues.departure_time?.slice(0, 5) || '',
    return_time: initialValues.return_time?.slice(0, 5) || '',
    seats_outbound: initialValues.seats_outbound ?? 1,
    seats_return: initialValues.seats_return ?? 1,
    pickup_notes: initialValues.pickup_notes || '',
    has_fee: initialValues.has_fee || false,
    fee_amount: initialValues.fee_amount ?? '',
    gender_preference: initialValues.gender_preference || 'any',
  }))
  function change(event) {
    const { name, value, type, checked } = event.target
    setValues((current) => ({
      ...current,
      [name]: type === 'checkbox' ? checked : value,
    }))
  }
  function submit(event) {
    event.preventDefault()
    if (busy) return
    onSubmit({
      ...values,
      origin: values.origin.trim(),
      return_time: values.direction === 'both' ? values.return_time : null,
      seats_outbound:
        values.direction === 'return' ? 0 : Number(values.seats_outbound),
      seats_return:
        values.direction === 'outbound' ? 0 : Number(values.seats_return),
      pickup_notes: values.pickup_notes.trim() || null,
      fee_amount: values.has_fee ? values.fee_amount : '0',
    })
  }
  return (
    <form className="ride-form" onSubmit={submit}>
      <label>
        מיקום יציאה
        <input
          name="origin"
          value={values.origin}
          onChange={change}
          required
          maxLength={200}
          disabled={busy}
        />
      </label>
      <label>
        כיוון הנסיעה
        <select
          aria-label="כיוון הנסיעה"
          name="direction"
          value={values.direction}
          onChange={change}
          disabled={busy}
        >
          <option value="outbound" disabled={approved.return > 0}>
            הלוך
          </option>
          <option value="return" disabled={approved.outbound > 0}>
            חזור
          </option>
          <option value="both">הלוך וחזור</option>
        </select>
      </label>
      <label>
        {values.direction === 'return' ? 'שעת חזרה' : 'שעת יציאה'}
        <input
          type="time"
          name="departure_time"
          value={values.departure_time}
          onChange={change}
          required
          disabled={busy}
        />
      </label>
      {values.direction === 'both' && (
        <label>
          שעת חזרה
          <input
            type="time"
            name="return_time"
            value={values.return_time}
            onChange={change}
            required
            disabled={busy}
          />
        </label>
      )}
      {values.direction !== 'return' && (
        <label>
          {editing ? 'סך המקומות בהלוך' : 'מקומות פנויים בהלוך'}
          <input
            type="number"
            name="seats_outbound"
            value={values.seats_outbound}
            onChange={change}
            min={Math.max(1, approved.outbound || 0)}
            max="8"
            required
            disabled={busy}
          />
        </label>
      )}
      {values.direction !== 'outbound' && (
        <label>
          {editing ? 'סך המקומות בחזור' : 'מקומות פנויים בחזור'}
          <input
            type="number"
            name="seats_return"
            value={values.seats_return}
            onChange={change}
            min={Math.max(1, approved.return || 0)}
            max="8"
            required
            disabled={busy}
          />
        </label>
      )}
      {editing && (
        <p className="hint">
          מספר המקומות הכולל כולל נוסעים שכבר אושרו. המקומות הפנויים יחושבו לאחר
          השמירה.
        </p>
      )}
      <label>
        נקודות איסוף בדרך (רשות)
        <textarea
          name="pickup_notes"
          value={values.pickup_notes}
          onChange={change}
          maxLength={500}
          rows={3}
          disabled={busy}
        />
      </label>
      <label>
        העדפת נוסעים
        <select
          aria-label="העדפת נוסעים"
          name="gender_preference"
          value={values.gender_preference}
          onChange={change}
          disabled={busy}
        >
          <option value="any">ללא העדפה</option>
          <option value="male">גברים</option>
          <option value="female">נשים</option>
        </select>
      </label>
      <label className="checkbox-label">
        <input
          type="checkbox"
          name="has_fee"
          checked={values.has_fee}
          onChange={change}
          disabled={busy}
        />
        השתתפות בהוצאות
      </label>
      {values.has_fee && (
        <label>
          סכום בשקלים
          <input
            type="number"
            name="fee_amount"
            value={values.fee_amount}
            onChange={change}
            min="0.01"
            max="999999.99"
            step="0.01"
            required
            disabled={busy}
          />
        </label>
      )}
      {error && (
        <div className="alert" role="alert">
          {error}
        </div>
      )}
      <button className="btn btn-primary" disabled={busy}>
        {busy ? 'שומר...' : submitLabel}
      </button>
    </form>
  )
}
