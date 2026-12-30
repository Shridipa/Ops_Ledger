import { rupees } from './api.js'
import { label } from './labels.js'

const TONE = { ESCALATED: 'bad', COMPENSATED: 'warn', REFUNDED: 'good', DELIVERED: 'good', SHIPPED: 'good' }
function Status({ value }) { return <span className={`status ${TONE[String(value || '').toUpperCase()] || ''}`}>{label(value)}</span> }

function Table({ title, head, rows, empty, highlightOrder }) {
  return <section className="data-section"><h2>{title}</h2><div className="scroll"><table>
    <thead><tr>{head.map((h) => <th key={h}>{h}</th>)}</tr></thead>
    <tbody>{rows.length ? rows.map((r, i) => <tr key={i} className={r[0] === highlightOrder ? 'updated-row' : ''}>{r.map((c, j) => <td className={j === 2 && title === 'Orders' || j === 1 && title === 'Refund history' ? 'money' : ''} key={j}>{c}</td>)}</tr>) : <tr><td colSpan={head.length} className="empty">{empty}</td></tr>}</tbody>
  </table></div></section>
}

export default function Tables({ orders = [], refunds = [], steps = [], loading, chaos, highlightOrder, onChaos, onReset }) {
  return <aside>
    <div className="side-controls">
      <label><input type="checkbox" checked={chaos} onChange={(e) => onChaos(e.target.checked)} /> Chaos Mode (simulate failures)</label>
      <button onClick={onReset} disabled={loading}>Reset demo</button>
    </div>
    <Table title="Orders" head={['Order', 'Customer', 'Amount', 'Status']}
      highlightOrder={highlightOrder} rows={orders.map((o) => [o.order_id, o.customer || o.tier, rupees(o.amount_paise), <Status value={o.status} />])}
      empty={loading ? 'Loading orders…' : 'No orders available.'} />
    <Table title="Refund history" head={['Order', 'Amount', 'Result']}
      highlightOrder={highlightOrder} rows={refunds.map((r) => [r.order_id, rupees(r.amount_paise), <Status value={r.state} />])}
      empty={loading ? 'Loading refund history…' : 'No refunds yet.'} />
    <details className="activity"><summary>Activity log</summary>
      {steps.length ? steps.map((s, i) => <p key={i}>{s.event || s.type || 'Activity'}{s.created_at ? ` · ${s.created_at}` : ''}</p>) : <p className="muted">No actions recorded yet.</p>}
    </details>
  </aside>
}
