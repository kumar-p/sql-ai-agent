import { useState, useMemo } from 'react'
import SQLBlock from './SQLBlock'
import ResultTable from './ResultTable'
import ChartView, { detectChartData } from './ChartView'

function SchemaTag({ tableName }) {
  return (
    <span style={{
      display: 'inline-flex', alignItems: 'center', gap: 5,
      padding: '2px 8px', borderRadius: 4,
      background: 'var(--surface2)', border: '1px solid var(--border)',
      fontSize: 11, color: 'var(--text-muted)', fontFamily: 'var(--font-mono)',
    }}>
      🗄 {tableName}
    </span>
  )
}

const VIEW_OPTIONS = [
  { id: 'chart', label: 'Chart' },
  { id: 'table', label: 'Table' },
  { id: 'both',  label: 'Both'  },
]

export default function QueryCard({ item }) {
  const hasChart = useMemo(() => !!detectChartData(item.columns, item.rows), [item.columns, item.rows])
  const [view, setView] = useState(() => hasChart ? 'chart' : 'table')

  return (
    <div style={{ animation: 'fadeUp 0.35s ease', marginBottom: 20 }}>
      {/* User question bubble */}
      <div style={{ display: 'flex', justifyContent: 'flex-end', marginBottom: 12 }}>
        <div style={{
          maxWidth: '75%', background: 'var(--accent-dim)',
          border: '1px solid oklch(0.76 0.17 195 / 0.25)',
          borderRadius: '12px 12px 2px 12px',
          padding: '10px 16px', fontSize: 14, color: 'var(--text)',
          lineHeight: 1.5,
        }}>
          {item.question}
        </div>
      </div>

      {/* Agent response */}
      <div style={{
        background: 'var(--surface)', border: '1px solid var(--border)',
        borderRadius: '2px 12px 12px 12px', padding: '18px 20px',
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 12 }}>
          <div style={{
            width: 22, height: 22, borderRadius: 6,
            background: 'linear-gradient(135deg, var(--accent), var(--accent2))',
            display: 'flex', alignItems: 'center', justifyContent: 'center',
            fontSize: 11, fontWeight: 700, color: 'var(--bg)',
          }}>S</div>
          <span style={{ fontSize: 12, color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>SQL Agent</span>
          {item.tableContext?.map(t => <SchemaTag key={t} tableName={t} />)}

          {hasChart && item.columns && item.rows && (
            <div style={{ marginLeft: 'auto', display: 'flex', background: 'oklch(0.1 0.016 255)', borderRadius: 6, padding: 2, border: '1px solid var(--border)' }}>
              {VIEW_OPTIONS.map(v => (
                <button key={v.id} onClick={() => setView(v.id)} style={{
                  padding: '3px 10px', borderRadius: 4, border: 'none', cursor: 'pointer',
                  fontSize: 11, fontFamily: 'var(--font-mono)',
                  background: view === v.id ? 'var(--accent)' : 'transparent',
                  color: view === v.id ? 'oklch(0.09 0.018 255)' : 'var(--text-muted)',
                  fontWeight: view === v.id ? 600 : 400,
                  transition: 'all 0.15s',
                }}>{v.label}</button>
              ))}
            </div>
          )}
        </div>

        {item.summary && (
          <p style={{ fontSize: 14, lineHeight: 1.65, color: 'var(--text)', marginBottom: 4 }}>
            {item.summary}
          </p>
        )}

        {item.sql && <SQLBlock sql={item.sql} />}

        {item.columns && item.rows && (
          <>
            {(view === 'chart' || view === 'both') && hasChart && (
              <ChartView columns={item.columns} rows={item.rows} />
            )}
            {(view === 'table' || view === 'both' || !hasChart) && (
              <ResultTable columns={item.columns} rows={item.rows} />
            )}
          </>
        )}

        {item.error && (
          <div style={{
            marginTop: 12, padding: '10px 14px', borderRadius: 8,
            background: 'oklch(0.68 0.2 25 / 0.08)', border: '1px solid oklch(0.68 0.2 25 / 0.3)',
            color: 'var(--red)', fontSize: 12, fontFamily: 'var(--font-mono)',
          }}>⚠ {item.error}</div>
        )}
      </div>
    </div>
  )
}
