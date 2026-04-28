# Frontend Reference

The frontend is a single-page React 19 app built with Vite. All state lives in `App.jsx`; components are purely presentational.

## Component Hierarchy

```mermaid
graph TD
    App["App.jsx\n(state container)"]

    App --> Sidebar["Sidebar.jsx\nTable list + query history"]
    App --> Main["Main content area"]

    Sidebar --> Tables["Tables section\n(click to select/deselect scope)"]
    Sidebar --> History["History section\n(last 30 queries, clickable)"]

    Main --> Topbar["Topbar\nDB connection status indicator"]
    Main --> Thread["Scrollable thread"]
    Main --> InputBar["Input bar\nTextarea + Send button"]

    Thread --> EmptyState["EmptyState.jsx\nWelcome + suggestion buttons"]
    Thread --> QueryCard["QueryCard.jsx\n(one per completed query)"]
    Thread --> LoadingCard["LoadingCard.jsx\n(shown while in-flight)"]

    QueryCard --> QuestionBubble["Question bubble (right-aligned)"]
    QueryCard --> SQLBlock["SQLBlock.jsx\nCollapsible + syntax-highlighted SQL"]
    QueryCard --> ChartView["ChartView.jsx\nChart.js visualization"]
    QueryCard --> ResultTable["ResultTable.jsx\nScrollable data table"]
    QueryCard --> ViewToggle["View toggles\nChart / Table / Both"]
```

## State Management (`App.jsx`)

All state is managed with React hooks in `App.jsx`. No external state library is used.

| State | Type | Description |
|-------|------|-------------|
| `input` | string | Current textarea value |
| `loading` | boolean | True while a query is in-flight |
| `queries` | array | All query results in the current thread |
| `history` | array | Last 30 successful queries (FIFO, limit 30) |
| `tables` | object | Schema: `{ table_name: [columns] }` |
| `schemaLoading` | boolean | True while schema is being fetched |
| `schemaError` | string\|null | Schema fetch error message |
| `selectedTables` | Set\<string\> | Tables the user has pinned to scope queries; empty = no filter |

**Query object shape:**
```js
{
  id: number,
  question: string,
  loading: boolean,      // true while awaiting response
  result: {              // null until response arrives
    sql: string,
    columns: string[],
    rows: any[][],
    summary: string
  },
  error: string | null
}
```

## API Contract (`api.js`)

Both calls go through Vite's `/api` proxy to `http://localhost:8000`.

| Function | Method | Endpoint | Returns |
|----------|--------|----------|---------|
| `getSchema()` | GET | `/api/schema` | `{ tables: { name: [cols] } }` |
| `queryAgent(question, tableContext?)` | POST | `/api/query` | `{ sql, columns, rows, summary }` |

`tableContext` is `Array.from(selectedTables)` when any tables are selected, or `null` to apply no filter.

## Key User Flows

### Select tables (optional scope filter)
```
User clicks a table row in the Sidebar
→ toggleTable(name) in App.jsx
→ selectedTables Set updated (add if absent, remove if present)
→ Sidebar re-renders: selected rows show accent border + ✓ marker
→ Header shows "N selected · clear" badge
→ Selection persists across queries until cleared
```

### Submit a question
```
User types question → Enter key or Send button
→ submit(question) in App.jsx
→ tableContext = selectedTables.size > 0 ? Array.from(selectedTables) : null
→ Clear input, add query stub (loading: true)
→ POST /api/query with {question, table_context: tableContext}
→ On success: update query with result data
→ On error: attach error message to query item
→ setLoading(false), scroll thread to bottom
```

### History replay
```
User clicks history item
→ handleHistorySelect(item)
→ queries array replaced with single item (no new API call)
```

### Schema loading (on mount)
```
App mount → getSchema()
→ Topbar shows "connecting…" pulse
→ On success: populate Sidebar table list, show "live" status
→ On error: topbar shows "offline" state
```

## Chart Detection (`ChartView.jsx`)

`detectChartData()` inspects the result columns automatically:

1. Finds the first non-numeric column → used as chart labels.
2. Finds all numeric columns → each becomes a dataset.
3. Special case: single result row with all-numeric columns → pivots to pie/donut format.
4. `suggestChartType()`: recommends `pie` for ≤ 8 label values, otherwise `bar`.

Users can manually switch between: **bar**, **line**, **area**, **pie**, **donut**.

## Styling

- Dark mode only with OKLch design tokens (`--accent`, `--surface`, `--text-muted`, etc.)
- Fonts: **Space Grotesk** (UI) and **JetBrains Mono** (SQL/code)
- SQL syntax highlighting is regex-based (no external library): keywords, strings, numbers, functions
