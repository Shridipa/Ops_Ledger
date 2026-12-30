// The only file that talks to the backend.
async function call(path, body) {
  const res = await fetch(`/api${path}`, body === undefined ? undefined : {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error(data.detail || `Request failed (${res.status})`)
  return data
}
export const getState = () => call('/state')
export const sendChat = (session_id, message, chaos) => call('/chat', { session_id, message, chaos })
export const approve = (id, chaos, session_id) => call(`/actions/${encodeURIComponent(id)}/approve`, { chaos, session_id })
export const reset = () => call('/reset', {})
export const rupees = (paise) => new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR' }).format((paise || 0) / 100)
