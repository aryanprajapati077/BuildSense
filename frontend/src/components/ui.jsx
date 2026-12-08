import { useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import { motion, useDragControls, useReducedMotion } from 'motion/react'
import { Link, useNavigate } from 'react-router-dom'
import api, { errorMessage } from '../lib/api'
import { useAuth, useToast } from '../context/auth'
import { canMessage, shortMoney } from '../lib/format'
import Icon from './Icon'
import { canOpen } from '../lib/access'

const TONES = {
  green: ['approved', 'accepted', 'confirmed', 'completed', 'verified', 'design_approved', 'contracted', 'paid_out'],
  amber: ['pending', 'requested', 'submitted', 'invited', 'new', 'quoted', 'under_offer', 'paid', 'planning', 'on_hold', 'revision_requested'],
  blue: ['in_progress', 'in_design', 'contacted', 'visit_scheduled', 'negotiating', 'open'],
  red: ['rejected', 'cancelled', 'declined', 'withdrawn'],
}

export function Badge({ value, label }) {
  const tone = Object.keys(TONES).find((t) => TONES[t].includes(value)) || 'grey'
  return <span className={`badge ${tone}`}>{label || String(value).replaceAll('_', ' ')}</span>
}

export function PageHeader({ title, subtitle, children }) {
  return (
    <div className="page-header">
      <div>
        <h1>{title}</h1>
        {subtitle && <p className="muted">{subtitle}</p>}
      </div>
      <div className="actions">{children}</div>
    </div>
  )
}

export function Empty({ title, hint, children }) {
  return (
    <div className="empty">
      <strong>{title}</strong>
      {hint && <p className="muted">{hint}</p>}
      {children}
    </div>
  )
}

/** Handles loading / error / empty so pages only render real data. */
export function Loadable({ loading, error, empty, emptyTitle = 'Nothing here yet', emptyHint, children }) {
  if (loading) return <div className="spinner" aria-label="Loading" />
  if (error) return <div className="alert">{error}</div>
  if (empty) return <Empty title={emptyTitle} hint={emptyHint} />
  return children
}

export function Progress({ value, tone }) {
  const width = Math.min(Math.max(Number(value) || 0, 0), 100)
  return (
    <div className="progress" role="progressbar" aria-valuenow={Math.round(width)} aria-valuemin="0" aria-valuemax="100">
      <div className={tone || ''} style={{ width: `${width}%` }} />
    </div>
  )
}

/**
 * Dialog on desktop, draggable bottom sheet on phones. Critically damped spring in and out
 * along the same path; a flick on the handle is projected forward to decide dismiss vs. return.
 */
export function Modal({ title, onClose, children, wide }) {
  const [closing, setClosing] = useState(false)
  const reduced = useReducedMotion()
  const drag = useDragControls()
  const sheet = window.matchMedia('(max-width: 600px)').matches
  const close = () => setClosing(true)
  const hidden = reduced ? { opacity: 0 } : sheet ? { y: '100%' } : { opacity: 0, scale: 0.96, y: 12 }
  const shown = reduced ? { opacity: 1 } : sheet ? { y: 0 } : { opacity: 1, scale: 1, y: 0 }

  useEffect(() => {
    const key = (e) => e.key === 'Escape' && setClosing(true)
    window.addEventListener('keydown', key)
    document.body.style.overflow = 'hidden'
    return () => { window.removeEventListener('keydown', key); document.body.style.overflow = '' }
  }, [])

  return createPortal(
    <motion.div className="modal-backdrop" initial={{ opacity: 0 }} animate={{ opacity: closing ? 0 : 1 }} transition={{ duration: 0.2 }}
      onPointerDown={(e) => e.target === e.currentTarget && close()}>
      <motion.div className={`modal ${wide ? 'wide' : ''}`} role="dialog" aria-modal="true" aria-label={title}
        initial={hidden} animate={closing ? hidden : shown} transition={{ type: 'spring', bounce: 0, duration: 0.35 }}
        onAnimationComplete={() => closing && onClose()}
        drag={sheet && !reduced ? 'y' : false} dragControls={drag} dragListener={false}
        dragConstraints={{ top: 0, bottom: 0 }} dragElastic={{ top: 0.05, bottom: 1 }}
        onDragEnd={(_, info) => info.offset.y + info.velocity.y * 0.5 > 220 && close()}>
        <div className="modal-head" onPointerDown={(e) => sheet && drag.start(e)}>
          <h2>{title}</h2>
          <button type="button" className="icon-btn" onClick={close} onPointerDown={(e) => e.stopPropagation()} aria-label="Close"><Icon name="close" size={18} /></button>
        </div>
        <div className="modal-body">{children}</div>
      </motion.div>
    </motion.div>,
    document.body,
  )
}

export function Field({ field, value, onChange }) {
  const { name, label, type = 'text', options = [], hint, full, ...rest } = field
  const id = `f-${name}`
  const wide = full || type === 'textarea' || type === 'checklist'
  let control

  if (type === 'textarea') {
    control = <textarea id={id} rows="4" value={value ?? ''} onChange={(e) => onChange(e.target.value)} {...rest} />
  } else if (type === 'select') {
    control = (
      <select id={id} value={value ?? ''} onChange={(e) => onChange(e.target.value)} {...rest}>
        <option value="">Select…</option>
        {options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
      </select>
    )
  } else if (type === 'checkbox') {
    return (
      <label className={`check ${wide ? 'full' : ''}`}>
        <input type="checkbox" checked={!!value} onChange={(e) => onChange(e.target.checked)} /> {label}
      </label>
    )
  } else if (type === 'checklist') {
    const selected = value || []
    control = (
      <div className="checklist">
        {options.length === 0 && <span className="muted">No verified options yet.</span>}
        {options.map((o) => (
          <label key={o.value} className="check">
            <input type="checkbox" checked={selected.includes(o.value)}
              onChange={(e) => onChange(e.target.checked ? [...selected, o.value] : selected.filter((v) => v !== o.value))} />
            {o.label}
          </label>
        ))}
      </div>
    )
  } else if (type === 'file') {
    control = <input id={id} type="file" onChange={(e) => onChange(rest.multiple ? [...e.target.files] : e.target.files[0])} {...rest} />
  } else {
    control = <input id={id} type={type} value={value ?? ''} onChange={(e) => onChange(e.target.value)} {...rest} />
  }

  return (
    <div className={`field ${wide ? 'full' : ''}`}>
      <label htmlFor={id}>{label}{field.required && <span className="req"> *</span>}</label>
      {control}
      {hint && <small className="muted">{hint}</small>}
    </div>
  )
}

/** Drop empty strings so optional dates / numbers are simply omitted. */
export const clean = (values) => Object.fromEntries(Object.entries(values).filter(([, v]) => v !== '' && v !== undefined))

export function Form({ fields, initial = {}, onSubmit, submitLabel = 'Save', onCancel }) {
  const [values, setValues] = useState(initial)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const submit = async (event) => {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      await onSubmit(values)
    } catch (e) {
      setError(errorMessage(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <form onSubmit={submit} className="form">
      {fields.map((f) => f.section
        ? <h3 key={f.section} className="full">{f.section}</h3>
        : <Field key={f.name} field={f} value={values[f.name]} onChange={(v) => setValues((s) => ({ ...s, [f.name]: v }))} />)}
      {error && <div className="alert full">{error}</div>}
      <div className="form-actions full">
        {onCancel && <button type="button" className="btn ghost" onClick={onCancel}>Cancel</button>}
        <button type="submit" className="btn" disabled={busy}>{busy ? 'Please wait…' : submitLabel}</button>
      </div>
    </form>
  )
}

/** A button that opens a form in a modal. */
export function FormButton({ label, title, className = 'btn', wide, onSubmit, success, ...form }) {
  const [open, setOpen] = useState(false)
  const toast = useToast()
  return (
    <>
      <button type="button" className={className} onClick={() => setOpen(true)}>{label}</button>
      {open && (
        <Modal title={title || label} onClose={() => setOpen(false)} wide={wide}>
          <Form {...form} onCancel={() => setOpen(false)} onSubmit={async (values) => {
            await onSubmit(values)
            setOpen(false)
            if (success) toast(success)
          }} />
        </Modal>
      )}
    </>
  )
}

/** One-click API action with optional confirmation. */
export function ActionButton({ url, body, method = 'post', label, className = 'btn small', confirm, success, onDone }) {
  const [busy, setBusy] = useState(false)
  const toast = useToast()
  const run = async () => {
    if (confirm && !window.confirm(confirm)) return
    setBusy(true)
    try {
      const response = await api.request({ url, method, data: body })
      if (success) toast(success)
      onDone?.(response.data)
    } catch (e) {
      toast(errorMessage(e), 'error')
    } finally {
      setBusy(false)
    }
  }
  return <button type="button" className={className} disabled={busy} onClick={run}>{label}</button>
}

export function MessageButton({ to, subject, property, className = 'btn ghost small', label = 'Message' }) {
  const { user } = useAuth()
  const navigate = useNavigate()
  if (!canMessage(user, to) || !canOpen(user, 'messages')) return null
  return (
    <FormButton label={label} title={`Message ${to.display_name}`} className={className} submitLabel="Send"
      initial={{ subject: subject || '' }}
      fields={[
        { name: 'subject', label: 'Subject', required: true, full: true, maxLength: 200 },
        { name: 'body', label: 'Message', type: 'textarea', required: true },
      ]}
      onSubmit={async (values) => {
        const { data } = await api.post('threads/', { ...values, recipient_id: to.id, property })
        navigate(`/app/messages/${data.id}`)
      }} />
  )
}

export function Contact({ person, role, subject }) {
  if (!person) return null
  return (
    <div className="contact">
      <div className="avatar">{person.display_name?.[0]?.toUpperCase()}</div>
      <div className="grow">
        <strong>{person.display_name}</strong> {person.is_verified && <span className="verified" title="Verified">✓</span>}
        <div className="muted small-text">{role || person.role_display}{person.phone ? ` · ${person.phone}` : ''}</div>
      </div>
      <MessageButton to={person} subject={subject} />
    </div>
  )
}

export function PropertyImage({ property, tall, src }) {
  const image = src || property.image
  return (
    <div className={`property-image ${tall ? 'tall' : ''}`}>
      {image
        ? <img src={image} alt={property.title} loading="lazy" />
        : <div className="no-photo"><Icon name="photo" size={tall ? 40 : 28} /><span>No photos yet</span></div>}
    </div>
  )
}

export function PropertyCard({ property, to, footer }) {
  return (
    <article className="card property-card">
      <Link to={to || `/properties/${property.id}`}>
        <PropertyImage property={property} />
      </Link>
      <div className="property-body">
        <div className="row between">
          <strong className="price">{shortMoney(property.price)}</strong>
          <Badge value={property.status} label={property.status_display} />
        </div>
        <h3><Link to={to || `/properties/${property.id}`}>{property.title}</Link></h3>
        <p className="muted small-text">{[property.locality, property.city].filter(Boolean).join(', ')}</p>
        <p className="specs">
          <span>{property.type_display}</span>
          {property.bedrooms > 0 && <span>{property.bedrooms} BHK</span>}
          <span>{property.area_sqft.toLocaleString('en-IN')} sq.ft</span>
        </p>
        {footer}
      </div>
    </article>
  )
}
