export default function LoadingCard() {
  return (
    <div style={{
      animation: 'fadeUp 0.3s ease',
      background: 'var(--surface)', border: '1px solid var(--border)',
      borderRadius: 12, padding: '20px 24px', marginBottom: 16,
    }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
        <div style={{
          width: 20, height: 20, borderRadius: '50%',
          border: '2px solid var(--accent)', borderTopColor: 'transparent',
          animation: 'spin 0.8s linear infinite', flexShrink: 0,
        }} />
        <div>
          <div style={{ color: 'var(--text-muted)', fontSize: 13 }}>Translating to SQL & querying database…</div>
          <div style={{ display: 'flex', gap: 6, marginTop: 8 }}>
            {['Parsing query', 'Generating SQL', 'Running query'].map((step, i) => (
              <span key={step} style={{
                fontSize: 10, padding: '2px 8px', borderRadius: 4,
                background: 'var(--surface2)', border: '1px solid var(--border)',
                color: 'var(--text-faint)', fontFamily: 'var(--font-mono)',
                animation: `pulse 1.5s ease ${i * 0.3}s infinite`,
              }}>{step}</span>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}
