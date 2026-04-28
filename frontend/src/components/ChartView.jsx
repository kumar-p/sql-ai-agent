import { useState, useEffect, useRef, useMemo } from 'react'
import { Chart, registerables } from 'chart.js'

Chart.register(...registerables)

const CHART_COLORS = [
  { solid: 'oklch(0.76 0.17 195)', fill: 'oklch(0.76 0.17 195 / 0.18)' },
  { solid: 'oklch(0.74 0.15 285)', fill: 'oklch(0.74 0.15 285 / 0.18)' },
  { solid: 'oklch(0.75 0.16 148)', fill: 'oklch(0.75 0.16 148 / 0.18)' },
  { solid: 'oklch(0.82 0.16 85)',  fill: 'oklch(0.82 0.16 85  / 0.18)' },
  { solid: 'oklch(0.72 0.18 25)',  fill: 'oklch(0.72 0.18 25  / 0.18)' },
  { solid: 'oklch(0.78 0.14 320)', fill: 'oklch(0.78 0.14 320 / 0.18)' },
  { solid: 'oklch(0.80 0.15 55)',  fill: 'oklch(0.80 0.15 55  / 0.18)' },
  { solid: 'oklch(0.72 0.16 240)', fill: 'oklch(0.72 0.16 240 / 0.18)' },
]

const CHART_TYPES = [
  { id: 'bar',   label: 'Bar',   icon: '▬' },
  { id: 'line',  label: 'Line',  icon: '↗' },
  { id: 'area',  label: 'Area',  icon: '◿' },
  { id: 'pie',   label: 'Pie',   icon: '◔' },
  { id: 'donut', label: 'Donut', icon: '◎' },
]

export function detectChartData(columns, rows) {
  if (!columns || !rows || rows.length === 0) return null
  const numericCols = []
  let labelColIdx = -1
  for (let ci = 0; ci < columns.length; ci++) {
    const vals = rows.map(r => r[ci])
    const isNumeric = vals.every(v => v !== null && v !== '' && !isNaN(parseFloat(v)))
    if (isNumeric) {
      numericCols.push(ci)
    } else if (labelColIdx === -1) {
      labelColIdx = ci
    }
  }
  // Normal case: label column + numeric columns across multiple rows
  if (labelColIdx !== -1 && numericCols.length > 0) {
    return {
      labels: rows.map(r => String(r[labelColIdx])),
      datasets: numericCols.map((ci, di) => ({
        label: columns[ci],
        values: rows.map(r => parseFloat(r[ci]) || 0),
        color: CHART_COLORS[di % CHART_COLORS.length],
      })),
    }
  }

  // Wide single-row case: all columns are numeric (e.g. proportion_a, proportion_b, proportion_c)
  // Pivot: use column names as labels, each column value as a data point
  if (numericCols.length >= 2 && rows.length === 1) {
    return {
      labels: numericCols.map(ci => columns[ci]),
      datasets: [{
        label: 'value',
        values: numericCols.map(ci => parseFloat(rows[0][ci]) || 0),
        color: CHART_COLORS[0],
      }],
    }
  }

  return null
}

export function suggestChartType(chartData) {
  if (!chartData) return 'bar'
  if (chartData.datasets.length === 1 && chartData.labels.length <= 8) return 'pie'
  return 'bar'
}

