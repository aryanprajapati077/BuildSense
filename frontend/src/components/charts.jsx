// Hand-rolled SVG charts: thin marks, rounded data-ends, hairline grid, hover tooltips, table view.
import { useEffect, useRef, useState } from 'react'

export const SERIES = ['#0f8a5f', '#c9831f', '#4a6fd4'] // validated for colour-vision deficiency

const monthLabel = (key, long) => {
  const [y, m] = key.split('-').map(Number)
  return new Date(y, m - 1, 1).toLocaleDateString('en-IN', long ? { month: 'long', year: 'numeric' } : { month: 'short' })
}

function useWidth() {
  const ref = useRef(null)
  const [width, setWidth] = useState(600)
  useEffect(() => {
    const observer = new ResizeObserver(([entry]) => setWidth(Math.max(260, entry.contentRect.width)))
    observer.observe(ref.current)
    return () => observer.disconnect()
  }, [])
  return [ref, width]
}

function niceMax(value) {
  if (value <= 4) return 4
  const power = 10 ** Math.floor(Math.log10(value))
  return [1, 2, 4, 6, 8, 10].map((s) => s * power).find((s) => s >= value)
}

function Tooltip({ x, width, title, rows }) {
  const flip = x > width / 2
  return (
    <div className="chart-tip" style={{ left: x, transform: `translateX(${flip ? 'calc(-100% - 12px)' : '12px'})` }}>
      <strong>{title}</strong>
      {rows.map((r) => (
        <div key={r.label}><i style={{ background: r.color }} /><span>{r.label}</span><b>{r.value}</b></div>
      ))}
    </div>
  )
}

export function ChartCard({ title, subtitle, legend, table, children }) {
  const [asTable, setAsTable] = useState(false)
  return (
    <section className="card pad chart-card">
      <header className="chart-head">
        <div><h3>{title}</h3>{subtitle && <p className="muted small-text">{subtitle}</p>}</div>
        {table && <button type="button" className="btn ghost small" onClick={() => setAsTable(!asTable)}>{asTable ? 'Chart' : 'Table'}</button>}
      </header>
      {legend && !asTable && (
        <div className="legend">{legend.map((l, i) => <span key={l}><i style={{ background: SERIES[i] }} />{l}</span>)}</div>
      )}
      {asTable ? (
        <div className="table-wrap">
          <table>
            <thead><tr>{table.head.map((h) => <th key={h}>{h}</th>)}</tr></thead>
            <tbody>{table.rows.map((row) => <tr key={row[0]}>{row.map((c, i) => <td key={i}>{c}</td>)}</tr>)}</tbody>
          </table>
        </div>
      ) : children}
    </section>
  )
}

const PAD = { left: 52, right: 8, top: 10, bottom: 26 }

function Axes({ width, height, max, months, format, x }) {
  const inner = height - PAD.top - PAD.bottom
  const every = Math.ceil(months.length / Math.max(1, Math.floor((width - PAD.left) / 42)))
  return (
    <>
      {[0, 0.5, 1].map((t) => {
        const y = PAD.top + inner * (1 - t)
        return (
          <g key={t}>
            <line x1={PAD.left} x2={width - PAD.right} y1={y} y2={y} className={t ? 'gridline' : 'baseline'} />
            <text x={PAD.left - 8} y={y + 4} textAnchor="end" className="tick">{format(max * t)}</text>
          </g>
        )
      })}
      {months.map((m, i) => (months.length - 1 - i) % every === 0 && (
        <text key={m} x={x(i)} y={height - 8} textAnchor="middle" className="tick">{monthLabel(m)}</text>
      ))}
    </>
  )
}

/** Monthly stacked columns. */
export function StackedBars({ months, series, format, height = 250 }) {
  const [ref, width] = useWidth()
  const [hover, setHover] = useState(null)
  const totals = months.map((_, i) => series.reduce((sum, s) => sum + s.values[i], 0))
  const max = niceMax(Math.max(...totals))
  const band = (width - PAD.left - PAD.right) / months.length
  const bar = Math.min(24, band * 0.6)
  const inner = height - PAD.top - PAD.bottom
  const x = (i) => PAD.left + band * i + band / 2
  const h = (v) => (v / max) * inner

  return (
    <div className="chart" ref={ref} onPointerLeave={() => setHover(null)}>
      <svg width={width} height={height} role="img" aria-label="Monthly value by type">
        <Axes width={width} height={height} max={max} months={months} format={format} x={x} />
        {months.map((m, i) => {
          let base = PAD.top + inner
          const top = series.reduce((last, s, j) => (s.values[i] > 0 ? j : last), -1)
          return (
            <g key={m} opacity={hover === null || hover === i ? 1 : 0.45}>
              {series.map((s, j) => {
                const size = h(s.values[i])
                if (!size) return null
                base -= size
                const gap = j === top ? 0 : 2
                const left = x(i) - bar / 2
                const r = j === top ? Math.min(4, size) : 0
                const y = base + gap
                const tall = Math.max(size - gap, 1)
                return <path key={s.key} fill={SERIES[j]} d={`M${left} ${y + tall}V${y + r}Q${left} ${y} ${left + r} ${y}H${left + bar - r}Q${left + bar} ${y} ${left + bar} ${y + r}V${y + tall}Z`} />
              })}
              <rect x={PAD.left + band * i} y={PAD.top} width={band} height={inner} fill="transparent" onPointerEnter={() => setHover(i)} onPointerDown={() => setHover(i)} />
            </g>
          )
        })}
      </svg>
      {hover !== null && (
        <Tooltip x={x(hover)} width={width} title={monthLabel(months[hover], true)}
          rows={[...series.map((s, j) => ({ label: s.label, value: format(s.values[hover]), color: SERIES[j] })), { label: 'Total', value: format(totals[hover]), color: 'transparent' }]} />
      )}
    </div>
  )
}

