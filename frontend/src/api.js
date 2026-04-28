export async function getSchema() {
  const res = await fetch('/api/schema')
  if (!res.ok) throw new Error(`Schema fetch failed: ${res.status}`)
  return res.json() // { tables: { table_name: [col, ...] } }
}

export async function queryAgent(question, tableContext = null) {
  const res = await fetch('/api/query', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question, table_context: tableContext }),
  })
  const data = await res.json()
  if (!res.ok) throw new Error(data.detail || `Query failed: ${res.status}`)
  return data // { sql, columns, rows, summary }
}
