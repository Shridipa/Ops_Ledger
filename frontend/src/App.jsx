import { useEffect, useState } from 'react'
import * as api from './api.js'
import Chat from './Chat.jsx'
import Tables from './Tables.jsx'
import ApprovalDialog from './ApprovalDialog.jsx'

export default function App() {
  const [session, setSession] = useState(() => crypto.randomUUID())
  const [messages, setMessages] = useState([])
  const [proposal, setProposal] = useState(null)
  const [data, setData] = useState({ orders: [], refunds: [], steps: [] })
  const [chaos, setChaos] = useState(false)
  const [open, setOpen] = useState(false)
  const [busy, setBusy] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [outcome, setOutcome] = useState(null)
  const [highlightOrder, setHighlightOrder] = useState(null)
  const [trace, setTrace] = useState([])

  async function refresh() { setData(await api.getState()) }
  useEffect(() => { refresh().catch((e) => setError(e.message)).finally(() => setLoading(false)) }, [])

  async function run(task, failureMessage = 'Request failed') {
    if (busy) return
    setBusy(true); setError('')
    try { await task() }
    catch (e) { setError(`${failureMessage}: ${e.message}. Check refund history and activity before retrying.`) }
    finally {
      try { await refresh() } catch (e) { setError(`Could not refresh ledger: ${e.message}`) }
      setBusy(false)
    }
  }

  function show(res, appendTrace = false) {
    setMessages((m) => [...m, { from: 'agent', text: res.reply, citations: res.citations || [] }])
    setProposal(res.proposal || null)
    const incomingTrace = res.trace || res.steps || []
    if (appendTrace) setTrace((current) => [...current, ...incomingTrace])
    else setTrace(incomingTrace)
  }

  const send = (text) => run(async () => {
    setMessages((m) => [...m, { from: 'user', text }])
    setProposal(null); setOutcome(null)
    show(await api.sendChat(session, text, chaos))
  }, 'The message could not be checked. No payment was initiated')

  const confirm = () => run(async () => {
    if (!proposal) return
    const order = proposal.order_id
    setOpen(false)
    const res = await api.approve(proposal.action_id, chaos, session)
    show(res, true); setOutcome(res.result || null); setHighlightOrder(order)
    if (res.retry_count > 0) setMessages((m) => [...m, { from: 'agent', text: `Recovery complete: ${res.retry_count} simulated gateway failures were retried using the same refund request key.` }])
  }, 'Approval response was not confirmed. Payment status may be unknown; do not retry until you check the ledger')

  const resetDemo = () => {
    if (!window.confirm('Reset all demo refunds, actions and gateway attempt counters?')) return
    run(async () => {
      await api.reset()
      setMessages([]); setProposal(null); setOutcome(null); setHighlightOrder(null); setTrace([]); setData({ orders: [], refunds: [], steps: [] })
      setSession(crypto.randomUUID())
    })
  }

  const result = outcome
  return <>
    <main>
      <Chat messages={messages} proposal={proposal} busy={busy} error={error} result={result}
        onSend={send} onReview={() => setOpen(true)} onChaos={() => setChaos(true)} />
      <Tables {...data} trace={trace} loading={loading} chaos={chaos} highlightOrder={highlightOrder} onChaos={setChaos} onReset={resetDemo} />
    </main>
    {open && proposal && <ApprovalDialog proposal={proposal} busy={busy} onClose={() => setOpen(false)} onConfirm={confirm} />}
  </>
}
