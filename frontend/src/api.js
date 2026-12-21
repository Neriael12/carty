export async function apiRequest(path, options = {}) {
  const token = localStorage.getItem('carty_token')
  const response = await fetch(path, {
    ...options,
    headers: {
      ...(options.body ? { 'Content-Type': 'application/json' } : {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...options.headers,
    },
  })
  const data = await response.json()
  if (!response.ok) {
    throw new Error(
      typeof data.detail === 'string'
        ? data.detail
        : 'יש לבדוק את פרטי הטופס ולנסות שוב.',
    )
  }
  return data
}
