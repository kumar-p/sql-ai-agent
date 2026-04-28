const SUGGESTIONS = [
  'What are the counts of bookings by Vehicle Type?',
  "What proportion of bookings were cancelled by the customer vs. the driver vs. \"No Driver Found\"?",
  'How many bookings fall under each Booking Status?',
  'What are the most common Driver Cancellation Reason and Incomplete Rides Reason?',
]

export default function EmptyState({ tables, onSuggest }) {
  const suggestions = SUGGESTIONS
  const tableCount = Object.keys(tables).length

  return (
    <div style={{
      flex: 1, display: 'flex', flexDirection: 'column',
      alignItems: 'center', justifyContent: 'center',
      padding: '40px 20px', gap: 32,
    }}>
      <div style={{ textAlign: 'center' }}>
        <div style={{
          width: 64, height: 64, borderRadius: 16, margin: '0 auto 16px',
          background: 'linear-gradient(135deg, var(--accent-dim), var(--accent2-dim))',
          border: '1px solid var(--border)',
          display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 28,
        }}>🗄</div>
        <h2 style={{ fontSize: 22, fontWeight: 600, marginBottom: 6 }}>Ask your database anything</h2>
        <p style={{ color: 'var(--text-muted)', fontSize: 14 }}>
          {tableCount > 0
            ? `Connected · ${tableCount} table${tableCount !== 1 ? 's' : ''} found · Type a question in plain English`
            : 'Type a question in plain English — I\'ll write the SQL and fetch results.'}
        </p>
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10, maxWidth: 640, width: '100%' }}>
        {suggestions.map((q, i) => (
          <button
            key={i}
            onClick={() => onSuggest(q)}
            style={{
              padding: '12px 16px', borderRadius: 10,
              background: 'var(--surface)', border: '1px solid var(--border)',
              color: 'var(--text-muted)', fontSize: 13, textAlign: 'left',
              cursor: 'pointer', transition: 'all 0.18s', fontFamily: 'var(--font-ui)',
              lineHeight: 1.4,
              ...(i === suggestions.length - 1 && suggestions.length % 2 !== 0 ? { gridColumn: '1 / -1' } : {}),
            }}
            onMouseEnter={e => {
              e.currentTarget.style.borderColor = 'var(--accent)'
              e.currentTarget.style.color = 'var(--text)'
              e.currentTarget.style.background = 'var(--accent-dim)'
            }}
            onMouseLeave={e => {
              e.currentTarget.style.borderColor = 'var(--border)'
              e.currentTarget.style.color = 'var(--text-muted)'
              e.currentTarget.style.background = 'var(--surface)'
            }}
          >
            <span style={{ color: 'var(--accent)', marginRight: 8, fontSize: 12 }}>↗</span>{q}
          </button>
        ))}
      </div>
    </div>
  )
}
