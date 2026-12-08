import { useState } from 'react'
import { Link } from 'react-router-dom'
import { ActionButton, Badge, FormButton, Loadable, MessageButton, PageHeader } from '../components/ui'
import { useAuth } from '../context/auth'
import api from '../lib/api'
import { date, dateTime, money, options, ROLES } from '../lib/format'
import { useList } from '../lib/hooks'

function Pager({ data, page, setPage }) {
  return (
    <div className="pager">
      <button type="button" className="btn ghost small" disabled={!data?.previous} onClick={() => setPage(page - 1)}>← Previous</button>
      <span>Page {page}</span>
      <button type="button" className="btn ghost small" disabled={!data?.next} onClick={() => setPage(page + 1)}>Next →</button>
    </div>
  )
}

export function UsersPage() {
  const { user: me } = useAuth()
  const [filters, setFilters] = useState({ search: '', role: '', verification_status: '' })
  const [page, setPage] = useState(1)
  const query = new URLSearchParams({ page: String(page), page_size: '25' })
  Object.entries(filters).forEach(([k, v]) => v && query.set(k, v))
  const { data, rows, loading, error, reload } = useList(`admin/users/?${query}`)
  const set = (key) => (e) => { setFilters({ ...filters, [key]: e.target.value }); setPage(1) }

  return (
    <>
      <PageHeader title="Users & verification" subtitle={`${data?.count ?? ''} accounts`} />
      <div className="card pad filters">
        <label className="field"><span>Search</span><input value={filters.search} onChange={set('search')} placeholder="Name, email, company" /></label>
        <label className="field"><span>Role</span>
          <select value={filters.role} onChange={set('role')}><option value="">All</option>{options(ROLES).map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}</select>
        </label>
        <label className="field"><span>Verification</span>
          <select value={filters.verification_status} onChange={set('verification_status')}>
            <option value="">All</option><option value="pending">Pending</option><option value="verified">Verified</option><option value="rejected">Rejected</option>
          </select>
        </label>
      </div>
      <Loadable loading={loading} error={error} empty={!rows.length} emptyTitle="No users match">
        <div className="card table-wrap">
          <table>
            <thead><tr><th>User</th><th>Role</th><th>Licence</th><th>Joined</th><th>Status</th><th>Actions</th></tr></thead>
            <tbody>
              {rows.map((u) => (
                <tr key={u.id}>
                  <td><strong>{u.display_name}</strong><div className="muted small-text">{u.email}{u.phone && ` · ${u.phone}`}</div></td>
                  <td>{u.role_display}</td>
                  <td>{u.license_number || '—'}</td>
                  <td>{date(u.date_joined)}</td>
                  <td>{u.is_suspended ? <Badge value="rejected" label="suspended" /> : <Badge value={u.verification_status} />}</td>
                  <td className="nowrap">
                    <MessageButton to={u} />{' '}
                    {!u.is_verified && <ActionButton url={`admin/users/${u.id}/verify/`} label="Verify" success="User verified" onDone={reload} />}{' '}
                    {u.verification_status === 'pending' && (
                      <FormButton label="Reject" className="btn ghost small" fields={[{ name: 'note', label: 'Reason', type: 'textarea', required: true }]}
                        onSubmit={async (v) => { await api.post(`admin/users/${u.id}/reject/`, v); reload() }} />
                    )}{' '}
                    {u.id !== me.id && <ActionButton url={`admin/users/${u.id}/suspend/`} className="btn danger small" label={u.is_suspended ? 'Reactivate' : 'Suspend'}
                      confirm={`${u.is_suspended ? 'Reactivate' : 'Suspend'} ${u.display_name}?`} onDone={reload} />}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <Pager data={data} page={page} setPage={setPage} />
      </Loadable>
    </>
  )
}

export function ListingReviewPage() {
  const [status, setStatus] = useState('pending')
  const { rows, loading, error, reload } = useList(`properties/?scope=review${status ? `&status=${status}` : ''}`)
  return (
    <>
      <PageHeader title="Listing review">
        <select aria-label="Status" value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="pending">Pending approval</option><option value="approved">Live</option><option value="rejected">Rejected</option>
          <option value="under_offer">Under offer</option><option value="sold">Sold</option><option value="">All</option>
        </select>
      </PageHeader>
      <Loadable loading={loading} error={error} empty={!rows.length} emptyTitle="Nothing to review">
        <div className="card table-wrap">
          <table>
            <thead><tr><th>Property</th><th>Seller / broker</th><th>Price</th><th>Status</th><th>Actions</th></tr></thead>
            <tbody>
              {rows.map((p) => (
                <tr key={p.id}>
                  <td><Link to={`/app/listings/${p.id}`}><strong>{p.title}</strong></Link><div className="muted small-text">{p.city} · {p.type_display} · {date(p.created_at)}</div></td>
                  <td>{p.seller.display_name}{p.broker && <div className="muted small-text">via {p.broker.display_name}</div>}</td>
                  <td>{money(p.price)}</td>
                  <td><Badge value={p.status} label={p.status_display} /></td>
                  <td className="nowrap">
                    {['pending', 'rejected'].includes(p.status) && <ActionButton url={`properties/${p.id}/approve/`} label="Approve" success="Listing is live" onDone={reload} />}{' '}
                    {['pending', 'approved'].includes(p.status) && (
                      <FormButton label="Reject" className="btn danger small" fields={[{ name: 'note', label: 'Reason', type: 'textarea', required: true }]}
                        onSubmit={async (v) => { await api.post(`properties/${p.id}/reject/`, v); reload() }} />
                    )}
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

export function ActivityPage() {
  const [page, setPage] = useState(1)
  const [search, setSearch] = useState('')
  const { data, rows, loading, error } = useList(`admin/activity/?${new URLSearchParams({ page: String(page), page_size: '30', search })}`)
  return (
    <>
      <PageHeader title="Activity log" subtitle="Audit trail of platform actions.">
        <input aria-label="Search activity" placeholder="Search…" value={search} onChange={(e) => { setSearch(e.target.value); setPage(1) }} />
      </PageHeader>
      <Loadable loading={loading} error={error} empty={!rows.length} emptyTitle="No activity">
        <div className="card table-wrap">
          <table>
            <thead><tr><th>When</th><th>Who</th><th>Action</th><th>Description</th></tr></thead>
            <tbody>{rows.map((a) => <tr key={a.id}><td className="nowrap">{dateTime(a.created_at)}</td><td>{a.actor?.display_name || 'System'}</td><td><code>{a.action}</code></td><td>{a.description}</td></tr>)}</tbody>
          </table>
        </div>
        <Pager data={data} page={page} setPage={setPage} />
      </Loadable>
    </>
  )
}