export default function ChartView({ columns, rows }) {
  const chartData = useMemo(() => detectChartData(columns, rows), [columns, rows])
  const [chartType, setChartType] = useState(() => suggestChartType(chartData))
  const canvasRef = useRef(null)
  const chartRef = useRef(null)

  useEffect(() => {
    if (!chartData || !canvasRef.current) return
    if (chartRef.current) { chartRef.current.destroy(); chartRef.current = null }

    const ctx = canvasRef.current.getContext('2d')
    const { labels, datasets } = chartData
    const isPie = chartType === 'pie' || chartType === 'donut'
    const baseFont = { family: "'JetBrains Mono', monospace", size: 11 }
    const gridColor = 'oklch(0.22 0.014 255 / 0.6)'
    const textMuted = 'oklch(0.52 0.014 255)'

    const type = chartType === 'area' ? 'line' : chartType === 'donut' ? 'doughnut' : chartType

    const chartDatasets = isPie
      ? [{
          data: datasets[0].values,
          backgroundColor: CHART_COLORS.map(c => c.solid),
          borderColor: 'oklch(0.09 0.018 255)',
          borderWidth: 2,
          hoverBorderWidth: 3,
          hoverOffset: 6,
        }]
      : datasets.map((ds) => ({
          label: ds.label,
          data: ds.values,
          backgroundColor: chartType === 'bar' ? ds.color.solid : ds.color.fill,
          borderColor: ds.color.solid,
          borderWidth: chartType === 'bar' ? 0 : 2,
          borderRadius: chartType === 'bar' ? 5 : 0,
          fill: chartType === 'area',
          tension: 0.4,
          pointBackgroundColor: ds.color.solid,
          pointRadius: (chartType === 'line' || chartType === 'area') ? 4 : 0,
          pointHoverRadius: 6,
        }))

    chartRef.current = new Chart(ctx, {
      type,
      data: { labels, datasets: chartDatasets },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: { duration: 450, easing: 'easeOutQuart' },
        plugins: {
          legend: {
            display: datasets.length > 1 || isPie,
            position: isPie ? 'right' : 'top',
            labels: {
              color: textMuted, font: baseFont,
              boxWidth: 10, boxHeight: 10, padding: 16,
              usePointStyle: true, pointStyleWidth: 8,
            },
          },
          tooltip: {
            backgroundColor: 'oklch(0.16 0.014 255)',
            borderColor: 'oklch(0.28 0.014 255)',
            borderWidth: 1,
            titleColor: 'oklch(0.93 0.008 255)',
            bodyColor: textMuted,
            titleFont: { ...baseFont, weight: '600' },
            bodyFont: baseFont,
            padding: 12,
            cornerRadius: 8,
            callbacks: {
              label: ctx => {
                const num = ctx.parsed.y ?? ctx.parsed
                const label = ctx.dataset.label || labels[ctx.dataIndex]
                const formatted = typeof num === 'number'
                  ? (num >= 1000 ? (num / 1000).toFixed(1) + 'k' : num.toLocaleString())
                  : num
                return ` ${label}: ${formatted}`
              },
            },
          },
        },
        scales: isPie ? {} : {
          x: {
            grid: { color: gridColor },
            ticks: { color: textMuted, font: baseFont, maxRotation: 30 },
            border: { color: gridColor },
          },
          y: {
            grid: { color: gridColor },
            ticks: {
              color: textMuted, font: baseFont,
              callback: v => v >= 1000 ? (v / 1000).toFixed(1) + 'k' : v,
            },
            border: { color: gridColor },
          },
        },
      },
    })

    return () => { if (chartRef.current) { chartRef.current.destroy(); chartRef.current = null } }
  }, [chartData, chartType])

  if (!chartData) return null

  return (
    <div style={{
      marginTop: 14, borderRadius: 8, border: '1px solid var(--border)', overflow: 'hidden',
      animation: 'fadeUp 0.3s ease',
    }}>
      <div style={{
        display: 'flex', alignItems: 'center', justifyContent: 'space-between',
        padding: '8px 14px', background: 'var(--surface2)', borderBottom: '1px solid var(--border)',
      }}>
        <span style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 11, color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
          <span style={{ color: 'var(--accent2)', fontSize: 9 }}>◆</span> Visualization
        </span>
        <div style={{
          display: 'flex', gap: 3,
          background: 'oklch(0.1 0.016 255)', borderRadius: 7,
          padding: 3, border: '1px solid var(--border)',
        }}>
          {CHART_TYPES.map(t => (
            <button
              key={t.id}
              onClick={() => setChartType(t.id)}
              style={{
                padding: '4px 10px', borderRadius: 5, border: 'none', cursor: 'pointer',
                fontSize: 11, fontFamily: 'var(--font-mono)',
                background: chartType === t.id ? 'var(--accent)' : 'transparent',
                color: chartType === t.id ? 'oklch(0.09 0.018 255)' : 'var(--text-muted)',
                fontWeight: chartType === t.id ? 600 : 400,
                transition: 'all 0.15s',
                display: 'flex', alignItems: 'center', gap: 5,
              }}
            >
              <span style={{ fontSize: 9 }}>{t.icon}</span>
              {t.label}
            </button>
          ))}
        </div>
      </div>
      <div style={{ padding: '16px 20px', background: 'oklch(0.1 0.016 255)', height: 280 }}>
        <canvas ref={canvasRef} style={{ width: '100%', height: '100%' }} />
      </div>
    </div>
  )
}
