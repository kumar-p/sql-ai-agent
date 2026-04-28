export default function Sidebar({ tables, schemaLoading, history, onSelectHistory, onClear }) {
  const tableNames = Object.keys(tables)

  return (
    <div style={{
      width: 'var(--sidebar-w)', flexShrink: 0,
      background: 'var(--surface)', borderRight: '1px solid var(--border)',
      display: 'flex', flexDirection: 'column', overflow: 'hidden',
    }}>
      {/* Logo */}
      <div style={{
        padding: '18px 16px', borderBottom: '1px solid var(--border)',
        display: 'flex', alignItems: 'center', gap: 10,
      }}>
        <div style={{
          width: 32, height: 32, borderRadius: 8,
          background: 'linear-gradient(135deg, var(--accent), var(--accent2))',
          display: 'flex', alignItems: 'center', justifyContent: 'center',
          fontSize: 15, fontWeight: 700, color: 'var(--bg)', flexShrink: 0,
        }}>S</div>
        <div>
          <div style={{ fontWeight: 700, fontSize: 15, letterSpacing: '-0.01em' }}>SQL Agent</div>
          <div style={{ color: 'var(--text-muted)', fontSize: 10, fontFamily: 'var(--font-mono)', marginTop: 1 }}>AI-powered data query</div>
        </div>
      </div>

      {/* Schema tables */}
      <div style={{ padding: '14px 12px', borderBottom: '1px solid var(--border)' }}>
        <div className="section-label" style={{ marginBottom: 8, paddingLeft: 4 }}>
          Tables {schemaLoading && <span style={{ color: 'var(--accent)', animation: 'pulse 1s ease infinite', display: 'inline-block' }}>…</span>}
        </div>
        {schemaLoading ? (
          <div style={{ color: 'var(--text-faint)', fontSize: 11, fontFamily: 'var(--font-mono)', padding: '4px' }}>Loading schema…</div>
        ) : tableNames.length === 0 ? (
          <div style={{ color: 'var(--text-faint)', fontSize: 11, fontFamily: 'var(--font-mono)', padding: '4px' }}>No tables found</div>
        ) : (
          <div style={{ maxHeight: 180, overflowY: 'auto' }}>
            {tableNames.map(t => (
              <div key={t} style={{
                display: 'flex', alignItems: 'center', gap: 8,
                padding: '6px 10px', borderRadius: 6, marginBottom: 2,
                color: 'var(--text-muted)', fontSize: 12, fontFamily: 'var(--font-mono)',
              }}>
                <span style={{ color: 'var(--accent)', fontSize: 10 }}>▸</span>
                <span>{t}</span>
                <span style={{ color: 'var(--text-faint)', fontSize: 10, marginLeft: 'auto' }}>
                  {tables[t].length} cols
                </span>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Query history */}
      <div style={{ flex: 1, overflowY: 'auto', padding: '12px' }}>
        <div style={{
          display: 'flex', alignItems: 'center', justifyContent: 'space-between',
          marginBottom: 8, paddingLeft: 4,
        }}>
          <div className="section-label">History</div>
          {history.length > 0 && (
            <button
              onClick={onClear}
              style={{ fontSize: 10, color: 'var(--text-faint)', background: 'none', border: 'none', cursor: 'pointer', fontFamily: 'var(--font-mono)', padding: '2px 4px', borderRadius: 4 }}
              onMouseEnter={e => e.currentTarget.style.color = 'var(--red)'}
              onMouseLeave={e => e.currentTarget.style.color = 'var(--text-faint)'}
            >clear</button>
          )}
        </div>
        {history.length === 0 ? (
          <div style={{ color: 'var(--text-faint)', fontSize: 11, fontFamily: 'var(--font-mono)', padding: '8px 4px' }}>No queries yet</div>
        ) : (
          history.map(item => (
            <button
              key={item.id}
              onClick={() => onSelectHistory(item)}
              style={{
                width: '100%', textAlign: 'left', padding: '8px 10px', borderRadius: 7, marginBottom: 3,
                background: 'transparent', border: '1px solid transparent',
                color: 'var(--text-muted)', fontSize: 12, cursor: 'pointer', fontFamily: 'var(--font-ui)',
                transition: 'all 0.15s', lineHeight: 1.4,
              }}
              onMouseEnter={e => { e.currentTarget.style.background = 'var(--surface2)'; e.currentTarget.style.borderColor = 'var(--border)'; e.currentTarget.style.color = 'var(--text)' }}
              onMouseLeave={e => { e.currentTarget.style.background = 'transparent'; e.currentTarget.style.borderColor = 'transparent'; e.currentTarget.style.color = 'var(--text-muted)' }}
            >
              <span style={{ color: 'var(--accent)', marginRight: 6 }}>◆</span>
              <span style={{ display: '-webkit-box', WebkitLineClamp: 2, WebkitBoxOrient: 'vertical', overflow: 'hidden' }}>
                {item.question}
              </span>
            </button>
          ))
        )}
      </div>
    </div>
  )
}
