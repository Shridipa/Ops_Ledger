const LABELS = { COMPENSATED: 'Reversed safely', ESCALATED: 'Sent to a person', REFUNDED: 'Refunded', CANCELLED: 'Cancelled' }
export const label = (value) => LABELS[String(value || '').toUpperCase()] ?? value
