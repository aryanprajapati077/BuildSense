import { useState } from 'react'
import { useLocation } from 'react-router-dom'
import { ActionButton, Badge, FormButton, Loadable, PageHeader } from '../components/ui'
import { useAuth } from '../context/auth'
import api from '../lib/api'
import { date, money, options, PAYMENT_METHODS, shortMoney } from '../lib/format'
import { useList } from '../lib/hooks'

export function PaymentsPage() {
  const { user } = useAuth()
  const [status, setStatus] = useState('')
  const { rows, loading, error, reload } = useList(`payments/${status ? `?status=${status}` : ''}`)
  const isAdmin = user.role === 'admin'
  return (
    <>
      <PageHeader title={isAdmin ? 'Transactions' : 'Payments'} subtitle="BuildSense records payments and confirmations; money moves directly between you.">
        <select aria-label="Filter by status" value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">All</option>
          <option value="requested">Due</option>
          <option value="paid">Awaiting confirmation</option>
          <option value="confirmed">Confirmed</option>
          <option value="cancelled">Cancelled</option>
        </select>
      </PageHeader>
      <Loadable loading={loading} error={error} empty={!rows.length} emptyTitle="No payments">
        <div className="card table-wrap">
          <table>
            <thead><tr><th>Description</th><th>From</th><th>To</th><th>Amount</th><th>Status</th><th>Details</th><th /></tr></thead>
            <tbody>
              {rows.map((p) => (
                <tr key={p.id}>
                  <td><strong>{p.title}</strong><div className="muted small-text">{p.purpose_display} · {p.context_label}</div></td>
                  <td>{p.payer.id === user.id ? 'You' : p.payer.display_name}</td>
                  <td>{p.payee.id === user.id ? 'You' : p.payee.display_name}</td>
                  <td><strong>{money(p.amount)}</strong></td>
                  <td><Badge value={p.status} label={p.status_display} /></td>
                  <td className="small-text muted">
                    {p.paid_at ? `${PAYMENT_METHODS[p.method] || ''} ${p.reference} · ${date(p.paid_at)}` : p.due_date ? `Due ${date(p.due_date)}` : date(p.created_at)}
                    {p.note && <div>{p.note}</div>}
                  </td>
                  <td className="nowrap">
                    {p.status === 'requested' && p.payer.id === user.id && (
                      <FormButton label="Mark paid" className="btn small" success="Sent for confirmation"
                        fields={[{ name: 'method', label: 'Paid by', type: 'select', required: true, options: options(PAYMENT_METHODS) }, { name: 'reference', label: 'Transaction reference' }]}
                        onSubmit={async (v) => { await api.post(`payments/${p.id}/pay/`, v); reload() }} />
                    )}
                    {p.status === 'paid' && p.payee.id === user.id && (
                      <>
                        <ActionButton url={`payments/${p.id}/confirm/`} label="Confirm" confirm="Confirm you received this money?" onDone={reload} />{' '}
                        <ActionButton url={`payments/${p.id}/dispute/`} label="Not received" className="btn danger small" confirm="Send this back as unpaid?" onDone={reload} />
                      </>
                    )}
                    {p.status === 'requested' && (p.payee.id === user.id || isAdmin) && <ActionButton url={`payments/${p.id}/cancel/`} label="Cancel" className="btn ghost small" confirm="Cancel this payment request?" onDone={reload} />}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Loadable>
    </>
  )
}

function Slider({ label, value, set, min, max, step, display }) {
  return (
    <label className="field">
      <span className="row between"><span>{label}</span><strong>{display}</strong></span>
      <input type="range" min={min} max={max} step={step} value={value} onChange={(e) => set(Number(e.target.value))} />
    </label>
  )
}

export function ToolsPage() {
  const inApp = useLocation().pathname.startsWith('/app')
  const [loan, setLoan] = useState(5000000)
  const [rate, setRate] = useState(8.5)
  const [years, setYears] = useState(20)
  const [price, setPrice] = useState(7500000)
  const [rent, setRent] = useState(25000)
  const [growth, setGrowth] = useState(5)

  const r = rate / 1200
  const n = years * 12
  const emi = r ? (loan * r * (1 + r) ** n) / ((1 + r) ** n - 1) : loan / n
  const rentalYield = ((rent * 12) / price) * 100
  const future = price * (1 + growth / 100) ** 5

  return (
    <div className={inApp ? '' : 'container'}>
      <PageHeader title="Calculators" subtitle="Estimates only — not financial advice." />
      <div className="grid two">
        <div className="card pad stack">
          <h2>Home loan EMI</h2>
          <Slider label="Loan amount" value={loan} set={setLoan} min={500000} max={50000000} step={100000} display={shortMoney(loan)} />
          <Slider label="Interest rate" value={rate} set={setRate} min={6} max={15} step={0.05} display={`${rate.toFixed(2)}%`} />
          <Slider label="Tenure" value={years} set={setYears} min={1} max={30} step={1} display={`${years} years`} />
          <div className="stat"><span>Monthly EMI</span><strong>{money(emi)}</strong></div>
          <p className="muted">Total interest {money(emi * n - loan)} · Total payable {money(emi * n)}</p>
        </div>
        <div className="card pad stack">
          <h2>Property investment</h2>
          <Slider label="Purchase price" value={price} set={setPrice} min={1000000} max={100000000} step={500000} display={shortMoney(price)} />
          <Slider label="Monthly rent" value={rent} set={setRent} min={0} max={500000} step={1000} display={money(rent)} />
          <Slider label="Yearly appreciation" value={growth} set={setGrowth} min={0} max={15} step={0.5} display={`${growth}%`} />
          <div className="stat"><span>Gross rental yield</span><strong>{rentalYield.toFixed(2)}%</strong></div>
          <p className="muted">Value after 5 years {shortMoney(future)} · 5-year gain incl. rent {shortMoney(future - price + rent * 60)}</p>
        </div>
      </div>
    </div>
  )
}
