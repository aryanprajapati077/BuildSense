import { useState } from 'react'
import { Link } from 'react-router-dom'
import { ActionButton, Badge, clean, Contact, FormButton, Loadable, PageHeader, PropertyCard } from '../components/ui'
import { useAuth } from '../context/auth'
import api from '../lib/api'
import { date, dateTime, money, options, PAYMENT_METHODS, PROPERTY_TYPES } from '../lib/format'
import { useList } from '../lib/hooks'

const toOptions = (rows) => rows.map((u) => ({ value: String(u.id), label: `${u.display_name}${u.city ? ` — ${u.city}` : ''}` }))

export function PropertyFormButton({ property, onSaved }) {
  const { user } = useAuth()
  const editing = !!property
  const wantsSeller = !editing && (user.role === 'broker' || user.role === 'admin')
  const wantsBroker = user.role === 'seller'
  const sellers = useList(wantsSeller ? 'directory/?role=seller' : null)
  const brokers = useList(wantsBroker ? 'directory/?role=broker' : null)

  const fields = [
    ...(wantsSeller ? [{ name: 'seller_id', label: 'Seller (property owner)', type: 'select', required: true, full: true, options: toOptions(sellers.rows) }] : []),
    { name: 'title', label: 'Title', required: true, full: true, maxLength: 200 },
    { name: 'property_type', label: 'Type', type: 'select', required: true, options: options(PROPERTY_TYPES) },
    { name: 'price', label: 'Price (₹)', type: 'number', min: 1, required: true },
    { name: 'area_sqft', label: 'Area (sq.ft)', type: 'number', min: 1, required: true },
    { name: 'bedrooms', label: 'Bedrooms', type: 'number', min: 0 },
    { name: 'bathrooms', label: 'Bathrooms', type: 'number', min: 0 },
    { name: 'floors', label: 'Floors', type: 'number', min: 0 },
    { name: 'year_built', label: 'Year built', type: 'number', min: 1800, max: 2100 },
    { name: 'facing', label: 'Facing' },
    { name: 'furnishing', label: 'Furnishing' },
    { name: 'address', label: 'Address', required: true, full: true },
    { name: 'locality', label: 'Locality' },
    { name: 'city', label: 'City', required: true },
    { name: 'state', label: 'State', required: true },
    { name: 'pincode', label: 'PIN code' },
    { name: 'amenities', label: 'Amenities', hint: 'Separate with commas', full: true },
    { name: 'description', label: 'Description', type: 'textarea', required: true },
    ...(wantsBroker ? [{ name: 'broker_id', label: 'Broker (optional)', type: 'select', options: toOptions(brokers.rows), hint: 'The broker handles enquiries and visits.' }] : []),
    { name: 'commission_rate', label: 'Broker commission %', type: 'number', min: 0, max: 10, step: '0.25' },
    { name: 'cover_image_url', label: 'Cover image URL (optional)', type: 'url', full: true },
  ]

  const keys = fields.map((f) => f.name)
  const initial = editing
    ? {
        ...Object.fromEntries(keys.map((k) => [k, property[k] ?? ''])),
        amenities: property.amenities.join(', '),
        broker_id: property.broker ? String(property.broker.id) : '',
      }
    : { commission_rate: '2', floors: '1', state: user.state || '', city: user.city || '' }

  const submit = async (values) => {
    const body = clean(Object.fromEntries(keys.map((k) => [k, values[k] ?? ''])))
    body.amenities = (values.amenities || '').split(',').map((a) => a.trim()).filter(Boolean)
    if (editing) {
      // Optional text fields must be sent when cleared.
      for (const k of ['facing', 'furnishing', 'locality', 'pincode', 'cover_image_url']) body[k] = values[k] || ''
      if (wantsBroker) body.broker_id = values.broker_id || null
      await api.patch(`properties/${property.id}/`, body)
    } else {
      await api.post('properties/', body)
    }
    onSaved?.()
  }

  return (
    <FormButton wide label={editing ? 'Edit' : '+ Add property'} title={editing ? 'Edit property' : 'Add property'}
      className={editing ? 'btn ghost' : 'btn'} fields={fields} initial={initial} onSubmit={submit}
      success={editing ? 'Listing updated' : 'Listing submitted for admin approval'} />
  )
}

