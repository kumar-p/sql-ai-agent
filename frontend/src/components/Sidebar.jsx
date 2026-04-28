export default function Sidebar({ tables, schemaLoading, history, onSelectHistory, onClear, selectedTables, onToggleTable, onClearTables }) {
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
        <div style={{ display: 'flex', alignItems: 'center', marginBottom: 8, paddingLeft: 4 }}>
          <span className="section-label" style={{ flex: 1 }}>
            Tables {schemaLoading && <span style={{ color: 'var(--accent)', animation: 'pulse 1s ease infinite', display: 'inline-block' }}>…</span>}
          </span>
          {selectedTables?.size > 0 && (
            <span style={{ display: 'flex', alignItems: 'center', gap: 5 }}>
              <span style={{ fontSize: 10, color: 'var(--accent)', fontFamily: 'var(--font-mono)' }}>
                {selectedTables.size} selected
              </span>
              <button
                onClick={onClearTables}
                style={{ fontSize: 10, color: 'var(--text-faint)', background: 'none', border: 'none', cursor: 'pointer', fontFamily: 'var(--font-mono)', padding: '1px 3px', borderRadius: 3 }}
                onMouseEnter={e => e.currentTarget.style.color = 'var(--red)'}
                onMouseLeave={e => e.currentTarget.style.color = 'var(--text-faint)'}
              >clear</button>
            </span>
          )}
        </div>
        {schemaLoading ? (
          <div style={{ color: 'var(--text-faint)', fontSize: 11, fontFamily: 'var(--font-mono)', padding: '4px' }}>Loading schema…</div>
        ) : tableNames.length === 0 ? (
          <div style={{ color: 'var(--text-faint)', fontSize: 11, fontFamily: 'var(--font-mono)', padding: '4px' }}>No tables found</div>
        ) : (
          <div style={{ maxHeight: 180, overflowY: 'auto' }}>
            {tableNames.map(t => {
              const isSelected = selectedTables?.has(t)
              return (
                <div
                  key={t}
                  onClick={() => onToggleTable(t)}
                  style={{
                    display: 'flex', alignItems: 'center', gap: 8,
                    padding: '6px 10px', borderRadius: 6, marginBottom: 2,
                    cursor: 'pointer', transition: 'all 0.15s',
                    fontSize: 12, fontFamily: 'var(--font-mono)',
                    color: isSelected ? 'var(--text)' : 'var(--text-muted)',
                    background: isSelected ? 'oklch(0.76 0.17 195 / 0.1)' : 'transparent',
                    borderLeft: isSelected ? '2px solid var(--accent)' : '2px solid transparent',
                  }}
                  onMouseEnter={e => { if (!isSelected) e.currentTarget.style.background = 'var(--surface2)' }}
                  onMouseLeave={e => { if (!isSelected) e.currentTarget.style.background = 'transparent' }}
                >
                  <span style={{ color: isSelected ? 'var(--accent)' : 'var(--accent)', fontSize: 10, flexShrink: 0 }}>
                    {isSelected ? '✓' : '▸'}
                  </span>
                  <span style={{ flex: 1, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{t}</span>
                  <span style={{ color: 'var(--text-faint)', fontSize: 10, flexShrink: 0 }}>
                    {tables[t].length} cols
                  </span>
                </div>
              )
            })}
          </div>
        )}
        {!schemaLoading && tableNames.length > 0 && (
          <div style={{ paddingLeft: 4, marginTop: 6, fontSize: 10, color: 'var(--text-faint)', fontFamily: 'var(--font-mono)' }}>
            click to filter query scope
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
