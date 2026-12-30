import { useEffect, useRef } from 'react'
import { rupees } from './api.js'

export default function ApprovalDialog({ proposal, busy, onClose, onConfirm }) {
  const ref = useRef(null)
  useEffect(() => {
    const dialog = ref.current
    if (dialog && !dialog.open) dialog.showModal()
    return () => { if (dialog?.open) dialog.close() }
  }, [])
  return <dialog ref={ref} onClose={onClose} aria-labelledby="approval-title" aria-describedby="approval-warning">
    <p className="eyebrow">Final review · No payment sent yet</p>
    <h2 id="approval-title">Send this refund?</h2>
    <strong className="amount">{rupees(proposal.total_paise)}</strong>
    <p className="muted"><b>Order {proposal.order_id}</b><br />Reason: {proposal.reason}</p>
    <table><tbody>{proposal.lines.map((l) => <tr key={l.label}><td>{l.label}</td><td className="money">{rupees(l.amount_paise)}</td></tr>)}</tbody></table>
    <p className="citations">Policy: {proposal.citations.map((c) => <span className="cite" key={c}>{c}</span>)}</p>
    <p id="approval-warning" className="warning">This order cannot be refunded again. Only send this refund if the amount, reason and policy above are correct. If the gateway confirms no refund, the shipment will be reinstated.</p>
    <div className="actions">
      <button onClick={onClose} disabled={busy}>Not now</button>
      <button className="primary" onClick={onConfirm} disabled={busy}>{busy ? 'Sending…' : `Send ${rupees(proposal.total_paise)}`}</button>
    </div>
  </dialog>
}
