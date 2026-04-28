export default function ResultTable({ columns, rows }) {
  return (
    <div style={{ marginTop: 14, borderRadius: 8, border: '1px solid var(--border)', overflow: 'hidden' }}>
      <div style={{
        padding: '8px 14px', background: 'var(--surface2)',
        borderBottom: '1px solid var(--border)',
        fontSize: 11, color: 'var(--text-muted)', fontFamily: 'var(--font-mono)',
        display: 'flex', alignItems: 'center', gap: 8,
      }}>
        <span style={{ color: 'var(--green)', fontSize: 9 }}>●</span>
        {rows.length} row{rows.length !== 1 ? 's' : ''} returned
      </div>
      <div style={{ overflowX: 'auto' }}>
        <table style={{ width: '100%', borderCollapse: 'collapse', fontFamily: 'var(--font-mono)', fontSize: 12 }}>
          <thead>
            <tr style={{ background: 'oklch(0.12 0.016 255)' }}>
              {columns.map(c => (
                <th key={c} style={{
                  padding: '9px 14px', textAlign: 'left',
                  color: 'var(--accent)', fontWeight: 600, fontSize: 11,
                  borderBottom: '1px solid var(--border)',
                  whiteSpace: 'nowrap', letterSpacing: '0.04em', textTransform: 'uppercase',
                }}>{c}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, i) => (
              <tr
                key={i}
                style={{ background: i % 2 === 0 ? 'transparent' : 'oklch(0.11 0.015 255 / 0.5)', transition: 'background 0.1s' }}
                onMouseEnter={e => e.currentTarget.style.background = 'var(--accent-dim)'}
                onMouseLeave={e => e.currentTarget.style.background = i % 2 === 0 ? 'transparent' : 'oklch(0.11 0.015 255 / 0.5)'}
              >
                {row.map((cell, j) => (
                  <td key={j} style={{
                    padding: '9px 14px', borderBottom: '1px solid var(--border)',
                    color: !isNaN(Number(cell)) && cell !== null && cell !== '' ? 'var(--yellow)' : 'var(--text)',
                    whiteSpace: 'nowrap',
                  }}>
                    {cell === null ? <span style={{ color: 'var(--text-faint)' }}>NULL</span> : String(cell)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
