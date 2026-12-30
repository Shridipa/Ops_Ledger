import { useEffect, useRef } from 'react'
import { rupees } from './api.js'

const POLICY_FILES = { RF: 'refund-policy.md', AD: '02_refund_addendum_2026_10.md', DG: '09_damaged_defective.md', AT: '07_account_tiers.md', WR: '05_warranty.md', RG: '06_regional_exceptions.md', FE: '04_fraud_escalation.md', PY: '10_payments.md', SH: '03_shipping_sla.md', CN: '08_cancellation.md' }
const policyUrl = (citation) => {
  const file = POLICY_FILES[String(citation).split(' ')[0]]
  return file ? `https://github.com/Shridipa/Ops_Ledger/blob/feature/hybrid-policy-retrieval/policies/${file}` : 'https://github.com/Shridipa/Ops_Ledger/tree/feature/hybrid-policy-retrieval/policies'
}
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
    <p className="citations">Policy: {proposal.citations.map((c) => <a className="cite" href={policyUrl(c)} target="_blank" rel="noreferrer" key={c}>{c}</a>)}</p>
    <p id="approval-warning" className="warning">Approving submits this refund to the payment gateway. If successful, it is recorded and cannot be undone here; duplicate refunds are blocked. If the gateway confirms no refund occurred, the shipment is reinstated. If the gateway status is uncertain, the request is escalated for review. Check the amount, reason and policy above before sending.</p>
    <div className="actions">
      <button autoFocus onClick={onClose} disabled={busy}>Not now</button>
      <button className="primary" onClick={onConfirm} disabled={busy}>{busy ? 'Sending…' : `Send ${rupees(proposal.total_paise)}`}</button>
    </div>
  </dialog>
}
