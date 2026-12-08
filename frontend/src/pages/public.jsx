import { useState } from 'react'
import { Link, useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { Badge, clean, Contact, FormButton, ActionButton, Loadable, PageHeader, PropertyCard, PropertyImage, MessageButton } from '../components/ui'
import { useAuth, useToast } from '../context/auth'
import api, { errorMessage } from '../lib/api'
import { date, money, options, PROPERTY_TYPES, ROLES, shortMoney } from '../lib/format'
import { useFetch, useList } from '../lib/hooks'
import { PropertyFormButton } from './property'
import Icon from '../components/Icon'

export function PropertiesPage() {
  const [params, setParams] = useSearchParams()
  const inApp = useLocation().pathname.startsWith('/app')
  const page = Number(params.get('page') || 1)
  const query = new URLSearchParams(params)
  query.set('page_size', '12')
  const { data, rows, count, loading, error } = useList(`properties/?${query}`)

  const set = (key, value) => {
    const next = new URLSearchParams(params)
    if (value) next.set(key, value)
    else next.delete(key)
    if (key !== 'page') next.delete('page')
    setParams(next, { replace: true })
  }
  const input = (key, label, props = {}) => (
    <label className="field"><span>{label}</span><input value={params.get(key) || ''} onChange={(e) => set(key, e.target.value)} {...props} /></label>
  )
  const select = (key, label, opts, all) => (
    <label className="field"><span>{label}</span>
      <select value={params.get(key) || ''} onChange={(e) => set(key, e.target.value)}>
        <option value="">{all}</option>
        {opts.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
      </select>
    </label>
  )

  return (
    <div className={inApp ? '' : 'container'}>
      <PageHeader title="Properties" subtitle={`${count} listing${count === 1 ? '' : 's'}`} />
      <div className="card pad filters">
        <label className="field search-field"><span>Search</span>
          <span className="with-icon"><Icon name="search" size={17} />
            <input value={params.get('search') || ''} onChange={(e) => set('search', e.target.value)} placeholder="Villa, garden, locality…" />
          </span>
        </label>
        {input('city', 'City', { placeholder: 'Any city' })}
        {select('property_type', 'Type', options(PROPERTY_TYPES), 'All types')}
        {select('bedrooms', 'Bedrooms', [1, 2, 3, 4].map((n) => ({ value: String(n), label: `${n}+ BHK` })), 'Any')}
        <div className="field"><span>Price (₹)</span>
          <span className="range">
            <input aria-label="Minimum price" inputMode="numeric" placeholder="Min" value={params.get('min_price') || ''} onChange={(e) => set('min_price', e.target.value.replace(/\D/g, ''))} />
            <input aria-label="Maximum price" inputMode="numeric" placeholder="Max" value={params.get('max_price') || ''} onChange={(e) => set('max_price', e.target.value.replace(/\D/g, ''))} />
          </span>
        </div>
        {select('ordering', 'Sort by', [{ value: 'price', label: 'Price: low to high' }, { value: '-price', label: 'Price: high to low' }, { value: '-created_at', label: 'Newest' }, { value: '-area_sqft', label: 'Largest' }], 'Featured')}
        {[...params.keys()].some((k) => k !== 'page') && (
          <button type="button" className="linklike clear-filters" onClick={() => setParams({}, { replace: true })}>Clear filters</button>
        )}
      </div>
      <Loadable loading={loading} error={error} empty={!rows.length} emptyTitle="No properties match" emptyHint="Try widening your filters.">
        <div className="grid three">
          {rows.map((p) => <PropertyCard key={p.id} property={p} to={`${inApp ? '/app' : ''}/properties/${p.id}`} />)}
        </div>
        <div className="pager">
          <button type="button" className="btn ghost small" disabled={!data?.previous} onClick={() => set('page', String(page - 1))}>← Previous</button>
          <span>Page {page}</span>
          <button type="button" className="btn ghost small" disabled={!data?.next} onClick={() => set('page', String(page + 1))}>Next →</button>
        </div>
      </Loadable>
    </div>
  )
}

export function PropertyDetailPage() {
  const { id } = useParams()
  const { user } = useAuth()
  const toast = useToast()
  const navigate = useNavigate()
  const inApp = useLocation().pathname.startsWith('/app')
  const { data: p, loading, error, reload } = useFetch(`properties/${id}/`)
  const [photo, setPhoto] = useState('')

  if (loading || error) return <div className="container"><Loadable loading={loading} error={error} /></div>

  const isParty = user && (p.seller.id === user.id || p.broker?.id === user.id)
  const isBuyer = user?.role === 'buyer'
  const live = p.status === 'approved'

  const upload = async (event) => {
    const body = new FormData()
    for (const file of event.target.files) body.append('images', file)
    event.target.value = ''
    try {
      await api.post(`properties/${p.id}/images/`, body)
      toast('Photos uploaded')
      reload()
    } catch (e) {
      toast(errorMessage(e), 'error')
    }
  }

  return (
    <div className={inApp ? '' : 'container'}>
      <PageHeader title={p.title} subtitle={`${p.address}, ${[p.locality, p.city, p.state].filter(Boolean).join(', ')}`}>
        <Badge value={p.status} label={p.status_display} />
        {user && !isParty && (
          <ActionButton url={`properties/${p.id}/save/`} method={p.is_saved ? 'delete' : 'post'} className="btn ghost"
            label={p.is_saved ? '♥ Saved' : '♡ Save'} onDone={reload} />
        )}
        {(isParty || user?.role === 'admin') && p.status !== 'sold' && <PropertyFormButton property={p} onSaved={reload} />}
      </PageHeader>

      {p.review_note && (isParty || user?.role === 'admin') && <div className="notice">Reviewer note: {p.review_note}</div>}

      <div className="split">
        <div>
          <div className="card">
            <PropertyImage property={p} tall src={photo} />
            {p.images.length > 1 && (
              <div className="thumbs">
                {p.images.map((i, n) => (
                  <button type="button" key={i.id} aria-label={`Photo ${n + 1}`} aria-pressed={(photo || p.image) === i.image} onClick={() => setPhoto(i.image)}>
                    <img src={i.image} alt="" />
                  </button>
                ))}
              </div>
            )}
            {p.images.some((i) => i.caption === 'Representative demo photo') && <p className="muted small-text pad-x">Demo listing: photos are representative stock images.</p>}
            <div className="pad">
              <div className="row between wrap">
                <strong className="price big">{shortMoney(p.price)}</strong>
                <span className="muted">{money(p.price_per_sqft)} / sq.ft</span>
              </div>
              <dl className="facts">
                {[['Type', p.type_display], ['Area', `${p.area_sqft.toLocaleString('en-IN')} sq.ft`], ['Bedrooms', p.bedrooms || '—'], ['Bathrooms', p.bathrooms || '—'], ['Floors', p.floors], ['Year built', p.year_built || '—'], ['Furnishing', p.furnishing || '—'], ['Facing', p.facing || '—'], ['Listed', date(p.created_at)]].map(([k, v]) => (
                  <div key={k}><dt>{k}</dt><dd>{v}</dd></div>
                ))}
              </dl>
              <h3>About this property</h3>
              <p className="prewrap">{p.description}</p>
              {p.amenities.length > 0 && <div className="chips">{p.amenities.map((a) => <span key={a}>{a}</span>)}</div>}
            </div>
          </div>
        </div>

        <aside className="stack">
          <div className="card pad stack">
            <h3>Contact</h3>
            {p.broker && <Contact person={p.broker} role="Broker" subject={p.title} />}
            <div className="contact">
              <div className="avatar">{p.seller.display_name[0]}</div>
              <div className="grow"><strong>{p.seller.display_name}</strong><div className="muted small-text">Seller</div></div>
              {!p.broker && <MessageButton to={p.seller} subject={p.title} property={p.id} />}
            </div>

            {!user && <Link className="btn block" to="/login" state={{ from: `/app/properties/${p.id}` }}>Sign in to enquire or book a visit</Link>}

            {isBuyer && live && (
              <>
                <FormButton label="Send enquiry" className="btn block" success="Enquiry sent" submitLabel="Send"
                  fields={[{ name: 'message', label: 'Your message', type: 'textarea', required: true }, { name: 'contact_phone', label: 'Phone', type: 'tel', full: true }]}
                  initial={{ contact_phone: user.phone, message: `Hi, I am interested in "${p.title}".` }}
                  onSubmit={async (v) => { await api.post('enquiries/', { ...v, property: p.id }); navigate('/app/enquiries') }} />
                <FormButton label="Book site visit" className="btn gold block" success="Visit requested" submitLabel="Request visit"
                  fields={[{ name: 'scheduled_at', label: 'Preferred date & time', type: 'datetime-local', required: true, full: true }, { name: 'buyer_note', label: 'Note', type: 'textarea' }]}
                  onSubmit={async (v) => { await api.post('visits/', { ...v, scheduled_at: new Date(v.scheduled_at).toISOString(), property: p.id }); navigate('/app/visits') }} />
                <FormButton label="Make an offer" className="btn ghost block" success="Offer submitted" submitLabel="Submit offer"
                  initial={{ amount: String(Math.round(p.price)) }}
                  fields={[{ name: 'amount', label: 'Offer amount (₹)', type: 'number', min: 1, required: true, full: true }, { name: 'message', label: 'Message', type: 'textarea' }]}
                  onSubmit={async (v) => { await api.post('offers/', { ...clean(v), property: p.id }); navigate('/app/offers') }} />
              </>
            )}
            {isBuyer && p.property_type === 'plot' && live && <Link className="btn ghost block" to={`/app/requests?plot=${p.id}`}>Build on this plot</Link>}
          </div>

          {isParty && (
            <div className="card pad stack">
              <h3>Manage listing</h3>
              <p className="muted small-text">{p.views_count} views · {p.commission_rate}% broker commission</p>
              <label className="btn ghost block file-btn">Upload photos<input type="file" accept="image/*" multiple onChange={upload} /></label>
              {p.status !== 'sold' && p.status !== 'archived' && (
                <ActionButton url={`properties/${p.id}/archive/`} label="Archive listing" className="btn danger block" confirm="Hide this listing from buyers?" onDone={reload} />
              )}
            </div>
          )}

          {user?.role === 'admin' && (
            <div className="card pad stack">
              <h3>Admin review</h3>
              {p.status !== 'approved' && <ActionButton url={`properties/${p.id}/approve/`} label="Approve" className="btn block" onDone={reload} />}
              {['pending', 'approved'].includes(p.status) && (
                <FormButton label="Reject" className="btn danger block" fields={[{ name: 'note', label: 'Reason', type: 'textarea', required: true }]}
                  onSubmit={async (v) => { await api.post(`properties/${p.id}/reject/`, v); reload() }} />
              )}
              <ActionButton url={`properties/${p.id}/feature/`} label={p.is_featured ? 'Remove featured' : 'Mark featured'} className="btn ghost block" onDone={reload} />
            </div>
          )}
        </aside>
      </div>
    </div>
  )
}

export function ProvidersPage() {
  const { user } = useAuth()
  const inApp = useLocation().pathname.startsWith('/app')
  const defaults = { seller: 'broker', construction: 'architect', architect: 'construction' }
  const [role, setRole] = useState((inApp && defaults[user?.role]) || '')
  const [search, setSearch] = useState('')
  const { rows, loading, error } = useList(`directory/?${new URLSearchParams(clean({ role, search }))}`)
  const people = rows.filter((p) => p.role !== 'seller')

  return (
    <div className={inApp ? '' : 'container'}>
      <PageHeader title="Verified professionals" subtitle="Brokers, architects and construction companies verified by BuildSense." />
      <div className="card pad filters">
        <label className="field"><span>Search</span><input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Name, city, speciality" /></label>
        <label className="field"><span>Role</span>
          <select value={role} onChange={(e) => setRole(e.target.value)}>
            <option value="">All</option>
            {['broker', 'architect', 'construction'].map((r) => <option key={r} value={r}>{ROLES[r]}</option>)}
          </select>
        </label>
      </div>
      <Loadable loading={loading} error={error} empty={!people.length} emptyTitle="No professionals found">
        <div className="grid three">
          {people.map((p) => (
            <div key={p.id} className="card pad stack">
              <div className="contact">
                <div className="avatar">{p.display_name[0]}</div>
                <div><strong>{p.display_name}</strong> <span className="verified">✓</span><div className="muted small-text">{p.role_display}</div></div>
              </div>
              <p className="muted small-text">{[p.specialization, p.city, p.years_experience ? `${p.years_experience} yrs` : ''].filter(Boolean).join(' · ')}</p>
              {p.bio && <p>{p.bio}</p>}
              <MessageButton to={p} className="btn ghost small" />
            </div>
          ))}
        </div>
      </Loadable>
    </div>
  )
}
