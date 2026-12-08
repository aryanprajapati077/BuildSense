import { useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { ActionButton, Badge, clean, Contact, Field, FormButton, Loadable, Modal, PageHeader, Progress } from '../components/ui'
import { useAuth, useToast } from '../context/auth'
import { canOpen } from '../lib/access'
import api, { errorMessage } from '../lib/api'
import { date, dateTime, EXPENSE_CATEGORIES, MATERIAL_CATEGORIES, money, options, PAYMENT_METHODS, shortMoney, STAGES, STYLES } from '../lib/format'
import { useFetch, useList } from '../lib/hooks'

const toOptions = (rows) => rows.map((u) => ({ value: u.id, label: `${u.display_name}${u.city ? ` — ${u.city}` : ''}` }))

// ------------------------------------------------------------------ requests
function NewRequest({ onCreated }) {
  const { user } = useAuth()
  const [params, setParams] = useSearchParams()
  const plotId = params.get('plot')
  const [open, setOpen] = useState(!!plotId)
  const architects = useList('directory/?role=architect')
  const companies = useList('directory/?role=construction')
  const plots = useList('properties/?property_type=plot')
  const navigate = useNavigate()

  const fields = [
    { name: 'title', label: 'Project title', required: true, full: true },
    { name: 'requirements', label: 'Requirements', type: 'textarea', required: true, placeholder: 'Rooms, style, special needs…' },
    { name: 'city', label: 'City', required: true },
    { name: 'state', label: 'State' },
    { name: 'address', label: 'Site address', full: true },
    { name: 'plot_area_sqft', label: 'Plot area (sq.ft)', type: 'number', min: 1, required: true },
    { name: 'built_up_area_sqft', label: 'Built-up area (sq.ft)', type: 'number', min: 1 },
    { name: 'floors', label: 'Floors', type: 'number', min: 1, max: 50 },
    { name: 'bedrooms', label: 'Bedrooms', type: 'number', min: 0 },
    { name: 'bathrooms', label: 'Bathrooms', type: 'number', min: 0 },
    { name: 'style', label: 'Style', type: 'select', options: options(STYLES) },
    { name: 'budget_min', label: 'Budget from (₹)', type: 'number', min: 0, required: true },
    { name: 'budget_max', label: 'Budget up to (₹)', type: 'number', min: 0, required: true },
    { name: 'preferred_start_date', label: 'Preferred start', type: 'date' },
    { section: 'Land' },
    { name: 'needs_plot', label: 'I still need a plot', type: 'checkbox' },
    { name: 'plot', label: 'Link a listed plot', type: 'select', options: plots.rows.map((p) => ({ value: String(p.id), label: `${p.title} — ${shortMoney(p.price)}` })) },
    { section: 'Who should receive this?' },
    { name: 'architect_id', label: 'Architect / engineer', type: 'select', full: true, options: toOptions(architects.rows) },
    { name: 'company_ids', label: 'Construction companies', type: 'checklist', options: toOptions(companies.rows) },
  ]

  const close = () => { setOpen(false); if (plotId) setParams({}, { replace: true }) }

  return (
    <>
      <button type="button" className="btn" onClick={() => setOpen(true)}>+ New construction request</button>
      {open && (
        <Modal title="New construction request" onClose={close} wide>
          <RequestForm fields={fields} initial={{ city: user.city, state: user.state, floors: '2', bedrooms: '3', bathrooms: '2', style: 'modern', plot: plotId || '', needs_plot: !!plotId }}
            onCancel={close}
            onSubmit={async (values) => {
              const { data } = await api.post('construction-requests/', clean(values))
              onCreated()
              navigate(`/app/requests/${data.id}`)
            }} />
        </Modal>
      )}
    </>
  )
}

function RequestForm({ fields, initial, onSubmit, onCancel }) {
  const [values, setValues] = useState(initial)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  return (
    <form className="form" onSubmit={async (e) => {
      e.preventDefault()
      setBusy(true)
      setError('')
      try { await onSubmit(values) } catch (err) { setError(errorMessage(err)); setBusy(false) }
    }}>
      {fields.map((f) => f.section ? <h3 key={f.section} className="full">{f.section}</h3>
        : <Field key={f.name} field={f} value={values[f.name]} onChange={(v) => setValues((s) => ({ ...s, [f.name]: v }))} />)}
      {error && <div className="alert full">{error}</div>}
      <div className="form-actions full">
        <button type="button" className="btn ghost" onClick={onCancel}>Cancel</button>
        <button type="submit" className="btn" disabled={busy}>Submit request</button>
      </div>
    </form>
  )
}

export function RequestsPage() {
  const { user } = useAuth()
  const { rows, loading, error, reload } = useList('construction-requests/')
  const subtitle = { buyer: 'Your requests to design and build.', architect: 'Requests you have been invited to design.', construction: 'Requests sent to your company.', admin: 'All requests on the platform.' }[user.role]
  return (
    <>
      <PageHeader title="Construction requests" subtitle={subtitle}>
        {user.role === 'buyer' && <NewRequest onCreated={reload} />}
      </PageHeader>
      <Loadable loading={loading} error={error} empty={!rows.length} emptyTitle="No requests yet">
        <div className="grid two">
          {rows.map((r) => (
            <Link to={`/app/requests/${r.id}`} className="card pad stack linkcard" key={r.id}>
              <div className="row between"><h3>{r.title}</h3><Badge value={r.status} label={r.status_display} /></div>
              <p className="muted small-text">{r.city} · {r.plot_area_sqft.toLocaleString('en-IN')} sq.ft · {r.floors} floor(s) · {r.bedrooms} BHK</p>
              <p>Budget {shortMoney(r.budget_min)} – {shortMoney(r.budget_max)}</p>
              <p className="small-text muted">
                {user.role !== 'buyer' && `By ${r.buyer.display_name} · `}
                {r.quotation_count !== null && `${r.quotation_count} quotation(s) · `}{date(r.created_at)}
              </p>
              {user.role === 'architect' && r.architect_status === 'invited' && <Badge value="invited" label="Awaiting your response" />}
            </Link>
          ))}
        </div>
      </Loadable>
    </>
  )
}

// ------------------------------------------------------------------ designs
const BLANK = { category: 'cement', item: '', quantity: '', unit: '', unit_rate: '' }

function MaterialsEditor({ rows, setRows }) {
  const set = (i, key, value) => setRows(rows.map((r, j) => (j === i ? { ...r, [key]: value } : r)))
  const total = rows.reduce((s, r) => s + Number(r.quantity || 0) * Number(r.unit_rate || 0), 0)
  return (
    <div className="full stack">
      <h3>Material estimate <span className="muted small-text">{money(total)}</span></h3>
      {rows.map((r, i) => (
        <div className="material-row" key={i}>
          <select aria-label="Category" value={r.category} onChange={(e) => set(i, 'category', e.target.value)}>
            {options(MATERIAL_CATEGORIES).map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
          </select>
          <input aria-label="Item" placeholder="Item" required value={r.item} onChange={(e) => set(i, 'item', e.target.value)} />
          <input aria-label="Quantity" placeholder="Qty" type="number" min="0" step="0.01" required value={r.quantity} onChange={(e) => set(i, 'quantity', e.target.value)} />
          <input aria-label="Unit" placeholder="Unit" required value={r.unit} onChange={(e) => set(i, 'unit', e.target.value)} />
          <input aria-label="Rate" placeholder="Rate ₹" type="number" min="0" step="0.01" required value={r.unit_rate} onChange={(e) => set(i, 'unit_rate', e.target.value)} />
          <button type="button" className="icon-btn" aria-label="Remove row" onClick={() => setRows(rows.filter((_, j) => j !== i))}>×</button>
        </div>
      ))}
      <button type="button" className="btn ghost small start" onClick={() => setRows([...rows, { ...BLANK }])}>+ Add material</button>
    </div>
  )
}

function DesignForm({ requestId, design, onSaved }) {
  const [open, setOpen] = useState(false)
  const [values, setValues] = useState({})
  const [materials, setMaterials] = useState([])
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const toast = useToast()
  const editing = design && design.status === 'submitted'
  const fields = [
    { name: 'title', label: 'Design title', required: true, full: true },
    { name: 'description', label: 'Concept', type: 'textarea' },
    { name: 'built_up_area_sqft', label: 'Built-up area (sq.ft)', type: 'number', min: 1 },
    { name: 'floors', label: 'Floors', type: 'number', min: 1 },
    { name: 'room_layout', label: 'Floor plan (room by room)', type: 'textarea' },
    { name: 'technical_notes', label: 'Technical guidance', type: 'textarea' },
    { name: 'design_fee', label: 'Design fee (₹)', type: 'number', min: 0 },
    { name: 'attachment_url', label: 'Drawing link (optional)', type: 'url' },
    { name: 'file', label: 'Floor plan file (PDF / image / DWG)', type: 'file', accept: '.pdf,.png,.jpg,.jpeg,.webp,.dwg', full: true },
  ]
  const start = () => {
    const base = design || {}
    setValues(Object.fromEntries(fields.filter((f) => f.name !== 'file').map((f) => [f.name, base[f.name] ?? ''])))
    setMaterials(base.materials?.map(({ category, item, quantity, unit, unit_rate }) => ({ category, item, quantity, unit, unit_rate })) || [{ ...BLANK }])
    setError('')
    setOpen(true)
  }
  const submit = async (event) => {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      const { file, ...rest } = values
      const body = { ...clean(rest), materials }
      const { data } = editing
        ? await api.patch(`designs/${design.id}/`, body)
        : await api.post('designs/', { ...body, request: requestId })
      if (file) {
        const form = new FormData()
        form.append('floor_plan', file)
        await api.post(`designs/${data.id}/upload/`, form)
          .catch((e) => toast(`Design saved, but the file failed: ${errorMessage(e)}`, 'error'))
      }
      setOpen(false)
      toast('Design saved')
      onSaved()
    } catch (e) {
      setError(errorMessage(e))
    } finally {
      setBusy(false)
    }
  }
  return (
    <>
      <button type="button" className={design ? 'btn ghost small' : 'btn'} onClick={start}>
        {!design ? '+ Submit design' : editing ? 'Edit' : 'New version'}
      </button>
      {open && (
        <Modal title={editing ? 'Edit design' : 'Submit design'} onClose={() => setOpen(false)} wide>
          <form className="form" onSubmit={submit}>
            {fields.map((f) => <Field key={f.name} field={f} value={values[f.name]} onChange={(v) => setValues((s) => ({ ...s, [f.name]: v }))} />)}
            <MaterialsEditor rows={materials} setRows={setMaterials} />
            {error && <div className="alert full">{error}</div>}
            <div className="form-actions full"><button type="submit" className="btn" disabled={busy}>Save design</button></div>
          </form>
        </Modal>
      )}
    </>
  )
}

function DesignCard({ design: d, request, reload }) {
  const { user } = useAuth()
  const isBuyer = request ? user.id === request.buyer.id : false
  const mine = user.id === d.architect.id
  return (
    <div className="card pad stack">
      <div className="row between wrap">
        <div>
          <h3>v{d.version} · {d.title}</h3>
          <span className="muted small-text">{d.architect.display_name} · {date(d.created_at)}{!request && ` · ${d.request_title}`}</span>
        </div>
        <Badge value={d.status} label={d.status_display} />
      </div>
      {d.description && <p className="prewrap">{d.description}</p>}
      {d.room_layout && <><h4>Floor plan</h4><p className="prewrap">{d.room_layout}</p></>}
      {d.technical_notes && <><h4>Technical guidance</h4><p className="prewrap">{d.technical_notes}</p></>}
      <p className="small-text">
        {d.built_up_area_sqft && `${d.built_up_area_sqft} sq.ft · `}{d.floors} floor(s) · Design fee {money(d.design_fee)}
        {d.floor_plan && <> · <a href={d.floor_plan} target="_blank" rel="noreferrer">Download floor plan</a></>}
        {d.attachment_url && <> · <a href={d.attachment_url} target="_blank" rel="noreferrer">Drawing link</a></>}
      </p>
      {d.materials.length > 0 && (
        <details>
          <summary>Material estimate — {money(d.estimated_material_cost)}</summary>
          <div className="table-wrap">
            <table>
              <thead><tr><th>Item</th><th>Qty</th><th>Rate</th><th>Amount</th></tr></thead>
              <tbody>{d.materials.map((m) => <tr key={m.id}><td>{m.item}<div className="muted small-text">{m.category_display}</div></td><td>{Number(m.quantity)} {m.unit}</td><td>{money(m.unit_rate)}</td><td>{money(m.amount)}</td></tr>)}</tbody>
            </table>
          </div>
        </details>
      )}
      {d.buyer_feedback && <p className="quote reply"><strong>Buyer:</strong> {d.buyer_feedback}</p>}
      <div className="actions">
        {isBuyer && d.status === 'submitted' && (
          <>
            <ActionButton url={`designs/${d.id}/approve/`} label="Approve design" confirm="Approve this design? Any design fee will be added to your payments." success="Design approved" onDone={reload} />
            <FormButton label="Request changes" className="btn ghost small" fields={[{ name: 'feedback', label: 'What should change?', type: 'textarea', required: true }]}
              onSubmit={async (v) => { await api.post(`designs/${d.id}/request_revision/`, v); reload() }} />
          </>
        )}
        {mine && d.status !== 'superseded' && <DesignForm requestId={d.request} design={d} onSaved={reload} />}
      </div>
    </div>
  )
}

export function DesignsPage() {
  const { rows, loading, error, reload } = useList('designs/')
  return (
    <>
      <PageHeader title="Designs" subtitle="Open a design request to submit a new design." />
      <Loadable loading={loading} error={error} empty={!rows.length} emptyTitle="No designs yet">
        <div className="stack">{rows.map((d) => <DesignCard key={d.id} design={d} reload={reload} />)}</div>
      </Loadable>
    </>
  )
}

// ------------------------------------------------------------------ quotations
function QuoteForm({ requestId, approvedDesign, quote, onSaved }) {
  const fields = [
    { name: 'material_cost', label: 'Material cost (₹)', type: 'number', min: 0, required: true },
    { name: 'labour_cost', label: 'Labour cost (₹)', type: 'number', min: 0, required: true },
    { name: 'other_cost', label: 'Other costs (₹)', type: 'number', min: 0 },
    { name: 'duration_weeks', label: 'Duration (weeks)', type: 'number', min: 1, required: true },
    { name: 'proposed_start_date', label: 'Proposed start', type: 'date' },
    { name: 'valid_until', label: 'Valid until', type: 'date' },
    { name: 'scope', label: 'Scope of work', type: 'textarea', required: true },
    { name: 'payment_terms', label: 'Payment terms', type: 'textarea' },
  ]
  const initial = quote ? Object.fromEntries(fields.map((f) => [f.name, quote[f.name] ?? ''])) : { other_cost: '0' }
  return (
    <FormButton wide label={quote ? 'Edit' : '+ Send quotation'} title="Quotation" className={quote ? 'btn ghost small' : 'btn'}
      fields={fields} initial={initial} success="Quotation saved"
      onSubmit={async (v) => {
        const body = { ...clean(v), design: approvedDesign?.id ?? quote?.design ?? null }
        if (quote) await api.patch(`quotations/${quote.id}/`, body)
        else await api.post('quotations/', { ...body, request: requestId })
        onSaved()
      }} />
  )
}

function QuoteCard({ quote: q, reload, showRequest }) {
  const { user } = useAuth()
  const open = q.status === 'submitted'
  return (
    <div className="card pad stack">
      <div className="row between wrap">
        <div>
          <h3>{showRequest ? <Link to={`/app/requests/${q.request}`}>{q.request_title}</Link> : q.company.display_name}</h3>
          <span className="muted small-text">{q.duration_weeks} weeks · sent {date(q.created_at)}{q.valid_until && ` · valid until ${date(q.valid_until)}`}</span>
        </div>
        <div className="right"><strong className="price">{money(q.total_amount)}</strong><br /><Badge value={q.status} label={q.status_display} /></div>
      </div>
      <p className="small-text">Materials {money(q.material_cost)} · Labour {money(q.labour_cost)} · Other {money(q.other_cost)}</p>
      <p className="prewrap">{q.scope}</p>
      {q.payment_terms && <p className="muted small-text">Terms: {q.payment_terms}</p>}
      {q.response_note && <p className="quote reply">{q.response_note}</p>}
      {user.role === 'buyer' && <Contact person={q.company} />}
      <div className="actions">
        {user.role === 'buyer' && open && (
          <>
            <ActionButton url={`quotations/${q.id}/accept/`} label="Accept quotation" success="Project created" onDone={reload}
              confirm={`Accept ${money(q.total_amount)} from ${q.company.display_name}? This creates the project and declines other quotations.`} />
            <ActionButton url={`quotations/${q.id}/reject/`} label="Decline" className="btn danger small" confirm="Decline this quotation?" onDone={reload} />
          </>
        )}
        {user.id === q.company.id && open && (
          <>
            <QuoteForm requestId={q.request} quote={q} onSaved={reload} />
            <ActionButton url={`quotations/${q.id}/withdraw/`} label="Withdraw" className="btn danger small" confirm="Withdraw this quotation?" onDone={reload} />
          </>
        )}
        {q.project_id && <Link className="btn small" to={`/app/projects/${q.project_id}`}>Open project</Link>}
      </div>
    </div>
  )
}

export function QuotationsPage() {
  const { rows, loading, error, reload } = useList('quotations/')
  return (
    <>
      <PageHeader title="Quotations" subtitle="Send new quotations from a construction request." />
      <Loadable loading={loading} error={error} empty={!rows.length} emptyTitle="No quotations yet">
        <div className="stack">{rows.map((q) => <QuoteCard key={q.id} quote={q} reload={reload} showRequest />)}</div>
      </Loadable>
    </>
  )
}

export function RequestDetailPage() {
  const { id } = useParams()
  const { user } = useAuth()
  const request = useFetch(`construction-requests/${id}/`)
  const designs = useList(`designs/?request=${id}`)
  const canSeeQuotes = ['buyer', 'construction', 'admin'].includes(user.role)
  const quotes = useList(canSeeQuotes ? `quotations/?request=${id}&ordering=total_amount` : null)
  const architects = useList(user.role === 'buyer' ? 'directory/?role=architect' : null)
  const companies = useList(user.role === 'buyer' ? 'directory/?role=construction' : null)

  const reload = () => { request.reload(); designs.reload(); quotes.reload() }
  const r = request.data
  if (!r) return <Loadable loading={request.loading} error={request.error} />

  const isOwner = user.id === r.buyer.id
  const open = !['contracted', 'cancelled'].includes(r.status)
  const invited = user.id === r.architect?.id && r.architect_status === 'invited'
  const accepted = user.id === r.architect?.id && r.architect_status === 'accepted'
  const approved = designs.rows.find((d) => d.status === 'approved')
  const hasOpenQuote = quotes.rows.some((q) => q.company.id === user.id && q.status === 'submitted')
  const invitable = companies.rows.filter((c) => !r.companies.some((x) => x.id === c.id))

  const steps = [
    ['Request submitted', true],
    ['Design approved', !!approved],
    ['Quotation received', r.quotation_count > 0 || r.status === 'contracted'],
    ['Contract & build', r.status === 'contracted'],
  ]

  return (
    <>
      <PageHeader title={r.title} subtitle={`${r.city}${r.address ? ` · ${r.address}` : ''} · ${date(r.created_at)}`}>
        <Badge value={r.status} label={r.status_display} />
        {r.project_id && <Link className="btn" to={`/app/projects/${r.project_id}`}>Open project</Link>}
        {isOwner && open && <ActionButton url={`construction-requests/${r.id}/cancel/`} label="Cancel request" className="btn danger" confirm="Cancel this construction request?" onDone={reload} />}
      </PageHeader>

      <ol className="steps">{steps.map(([label, done]) => <li key={label} className={done ? 'done' : ''}>{label}</li>)}</ol>

      {invited && (
        <div className="notice row between wrap">
          <span>{r.buyer.display_name} invited you to design this home.</span>
          <span className="actions">
            <ActionButton url={`construction-requests/${r.id}/respond_architect/`} body={{ accept: true }} label="Accept" onDone={reload} />
            <ActionButton url={`construction-requests/${r.id}/respond_architect/`} body={{ accept: false }} label="Decline" className="btn danger small" confirm="Decline this invitation?" onDone={() => window.location.assign('/app/requests')} />
          </span>
        </div>
      )}

      <div className="split">
        <div className="stack">
          <div className="card pad">
            <h2>Requirements</h2>
            <p className="prewrap">{r.requirements}</p>
            <dl className="facts">
              {[['Budget', `${shortMoney(r.budget_min)} – ${shortMoney(r.budget_max)}`], ['Plot', `${r.plot_area_sqft} sq.ft`], ['Built-up', r.built_up_area_sqft ? `${r.built_up_area_sqft} sq.ft` : '—'], ['Floors', r.floors], ['Bedrooms', r.bedrooms], ['Bathrooms', r.bathrooms], ['Style', r.style_display], ['Start', date(r.preferred_start_date)]].map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}
            </dl>
            {r.plot && <p>Plot: <Link to={`/app/properties/${r.plot}`}>{r.plot_title}</Link></p>}
            {r.needs_plot && !r.plot && <p className="muted">Buyer still needs a plot. <Link to="/app/properties?property_type=plot">Browse plots</Link></p>}
          </div>

          <div className="row between"><h2>Designs</h2>{accepted && open && <DesignForm requestId={r.id} onSaved={reload} />}</div>
          <Loadable loading={designs.loading} error={designs.error} empty={!designs.rows.length} emptyTitle="No design yet"
            emptyHint={user.role === 'construction' ? 'Approved designs appear here. You can quote from the requirements meanwhile.' : 'The architect’s design will appear here.'}>
            {designs.rows.map((d) => <DesignCard key={d.id} design={d} request={r} reload={reload} />)}
          </Loadable>

          {canSeeQuotes && (
            <>
              <div className="row between">
                <h2>Quotations</h2>
                {user.role === 'construction' && open && !hasOpenQuote && <QuoteForm requestId={r.id} approvedDesign={approved} onSaved={reload} />}
              </div>
              <Loadable loading={quotes.loading} error={quotes.error} empty={!quotes.rows.length} emptyTitle="No quotations yet">
                {quotes.rows.map((q) => <QuoteCard key={q.id} quote={q} reload={reload} />)}
              </Loadable>
            </>
          )}
        </div>

        <aside className="stack">
          <div className="card pad stack">
            <h3>People</h3>
            <Contact person={r.buyer} role="Buyer" subject={r.title} />
            {r.architect && <><Contact person={r.architect} role={`Architect · ${r.architect_status_display}`} subject={r.title} /></>}
            {r.companies.map((c) => <Contact key={c.id} person={c} role="Construction company" subject={r.title} />)}
          </div>
          {isOwner && open && (
            <div className="card pad stack">
              <h3>Invite professionals</h3>
              {r.architect_status !== 'accepted' && (
                <FormButton label={r.architect ? 'Change architect' : 'Invite architect'} className="btn ghost block" success="Invitation sent"
                  fields={[{ name: 'architect_id', label: 'Architect', type: 'select', required: true, full: true, options: toOptions(architects.rows) }]}
                  onSubmit={async (v) => { await api.post(`construction-requests/${r.id}/invite_architect/`, v); reload() }} />
              )}
              <FormButton label="Send to more builders" className="btn ghost block" success="Request sent"
                fields={[{ name: 'company_ids', label: 'Construction companies', type: 'checklist', options: toOptions(invitable) }]}
                onSubmit={async (v) => { await api.post(`construction-requests/${r.id}/invite_companies/`, v); reload() }} />
            </div>
          )}
        </aside>
      </div>
    </>
  )
}

// ------------------------------------------------------------------ projects
export function ProjectsPage() {
  const { user } = useAuth()
  const { rows, loading, error } = useList('projects/')
  return (
    <>
      <PageHeader title="Projects" subtitle="A project starts when a buyer accepts a quotation." />
      <Loadable loading={loading} error={error} empty={!rows.length} emptyTitle="No projects yet">
        <div className="grid two">
          {rows.map((p) => (
            <Link to={`/app/projects/${p.id}`} className="card pad stack linkcard" key={p.id}>
              <div className="row between"><h3>{p.name}</h3><Badge value={p.status} label={p.status_display} /></div>
              <p className="muted small-text">{p.city} · {user.role === 'buyer' ? p.company.display_name : p.buyer.display_name}</p>
              <div className="row between small-text"><span>{p.stage_display}</span><strong>{p.progress_percent}%</strong></div>
              <Progress value={p.progress_percent} />
              {p.budget && <p className="small-text">Contract {money(p.budget)}{p.total_expenses !== null && ` · Spent ${money(p.total_expenses)}`}</p>}
            </Link>
          ))}
        </div>
      </Loadable>
    </>
  )
}

export function ExpenseButton({ projects, expense, onSaved }) {
  const fields = [
    ...(projects ? [{ name: 'project', label: 'Project', type: 'select', required: true, full: true, options: projects.map((p) => ({ value: String(p.id), label: p.name })) }] : []),
    { name: 'category', label: 'Category', type: 'select', required: true, options: options(EXPENSE_CATEGORIES) },
    { name: 'amount', label: 'Amount (₹)', type: 'number', min: '0.01', step: '0.01', required: true },
    { name: 'date', label: 'Date', type: 'date', required: true },
    { name: 'vendor', label: 'Vendor' },
    { name: 'description', label: 'Description', required: true, full: true },
  ]
  const today = new Date().toLocaleDateString('en-CA')
  const initial = expense ? Object.fromEntries(fields.map((f) => [f.name, String(expense[f.name] ?? '')])) : { date: today, project: projects?.length === 1 ? String(projects[0].id) : '' }
  return (
    <FormButton label={expense ? 'Edit' : '+ Add expense'} title="Project expense" className={expense ? 'btn ghost small' : 'btn'}
      fields={fields} initial={initial} success="Expense saved"
      onSubmit={async (v) => {
        if (expense) await api.patch(`expenses/${expense.id}/`, v)
        else await api.post('expenses/', v)
        onSaved()
      }} />
  )
}

function ExpenseTable({ rows, reload, showProject, editable }) {
  return (
    <div className="card table-wrap">
      <table>
        <thead><tr><th>Date</th>{showProject && <th>Project</th>}<th>Category</th><th>Description</th><th>Amount</th>{editable && <th />}</tr></thead>
        <tbody>
          {rows.map((e) => (
            <tr key={e.id}>
              <td>{date(e.date)}</td>{showProject && <td>{e.project_name}</td>}<td>{e.category_display}</td>
              <td>{e.description}{e.vendor && <div className="muted small-text">{e.vendor}</div>}</td><td><strong>{money(e.amount)}</strong></td>
              {editable && (
                <td className="nowrap">
                  <ExpenseButton expense={e} onSaved={reload} />{' '}
                  <ActionButton url={`expenses/${e.id}/`} method="delete" label="Delete" className="btn danger small" confirm="Delete this expense?" onDone={reload} />
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export function ExpensesPage() {
  const { user } = useAuth()
  const [project, setProject] = useState('')
  const projects = useList('projects/')
  const expenses = useList(`expenses/${project ? `?project=${project}` : ''}`)
  const summary = useFetch(`expenses/summary/${project ? `?project=${project}` : ''}`)
  const editable = user.role === 'construction'
  const reload = () => { expenses.reload(); summary.reload() }
  const total = Number(summary.data?.total || 0)
  return (
    <>
      <PageHeader title="Expenses" subtitle="Internal cost records — buyers do not see these.">
        <select aria-label="Project" value={project} onChange={(e) => setProject(e.target.value)}>
          <option value="">All projects</option>
          {projects.rows.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
        </select>
        {editable && projects.rows.length > 0 && <ExpenseButton projects={projects.rows} onSaved={reload} />}
      </PageHeader>
      {total > 0 && (
        <div className="card pad stack">
          <h3>Total spent: {money(total)}</h3>
          {summary.data.by_category.map((c) => (
            <div key={c.category} className="bar-row"><span>{c.label}</span><Progress value={(c.total / total) * 100} /><strong>{money(c.total)}</strong></div>
          ))}
        </div>
      )}
      <Loadable loading={expenses.loading} error={expenses.error} empty={!expenses.rows.length} emptyTitle="No expenses recorded">
        <ExpenseTable rows={expenses.rows} reload={reload} showProject editable={editable} />
      </Loadable>
    </>
  )
}

export function ProjectDetailPage() {
  const { id } = useParams()
  const { user } = useAuth()
  const project = useFetch(`projects/${id}/`)
  const updates = useFetch(`projects/${id}/updates/`)
  const p = project.data
  const isCompany = !!p && user.id === p.company.id
  const seesCosts = isCompany || user.role === 'admin'
  const seesMoney = !!p?.budget && canOpen(user, 'payments')
  const expenses = useList(seesCosts ? `expenses/?project=${id}` : null)
  const payments = useList(seesMoney ? `payments/?project=${id}` : null)
  const reload = () => { project.reload(); updates.reload(); expenses.reload(); payments.reload() }

  if (!p) return <Loadable loading={project.loading} error={project.error} />

  const closed = ['completed', 'cancelled'].includes(p.status)
  const canPost = !closed && (isCompany || user.id === p.architect?.id)
  const moves = { planning: ['in_progress', 'on_hold', 'cancelled'], in_progress: ['on_hold', 'completed', 'cancelled'], on_hold: ['in_progress', 'cancelled'] }[p.status] || []
  const moveLabel = { in_progress: p.status === 'on_hold' ? 'Resume' : 'Start work', on_hold: 'Put on hold', completed: 'Mark completed', cancelled: 'Cancel project' }

  return (
    <>
      <PageHeader title={p.name} subtitle={`${p.city} · ${p.start_date ? `Start ${date(p.start_date)}` : 'Start date not set'} · Due ${date(p.expected_end_date)}`}>
        <Badge value={p.status} label={p.status_display} />
        {isCompany && moves.map((s) => (
          <ActionButton key={s} url={`projects/${p.id}/`} method="patch" body={{ status: s }} label={moveLabel[s]}
            className={s === 'cancelled' ? 'btn danger' : 'btn ghost'} confirm={`${moveLabel[s]} — are you sure?`} onDone={reload} />
        ))}
        {isCompany && !closed && (
          <FormButton label="Edit dates" className="btn ghost" initial={{ start_date: p.start_date || '', expected_end_date: p.expected_end_date || '' }}
            fields={[{ name: 'start_date', label: 'Start date', type: 'date' }, { name: 'expected_end_date', label: 'Expected completion', type: 'date' }]}
            onSubmit={async (v) => { await api.patch(`projects/${p.id}/`, { start_date: v.start_date || null, expected_end_date: v.expected_end_date || null }); reload() }} />
        )}
      </PageHeader>

      <div className="card pad stack">
        <div className="row between"><strong>{p.stage_display}</strong><strong>{p.progress_percent}% complete</strong></div>
        <Progress value={p.progress_percent} />
        <ol className="steps small-text">
          {Object.entries(STAGES).map(([key, label], i) => <li key={key} className={p.status === 'completed' || i < Object.keys(STAGES).indexOf(p.stage) ? 'done' : key === p.stage ? 'current' : ''}>{label}</li>)}
        </ol>
      </div>

      {seesMoney && (
        <div className="grid four">
          <div className="card pad stat"><span>Contract value</span><strong>{money(p.budget)}</strong></div>
          <div className="card pad stat"><span>Paid (confirmed)</span><strong>{money(p.payments.paid)}</strong></div>
          {seesCosts && <div className="card pad stat"><span>Spent</span><strong>{money(p.total_expenses)}</strong></div>}
          {seesCosts && <div className="card pad stat"><span>Budget remaining</span><strong className={Number(p.remaining_budget) < 0 ? 'negative' : ''}>{money(p.remaining_budget)}</strong></div>}
          {!seesCosts && <div className="card pad stat"><span>Balance to pay</span><strong>{money(p.budget - p.payments.paid)}</strong></div>}
        </div>
      )}

      <div className="split">
        <div className="stack">
          <div className="row between">
            <h2>Progress updates</h2>
            {canPost && (
              <FormButton label={isCompany ? '+ Post update' : '+ Add technical note'} success="Update posted"
                initial={{ stage: p.stage, progress_percent: String(p.progress_percent) }}
                fields={[
                  ...(isCompany ? [{ name: 'stage', label: 'Stage', type: 'select', required: true, options: options(STAGES) }, { name: 'progress_percent', label: 'Completion %', type: 'number', min: 0, max: 100, required: true }] : []),
                  { name: 'note', label: 'Note', type: 'textarea', required: true },
                  { name: 'photo', label: 'Photo (optional)', type: 'file', accept: 'image/*', full: true },
                ]}
                onSubmit={async (v) => {
                  const body = new FormData()
                  const keys = isCompany ? ['stage', 'progress_percent', 'note', 'photo'] : ['note', 'photo']
                  keys.forEach((k) => v[k] !== undefined && v[k] !== '' && body.append(k, v[k]))
                  await api.post(`projects/${p.id}/updates/`, body)
                  reload()
                }} />
            )}
          </div>
          <Loadable loading={updates.loading} error={updates.error} empty={!updates.data?.length} emptyTitle="No updates yet">
            <div className="timeline">
              {updates.data?.map((u) => (
                <div className="card pad" key={u.id}>
                  <div className="row between small-text muted"><span>{u.author.display_name} · {dateTime(u.created_at)}</span><span>{u.stage_display} · {u.progress_percent}%</span></div>
                  <p className="prewrap">{u.note}</p>
                  {u.photo && <img className="update-photo" src={u.photo} alt="Site progress" />}
                </div>
              ))}
            </div>
          </Loadable>

          {seesMoney && (
            <>
              <div className="row between">
                <h2>Payments</h2>
                {(isCompany || user.id === p.buyer.id) && p.status !== 'cancelled' && (
                  <FormButton label={isCompany ? '+ Request payment' : '+ Record payment'} className="btn ghost" success="Payment saved"
                    fields={[
                      { name: 'title', label: 'Description', required: true, full: true },
                      { name: 'amount', label: 'Amount (₹)', type: 'number', min: 1, required: true },
                      ...(isCompany ? [{ name: 'due_date', label: 'Due date', type: 'date' }]
                        : [{ name: 'method', label: 'Paid by', type: 'select', required: true, options: options(PAYMENT_METHODS) }, { name: 'reference', label: 'Reference' }]),
                    ]}
                    onSubmit={async (v) => { await api.post('payments/', { ...clean(v), project: p.id }); reload() }} />
                )}
              </div>
              <Loadable loading={payments.loading} error={payments.error} empty={!payments.rows.length} emptyTitle="No payments yet">
                <div className="card table-wrap">
                  <table>
                    <thead><tr><th>Description</th><th>Amount</th><th>Status</th></tr></thead>
                    <tbody>{payments.rows.map((x) => <tr key={x.id}><td>{x.title}</td><td>{money(x.amount)}</td><td><Badge value={x.status} label={x.status_display} /></td></tr>)}</tbody>
                  </table>
                </div>
                <Link to="/app/payments">Pay or confirm in Payments →</Link>
              </Loadable>
            </>
          )}

          {seesCosts && (
            <>
              <div className="row between"><h2>Expenses</h2>{isCompany && p.status !== 'cancelled' && <ExpenseButton projects={[p]} onSaved={reload} />}</div>
              <Loadable loading={expenses.loading} error={expenses.error} empty={!expenses.rows.length} emptyTitle="No expenses recorded">
                <ExpenseTable rows={expenses.rows} reload={reload} editable={isCompany} />
              </Loadable>
            </>
          )}
        </div>

        <aside className="stack">
          <div className="card pad stack">
            <h3>Project team</h3>
            <Contact person={p.buyer} role="Buyer" subject={p.name} />
            <Contact person={p.company} role="Construction company" subject={p.name} />
            {p.architect && <Contact person={p.architect} role="Architect" subject={p.name} />}
            {p.request && <Link to={`/app/requests/${p.request}`}>View request & designs →</Link>}
          </div>
        </aside>
      </div>
    </>
  )
}