/** One or more monthly lines with a soft area under a single series. */
export function Lines({ months, series, format = (v) => Math.round(v), height = 220 }) {
  const [ref, width] = useWidth()
  const [hover, setHover] = useState(null)
  const max = niceMax(Math.max(...series.flatMap((s) => s.values)))
  const inner = height - PAD.top - PAD.bottom
  const step = (width - PAD.left - PAD.right - 24) / Math.max(1, months.length - 1)
  const x = (i) => PAD.left + 12 + step * i
  const y = (v) => PAD.top + inner * (1 - v / max)
  const path = (values) => values.map((v, i) => `${i ? 'L' : 'M'}${x(i)} ${y(v)}`).join('')
  const move = (e) => {
    const px = e.clientX - e.currentTarget.getBoundingClientRect().left
    setHover(Math.min(months.length - 1, Math.max(0, Math.round((px - x(0)) / step))))
  }

  return (
    <div className="chart" ref={ref} onPointerLeave={() => setHover(null)}>
      <svg width={width} height={height} onPointerMove={move} onPointerDown={move} role="img" aria-label={series.map((s) => s.label).join(' and ') + ' by month'}>
        <Axes width={width} height={height} max={max} months={months} format={format} x={x} />
        {series.length === 1 && <path d={`${path(series[0].values)}L${x(months.length - 1)} ${y(0)}L${x(0)} ${y(0)}Z`} fill={SERIES[0]} opacity="0.1" />}
        {hover !== null && <line x1={x(hover)} x2={x(hover)} y1={PAD.top} y2={PAD.top + inner} className="baseline" />}
        {series.map((s, j) => (
          <g key={s.label}>
            <path d={path(s.values)} fill="none" stroke={SERIES[j]} strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" />
            {[hover, months.length - 1].filter((i) => i !== null).map((i) => <circle key={i} cx={x(i)} cy={y(s.values[i])} r="4" fill={SERIES[j]} stroke="#fff" strokeWidth="2" />)}
          </g>
        ))}
      </svg>
      {hover !== null && (
        <Tooltip x={x(hover)} width={width} title={monthLabel(months[hover], true)}
          rows={series.map((s, j) => ({ label: s.label, value: format(s.values[hover]), color: SERIES[j] }))} />
      )}
    </div>
  )
}

/** Horizontal bars; one hue because length already carries the value. */
export function BarList({ rows, color = SERIES[0], note }) {
  const max = Math.max(1, ...rows.map((r) => r.value))
  if (!rows.length) return <p className="muted">No data yet.</p>
  return (
    <div className="barlist">
      {rows.map((r, i) => (
        <div key={r.label} title={`${r.label}: ${r.value}`}>
          <span>{r.label}</span>
          <div className="track"><div style={{ width: `${(r.value / max) * 100}%`, background: color, minWidth: r.value ? 4 : 0 }} /></div>
          <b>{r.value}</b>
          {note && <small>{note(r, i, rows)}</small>}
        </div>
      ))}
    </div>
  )
}

export function Sparkline({ values }) {
  const max = Math.max(1, ...values)
  const points = values.map((v, i) => [(i / Math.max(1, values.length - 1)) * 116 + 2, 30 - (v / max) * 26])
  const last = points[points.length - 1]
  return (
    <svg className="spark" viewBox="0 0 120 34" aria-hidden="true">
      <path d={points.map(([px, py], i) => `${i ? 'L' : 'M'}${px} ${py}`).join('')} fill="none" stroke="#b9c4be" strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" />
      <circle cx={last[0]} cy={last[1]} r="3.5" fill={SERIES[0]} stroke="#fff" strokeWidth="1.5" />
    </svg>
  )
}
