import { useState, useEffect, useRef, useCallback } from 'react'
import { getSchema, queryAgent } from './api'
import Sidebar from './components/Sidebar'
import EmptyState from './components/EmptyState'
import QueryCard from './components/QueryCard'
import LoadingCard from './components/LoadingCard'

export default function App() {
  const [tables, setTables] = useState({})
  const [schemaLoading, setSchemaLoading] = useState(true)
  const [schemaError, setSchemaError] = useState(null)

  const [input, setInput] = useState('')
  const [queries, setQueries] = useState([])
  const [history, setHistory] = useState([])
  const [loading, setLoading] = useState(false)
  const [selectedTables, setSelectedTables] = useState(new Set())

  const bottomRef = useRef(null)
  const inputRef = useRef(null)

  // Load schema on mount
  useEffect(() => {
    getSchema()
      .then(data => setTables(data.tables || {}))
      .catch(err => setSchemaError(err.message))
      .finally(() => setSchemaLoading(false))
  }, [])

  // Scroll to bottom on new entry
  useEffect(() => {
    if (bottomRef.current) {
      bottomRef.current.scrollIntoView({ behavior: 'smooth' })
    }
  }, [queries, loading])

  const toggleTable = useCallback((name) => {
    setSelectedTables(prev => {
      const next = new Set(prev)
      next.has(name) ? next.delete(name) : next.add(name)
      return next
    })
  }, [])

  const submit = useCallback(async (question) => {
    if (!question.trim() || loading) return
    setInput('')
    setLoading(true)

    const id = Date.now()
    setQueries(q => [...q, { id, question, loading: true }])

    try {
      const tableContext = selectedTables.size > 0 ? Array.from(selectedTables) : null
      const result = await queryAgent(question, tableContext)
      const item = { id, question, ...result }
      setQueries(q => q.map(x => x.id === id ? item : x))
      setHistory(h => [item, ...h].slice(0, 30))
    } catch (err) {
      setQueries(q => q.map(x => x.id === id
        ? { ...x, loading: false, error: err.message || 'Failed to get response.' }
        : x
      ))
    }

    setLoading(false)
    inputRef.current?.focus()
  }, [loading, selectedTables])

  const handleKey = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      submit(input)
    }
  }

  const handleHistorySelect = (item) => {
    setQueries([item])
  }

  const dbLabel = schemaLoading
    ? 'connecting…'
    : schemaError
      ? 'connection error'
      : `${Object.keys(tables).length} tables`

  return (
    <div style={{ display: 'flex', height: '100vh', overflow: 'hidden' }}>
      <Sidebar
        tables={tables}
        schemaLoading={schemaLoading}
        history={history}
        onSelectHistory={handleHistorySelect}
        onClear={() => setHistory([])}
        selectedTables={selectedTables}
        onToggleTable={toggleTable}
        onClearTables={() => setSelectedTables(new Set())}
      />

      {/* Main */}
      <div style={{ flex: 1, display: 'flex', flexDirection: 'column', overflow: 'hidden', minWidth: 0 }}>
        {/* Topbar */}
        <div style={{
          padding: '0 24px', height: 52, display: 'flex', alignItems: 'center',
          borderBottom: '1px solid var(--border)', background: 'var(--surface)',
          flexShrink: 0, gap: 12,
        }}>
          <div style={{ flex: 1 }}>
            <span style={{ fontSize: 13, color: 'var(--text-muted)' }}>
              {schemaError
                ? <span style={{ color: 'var(--red)' }}>⚠ {schemaError}</span>
                : <>Connected · <span style={{ color: 'var(--text)', fontFamily: 'var(--font-mono)' }}>{dbLabel}</span></>
              }
            </span>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
            <div style={{
              width: 7, height: 7, borderRadius: '50%',
              background: schemaError ? 'var(--red)' : 'var(--green)',
              animation: schemaLoading ? 'pulse 1s ease infinite' : schemaError ? 'none' : 'pulse 2s ease infinite',
            }} />
            <span style={{ fontSize: 11, color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
              {schemaLoading ? 'connecting' : schemaError ? 'offline' : 'live'}
            </span>
          </div>
        </div>

        {/* Thread */}
        <div style={{ flex: 1, overflowY: 'auto', padding: '0 32px' }}>
          {queries.length === 0 && !loading ? (
            <EmptyState tables={tables} onSuggest={q => submit(q)} />
          ) : (
            <div style={{ maxWidth: 820, margin: '0 auto', padding: '28px 0 16px' }}>
              {queries.map(item =>
                item.loading
                  ? <LoadingCard key={item.id} />
                  : <QueryCard key={item.id} item={item} />
              )}
              <div ref={bottomRef} style={{ height: 1 }} />
            </div>
          )}
        </div>

        {/* Input bar */}
        <div style={{
          padding: '16px 32px 20px', borderTop: '1px solid var(--border)',
          background: 'var(--surface)', flexShrink: 0,
        }}>
          <div style={{ maxWidth: 820, margin: '0 auto' }}>
            <div
              style={{
                display: 'flex', gap: 10, alignItems: 'flex-end',
                background: 'var(--bg)', border: '1px solid var(--border)',
                borderRadius: 12, padding: '10px 14px 10px 18px',
                transition: 'border-color 0.2s',
              }}
              onFocusCapture={e => e.currentTarget.style.borderColor = 'oklch(0.76 0.17 195 / 0.5)'}
              onBlurCapture={e => e.currentTarget.style.borderColor = 'var(--border)'}
            >
              <textarea
                ref={inputRef}
                value={input}
                onChange={e => setInput(e.target.value)}
                onKeyDown={handleKey}
                placeholder="Ask anything about your database…"
                rows={1}
                style={{
                  flex: 1, background: 'none', border: 'none', outline: 'none',
                  color: 'var(--text)', fontFamily: 'var(--font-ui)', fontSize: 14,
                  resize: 'none', lineHeight: 1.6, maxHeight: 120, overflowY: 'auto',
                  paddingTop: 2,
                }}
                onInput={e => {
                  e.target.style.height = 'auto'
                  e.target.style.height = Math.min(e.target.scrollHeight, 120) + 'px'
                }}
              />
              <button
                onClick={() => submit(input)}
                disabled={!input.trim() || loading}
                style={{
                  width: 36, height: 36, borderRadius: 8, flexShrink: 0,
                  background: input.trim() && !loading ? 'var(--accent)' : 'var(--surface2)',
                  border: 'none', cursor: input.trim() && !loading ? 'pointer' : 'default',
                  display: 'flex', alignItems: 'center', justifyContent: 'center',
                  transition: 'all 0.2s', fontSize: 16,
                  color: input.trim() && !loading ? 'var(--bg)' : 'var(--text-faint)',
                }}
              >
                {loading
                  ? <div style={{ width: 14, height: 14, border: '2px solid var(--text-faint)', borderTopColor: 'transparent', borderRadius: '50%', animation: 'spin 0.8s linear infinite' }} />
                  : '↑'
                }
              </button>
            </div>
            <div style={{ marginTop: 8, textAlign: 'center', fontSize: 11, color: 'var(--text-faint)', fontFamily: 'var(--font-mono)' }}>
              Enter to send · Shift+Enter for new line
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