export function ListingsPage() {
  const { rows, loading, error, reload } = useList('properties/?scope=mine')
  return (
    <>
      <PageHeader title="Listings" subtitle="New and rejected-then-edited listings go to the admin for approval.">
        <PropertyFormButton onSaved={reload} />
      </PageHeader>
      <Loadable loading={loading} error={error} empty={!rows.length} emptyTitle="No listings yet" emptyHint="Add your first property.">
        <div className="grid three">
          {rows.map((p) => (
            <PropertyCard key={p.id} property={p} to={`/app/listings/${p.id}`}
              footer={<p className="small-text muted">{p.enquiry_count} enquiries · {p.views_count} views{p.review_note && p.status === 'rejected' ? ` · ${p.review_note}` : ''}</p>} />
          ))}
        </div>
      </Loadable>
    </>
  )
}

export function SavedPage() {
  const { rows, loading, error } = useList('properties/?scope=saved')
  return (
    <>
      <PageHeader title="Saved properties" />
      <Loadable loading={loading} error={error} empty={!rows.length} emptyTitle="Nothing saved" emptyHint="Tap ♡ Save on a property to keep it here.">
        <div className="grid three">{rows.map((p) => <PropertyCard key={p.id} property={p} to={`/app/properties/${p.id}`} />)}</div>
      </Loadable>
    </>
  )
}

function RecommendButton({ buyer }) {
  const properties = useList('properties/?status=approved')
  const providers = useList('directory/')
  return (
    <FormButton label="Recommend" className="btn ghost small" title={`Recommend to ${buyer.display_name}`} success="Recommendation sent"
      fields={[
        { name: 'property', label: 'Property', type: 'select', full: true, options: properties.rows.map((p) => ({ value: String(p.id), label: `${p.title} — ${p.city}` })) },
        { name: 'provider_id', label: 'Or a service provider', type: 'select', full: true, options: toOptions(providers.rows.filter((p) => ['architect', 'construction'].includes(p.role))) },
        { name: 'note', label: 'Note', type: 'textarea' },
      ]}
      onSubmit={(v) => api.post('referrals/', { ...clean(v), buyer_id: buyer.id })} />
  )
}

