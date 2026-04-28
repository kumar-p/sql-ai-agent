import { useState, useEffect, useRef } from 'react'

const KEYWORDS = [
  'SELECT','FROM','WHERE','JOIN','LEFT','RIGHT','INNER','OUTER','ON',
  'GROUP BY','ORDER BY','HAVING','LIMIT','OFFSET','AND','OR','NOT','IN',
  'LIKE','BETWEEN','AS','DISTINCT','INSERT','UPDATE','DELETE','CREATE',
  'DROP','ALTER','INDEX','BY','DESC','ASC','NULL','IS','WITH','UNION',
  'ALL','CASE','WHEN','THEN','ELSE','END','COALESCE','CAST','COUNT',
  'SUM','AVG','MIN','MAX',
]

function highlightSQL(sql) {
  let result = sql
  result = result.replace(/'[^']*'/g, m => `<span class="str">${m}</span>`)
  result = result.replace(/\b(\d+(\.\d+)?)\b/g, m => `<span class="num">${m}</span>`)
  KEYWORDS.forEach(kw => {
    const re = new RegExp(`\\b(${kw})\\b`, 'gi')
    result = result.replace(re, m => `<span class="kw">${m.toUpperCase()}</span>`)
  })
  result = result.replace(
    /\b(COUNT|SUM|AVG|MIN|MAX|COALESCE|CAST|ROUND|DATE|NOW|YEAR|MONTH|DAY|CONCAT|LOWER|UPPER)\s*(?=\()/gi,
    m => `<span class="fn">${m}</span>`,
  )
  return result
}

function CopyButton({ text }) {
  const [copied, setCopied] = useState(false)
  const mountedRef = useRef(true)
  useEffect(() => () => { mountedRef.current = false }, [])

  const handleCopy = () => {
    navigator.clipboard?.writeText(text)
    setCopied(true)
    setTimeout(() => { if (mountedRef.current) setCopied(false) }, 1800)
  }

  return (
    <button
      onClick={handleCopy}
      style={{
        background: copied ? 'var(--green-dim)' : 'var(--surface2)',
        border: `1px solid ${copied ? 'var(--green)' : 'var(--border)'}`,
        color: copied ? 'var(--green)' : 'var(--text-muted)',
        padding: '3px 10px', borderRadius: 4, cursor: 'pointer',
        fontSize: 11, fontFamily: 'var(--font-mono)', transition: 'all 0.2s',
      }}
    >
      {copied ? '✓ copied' : 'copy'}
    </button>
  )
}

export default function SQLBlock({ sql }) {
  const [open, setOpen] = useState(true)
  return (
    <div style={{ borderRadius: 8, border: '1px solid var(--border)', overflow: 'hidden', marginTop: 14 }}>
      <div
        style={{
          display: 'flex', alignItems: 'center', justifyContent: 'space-between',
          padding: '8px 14px', background: 'var(--surface2)',
          borderBottom: open ? '1px solid var(--border)' : 'none',
          cursor: 'pointer', userSelect: 'none',
        }}
        onClick={() => setOpen(o => !o)}
      >
        <span style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 11, color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
          <span style={{ color: 'var(--accent)', fontSize: 9 }}>▶</span> Generated SQL
        </span>
        <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
          <CopyButton text={sql} />
          <span style={{ color: 'var(--text-faint)', fontSize: 11, fontFamily: 'var(--font-mono)' }}>{open ? '−' : '+'}</span>
        </div>
      </div>
      {open && (
        <pre
          style={{
            padding: '14px 18px', overflowX: 'auto', margin: 0,
            fontFamily: 'var(--font-mono)', fontSize: 12.5, lineHeight: 1.8,
            background: 'oklch(0.1 0.016 255)', color: 'var(--text)',
          }}
          dangerouslySetInnerHTML={{ __html: highlightSQL(sql) }}
        />
      )}
    </div>
  )
}