export function EnquiriesPage() {
  const { user } = useAuth()
  const [status, setStatus] = useState('')
  const { rows, loading, error, reload } = useList(`enquiries/${status ? `?status=${status}` : ''}`)
  const statuses = { new: 'New', contacted: 'Contacted', visit_scheduled: 'Visit scheduled', negotiating: 'Negotiating', closed: 'Closed' }
  return (
    <>
      <PageHeader title="Enquiries">
        <select aria-label="Filter by status" value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">All statuses</option>
          {options(statuses).map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
        </select>
      </PageHeader>
      <Loadable loading={loading} error={error} empty={!rows.length} emptyTitle="No enquiries">
        <div className="stack">
          {rows.map((e) => (
            <div className="card pad stack" key={e.id}>
              <div className="row between wrap">
                <div>
                  <h3><Link to={`/app/properties/${e.property}`}>{e.property_title}</Link></h3>
                  <span className="muted small-text">{e.property_city} · {dateTime(e.created_at)}</span>
                </div>
                <Badge value={e.status} label={e.status_display} />
              </div>
              <Contact person={user.id === e.buyer.id ? e.assigned_to : e.buyer} />
              <p className="quote">{e.message}</p>
              {e.response && <p className="quote reply"><strong>Reply:</strong> {e.response}</p>}
              <div className="actions">
                {e.thread && <Link className="btn ghost small" to={`/app/messages/${e.thread}`}>Open conversation</Link>}
                {user.role !== 'buyer' && (
                  <FormButton label="Respond" className="btn small" success="Reply sent"
                    initial={{ status: e.status === 'new' ? 'contacted' : e.status }}
                    fields={[{ name: 'response', label: 'Reply', type: 'textarea' }, { name: 'status', label: 'Status', type: 'select', required: true, options: options(statuses) }]}
                    onSubmit={async (v) => { await api.post(`enquiries/${e.id}/respond/`, v); reload() }} />
                )}
                {user.role === 'broker' && <RecommendButton buyer={e.buyer} />}
              </div>
            </div>
          ))}
        </div>
      </Loadable>
    </>
  )
}

export function VisitsPage() {
  const { user } = useAuth()
  const { rows, loading, error, reload } = useList('visits/?ordering=-scheduled_at')
  const isBuyer = user.role === 'buyer'
  return (
    <>
      <PageHeader title="Site visits" subtitle={isBuyer ? 'Book a visit from any property page.' : 'Confirm, reschedule and complete visits.'} />
      <Loadable loading={loading} error={error} empty={!rows.length} emptyTitle="No site visits">
        <div className="stack">
          {rows.map((v) => {
            const open = ['requested', 'confirmed'].includes(v.status)
            return (
              <div className="card pad stack" key={v.id}>
                <div className="row between wrap">
                  <div>
                    <h3><Link to={`/app/properties/${v.property}`}>{v.property_title}</Link></h3>
                    <span className="muted small-text">{v.property_address}</span>
                  </div>
                  <div className="right"><strong>{dateTime(v.scheduled_at)}</strong><br /><Badge value={v.status} label={v.status_display} /></div>
                </div>
                <Contact person={isBuyer ? v.host : v.buyer} />
                {v.buyer_note && <p className="quote">{v.buyer_note}</p>}
                {v.host_note && <p className="quote reply">{v.host_note}</p>}
                {v.rating && <p className="small-text">Buyer rating: {'★'.repeat(v.rating)} {v.feedback}</p>}
                <div className="actions">
                  {!isBuyer && v.status === 'requested' && <ActionButton url={`visits/${v.id}/confirm/`} label="Confirm" success="Visit confirmed" onDone={reload} />}
                  {!isBuyer && v.status === 'confirmed' && <ActionButton url={`visits/${v.id}/complete/`} label="Mark completed" onDone={reload} />}
                  {open && (
                    <FormButton label="Reschedule" className="btn ghost small" success="Visit rescheduled"
                      fields={[{ name: 'scheduled_at', label: 'New date & time', type: 'datetime-local', required: true, full: true }, { name: 'note', label: 'Note', type: 'textarea' }]}
                      onSubmit={async (f) => { await api.post(`visits/${v.id}/reschedule/`, { ...f, scheduled_at: new Date(f.scheduled_at).toISOString() }); reload() }} />
                  )}
                  {open && <ActionButton url={`visits/${v.id}/cancel/`} label="Cancel visit" className="btn danger small" confirm="Cancel this visit?" onDone={reload} />}
                  {isBuyer && v.status === 'completed' && !v.rating && (
                    <FormButton label="Leave feedback" className="btn small"
                      fields={[{ name: 'rating', label: 'Rating', type: 'select', required: true, options: [5, 4, 3, 2, 1].map((n) => ({ value: String(n), label: '★'.repeat(n) })) }, { name: 'feedback', label: 'Comments', type: 'textarea' }]}
                      onSubmit={async (f) => { await api.post(`visits/${v.id}/feedback/`, f); reload() }} />
                  )}
                </div>
              </div>
            )
          })}
        </div>
      </Loadable>
    </>
  )
}

export function OffersPage() {
  const { user } = useAuth()
  const { rows, loading, error, reload } = useList('offers/')
  const isBuyer = user.role === 'buyer'
  const sellerSide = ['seller', 'broker'].includes(user.role)
  return (
    <>
      <PageHeader title={user.role === 'admin' ? 'Sales' : 'Offers'} subtitle="Accepting an offer reserves the property; completing it records the sale and any commission." />
      <Loadable loading={loading} error={error} empty={!rows.length} emptyTitle="No offers yet">
        <div className="stack">
          {rows.map((o) => (
            <div className="card pad stack" key={o.id}>
              <div className="row between wrap">
                <div>
                  <h3><Link to={`/app/properties/${o.property}`}>{o.property_title}</Link></h3>
                  <span className="muted small-text">Asking {money(o.asking_price)} · {date(o.created_at)}</span>
                </div>
                <div className="right"><strong className="price">{money(o.amount)}</strong><br /><Badge value={o.status} label={o.status_display} /></div>
              </div>
              {isBuyer ? <Contact person={o.broker || o.seller} role={o.broker ? 'Broker' : 'Seller'} /> : <Contact person={o.buyer} role="Buyer" />}
              {o.message && <p className="quote">{o.message}</p>}
              {o.response_note && <p className="quote reply">{o.response_note}</p>}
              {['accepted', 'completed'].includes(o.status) && <p className="small-text">Confirmed payments: <strong>{money(o.amount_paid)}</strong> of {money(o.amount)}</p>}
              <div className="actions">
                {sellerSide && o.status === 'pending' && (
                  <>
                    <ActionButton url={`offers/${o.id}/accept/`} label="Accept" confirm="Accept this offer? Other pending offers will be declined." success="Offer accepted" onDone={reload} />
                    <ActionButton url={`offers/${o.id}/reject/`} label="Decline" className="btn danger small" confirm="Decline this offer?" onDone={reload} />
                  </>
                )}
                {sellerSide && o.status === 'accepted' && <ActionButton url={`offers/${o.id}/complete/`} label="Complete sale" confirm="Mark this sale as completed? The property will show as sold." success="Sale completed" onDone={reload} />}
                {isBuyer && ['pending', 'accepted'].includes(o.status) && <ActionButton url={`offers/${o.id}/withdraw/`} label="Withdraw" className="btn danger small" confirm="Withdraw your offer?" onDone={reload} />}
                {(isBuyer || sellerSide) && ['accepted', 'completed'].includes(o.status) && (
                  <FormButton label={isBuyer ? 'Record a payment' : 'Request payment'} className="btn ghost small" success="Saved — see Payments"
                    initial={{ title: 'Booking amount' }}
                    fields={[
                      { name: 'title', label: 'Description', required: true, full: true },
                      { name: 'amount', label: 'Amount (₹)', type: 'number', min: 1, required: true },
                      ...(isBuyer
                        ? [{ name: 'method', label: 'Paid by', type: 'select', required: true, options: options(PAYMENT_METHODS) }, { name: 'reference', label: 'Transaction reference', full: true }]
                        : [{ name: 'due_date', label: 'Due date', type: 'date' }]),
                    ]}
                    onSubmit={async (v) => { await api.post('payments/', { ...clean(v), offer: o.id }); reload() }} />
                )}
              </div>
            </div>
          ))}
        </div>
      </Loadable>
    </>
  )
}

export function CommissionsPage() {
  const { user } = useAuth()
  const { rows, loading, error, reload } = useList('commissions/')
  const sum = (status) => rows.filter((c) => c.status === status).reduce((s, c) => s + Number(c.amount), 0)
  return (
    <>
      <PageHeader title={user.role === 'seller' ? 'Broker commissions' : 'Commissions & earnings'} />
      <div className="grid three">
        <div className="card pad stat"><span>Deals</span><strong>{rows.length}</strong></div>
        <div className="card pad stat"><span>Paid</span><strong>{money(sum('paid'))}</strong></div>
        <div className="card pad stat"><span>Pending</span><strong>{money(sum('pending'))}</strong></div>
      </div>
      <Loadable loading={loading} error={error} empty={!rows.length} emptyTitle="No commissions yet" emptyHint="A commission appears when a brokered sale completes.">
        <div className="card table-wrap">
          <table>
            <thead><tr><th>Property</th><th>Broker</th><th>Sale</th><th>Rate</th><th>Commission</th><th>Status</th><th /></tr></thead>
            <tbody>
              {rows.map((c) => (
                <tr key={c.id}>
                  <td>{c.property_title}</td><td>{c.broker.display_name}</td><td>{money(c.sale_amount)}</td><td>{c.rate}%</td>
                  <td><strong>{money(c.amount)}</strong></td><td><Badge value={c.status === 'paid' ? 'completed' : 'pending'} label={c.status} /></td>
                  <td>{c.status === 'pending' && user.role !== 'broker' && <ActionButton url={`commissions/${c.id}/mark_paid/`} label="Mark paid" confirm="Confirm this commission has been paid?" onDone={reload} />}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Loadable>
    </>
  )
}

export function RecommendationsPage() {
  const { user } = useAuth()
  const { rows, loading, error } = useList('referrals/')
  const isBuyer = user.role === 'buyer'
  return (
    <>
      <PageHeader title="Recommendations" subtitle={isBuyer ? 'Properties and providers suggested by your brokers.' : 'Send recommendations from the Enquiries page.'} />
      <Loadable loading={loading} error={error} empty={!rows.length} emptyTitle="No recommendations yet">
        <div className="stack">
          {rows.map((r) => (
            <div className="card pad stack" key={r.id}>
              <Contact person={isBuyer ? r.broker : r.buyer} />
              {r.property && <p>Property: <Link to={`/app/properties/${r.property}`}>{r.property_title}</Link></p>}
              {r.provider && <Contact person={r.provider} />}
              {r.note && <p className="quote">{r.note}</p>}
              <span className="muted small-text">{dateTime(r.created_at)}</span>
            </div>
          ))}
        </div>
      </Loadable>
    </>
  )
}
