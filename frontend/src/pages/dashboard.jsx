import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { Form, FormButton, Loadable, PageHeader } from '../components/ui'
import { useAuth, useToast } from '../context/auth'
import api, { errorMessage } from '../lib/api'
import { dateTime, money, ROLES } from '../lib/format'
import { useFetch, useList } from '../lib/hooks'
import AdminDashboard from './adminDashboard'
import { canOpen } from '../lib/access'

const NEXT = {
  buyer: [['/app/properties', 'Browse properties'], ['/app/requests', 'Request construction']],
  seller: [['/app/listings', 'Add a property'], ['/app/enquiries', 'Answer enquiries']],
  broker: [['/app/listings', 'Manage listings'], ['/app/visits', 'Arrange site visits']],
  construction: [['/app/requests', 'Review requests'], ['/app/projects', 'Update projects']],
  architect: [['/app/requests', 'View invitations'], ['/app/designs', 'My designs']],
}

const BANNER = { buyer: 'living', seller: 'villa', broker: 'keys', construction: 'construction', architect: 'design' }

export function DashboardPage() {
  const { user } = useAuth()
  if (user.role !== 'admin') return <RoleDashboard />
  if (canOpen(user, 'overview')) return <AdminDashboard user={user} />
  return (
    <>
      <PageHeader title={`Welcome, ${user.first_name || user.display_name}`} subtitle="Use the menu to open the pages you have been given access to." />
      <div className="notice">Need another page? Ask a super admin to update your permissions.</div>
    </>
  )
}

function RoleDashboard() {
  const { user } = useAuth()
  const { data, loading, error } = useFetch('dashboard/')
  const recent = useList('notifications/?page_size=6')
  return (
    <>
      <section className="banner" style={{ backgroundImage: `url(/photos/${BANNER[user.role]}.jpg)` }}>
        <div>
          <p>{ROLES[user.role]}</p>
          <h1>Welcome, {user.first_name || user.display_name}</h1>
          <div className="actions">
            {NEXT[user.role].map(([to, label], i) => <Link key={to} to={to} className={i ? 'btn frost' : 'btn light'}>{label}</Link>)}
          </div>
        </div>
      </section>
      <Loadable loading={loading} error={error}>
        <div className="grid four">
          {data?.stats.map((s) => (
            <Link to={s.link} className="card pad stat linkcard" key={s.key}>
              <span>{s.label}</span><strong>{s.money ? money(s.value) : s.value}</strong>
            </Link>
          ))}
        </div>
        <div>
          <div className="card pad">
            <div className="row between"><h3>Recent notifications</h3><Link to="/app/notifications">All →</Link></div>
            {recent.rows.length === 0 && <p className="muted">You are all caught up.</p>}
            {recent.rows.slice(0, 6).map((n) => (
              <Link key={n.id} to={n.link || '/app/notifications'} className="list-item">
                <strong>{n.title}</strong><span className="muted small-text">{n.message}</span><small>{dateTime(n.created_at)}</small>
              </Link>
            ))}
          </div>
        </div>
      </Loadable>
    </>
  )
}

export function NotificationsPage() {
  const { rows, loading, error, reload } = useList('notifications/')
  const navigate = useNavigate()
  const changed = () => window.dispatchEvent(new Event('notifications-changed'))
  const open = async (n) => {
    if (!n.is_read) await api.patch(`notifications/${n.id}/`, { is_read: true }).catch(() => {})
    changed()
    if (n.link) navigate(n.link)
    else reload()
  }
  return (
    <>
      <PageHeader title="Notifications">
        <button type="button" className="btn ghost" onClick={async () => { await api.post('notifications/mark_all_read/'); changed(); reload() }}>Mark all read</button>
      </PageHeader>
      <Loadable loading={loading} error={error} empty={!rows.length} emptyTitle="No notifications">
        <div className="card">
          {rows.map((n) => (
            <button type="button" key={n.id} className={`list-item pad ${n.is_read ? '' : 'unread'}`} onClick={() => open(n)}>
              <strong>{n.title}</strong><span className="muted">{n.message}</span><small>{dateTime(n.created_at)}</small>
            </button>
          ))}
        </div>
      </Loadable>
    </>
  )
}

function Conversation({ id, onRead }) {
  const { user } = useAuth()
  const toast = useToast()
  const [messages, setMessages] = useState(null)
  const [body, setBody] = useState('')
  const end = useRef(null)

  useEffect(() => {
    let alive = true
    const load = () => api.get(`threads/${id}/messages/`).then((r) => alive && setMessages(r.data)).catch((e) => alive && toast(errorMessage(e), 'error'))
    load().then(onRead)
    const timer = setInterval(load, 8000)
    return () => { alive = false; clearInterval(timer) }
  }, [id, toast, onRead])

  useEffect(() => { end.current?.scrollIntoView({ block: 'nearest' }) }, [messages?.length])

  const send = async (event) => {
    event.preventDefault()
    if (!body.trim()) return
    try {
      const { data } = await api.post(`threads/${id}/messages/`, { body })
      setMessages((list) => [...(list || []), data])
      setBody('')
    } catch (e) {
      toast(errorMessage(e), 'error')
    }
  }

  return (
    <div className="card conversation">
      <div className="bubbles">
        {!messages && <div className="spinner" />}
        {messages?.map((m) => (
          <div key={m.id} className={`bubble ${m.sender.id === user.id ? 'mine' : ''}`}>
            <small>{m.sender.display_name} · {dateTime(m.created_at)}</small>
            <p className="prewrap">{m.body}</p>
          </div>
        ))}
        <div ref={end} />
      </div>
      <form className="composer" onSubmit={send}>
        <input aria-label="Message" placeholder="Write a message…" value={body} onChange={(e) => setBody(e.target.value)} />
        <button type="submit" className="btn">Send</button>
      </form>
    </div>
  )
}

export function MessagesPage() {
  const { id } = useParams()
  const { user } = useAuth()
  const { rows, loading, error, reload } = useList('threads/')
  return (
    <>
      <PageHeader title="Messages" subtitle="Start a conversation from a property, professional, request or project." />
      <Loadable loading={loading} error={error} empty={!rows.length && !id} emptyTitle="No conversations yet">
        <div className="messages">
          <div className="card threads">
            {rows.map((t) => (
              <Link key={t.id} to={`/app/messages/${t.id}`} className={`list-item pad ${String(t.id) === id ? 'active' : ''}`}>
                <strong>{t.subject} {t.unread_count > 0 && String(t.id) !== id && <span className="count">{t.unread_count}</span>}</strong>
                <span className="muted small-text">{t.participants.filter((p) => p.id !== user.id).map((p) => p.display_name).join(', ')}</span>
                <small className="ellipsis">{t.last_message?.body}</small>
              </Link>
            ))}
          </div>
          {id ? <Conversation key={id} id={id} onRead={reload} /> : <div className="empty">Select a conversation</div>}
        </div>
      </Loadable>
    </>
  )
}

export function ProfilePage() {
  const { user, setUser, changePassword } = useAuth()
  const toast = useToast()
  const pro = ['broker', 'architect', 'construction'].includes(user.role)
  const fields = [
    { name: 'first_name', label: 'First name', required: true },
    { name: 'last_name', label: 'Last name' },
    { name: 'phone', label: 'Phone' },
    { name: 'city', label: 'City' },
    { name: 'state', label: 'State' },
    ...(pro ? [
      { name: 'company_name', label: 'Company / firm' },
      { name: 'license_number', label: 'Licence / registration no.' },
      { name: 'specialization', label: 'Specialisation' },
      { name: 'years_experience', label: 'Years of experience', type: 'number', min: 0 },
      { name: 'website', label: 'Website', type: 'url' },
    ] : []),
    { name: 'bio', label: 'About', type: 'textarea' },
  ]
  return (
    <>
      <PageHeader title="Profile" subtitle={`${user.email} · ${ROLES[user.role]} · ${user.is_verified ? 'Verified ✓' : 'Not verified'}`}>
        <FormButton label="Change password" className="btn ghost" success="Password changed"
          fields={[
            { name: 'current_password', label: 'Current password', type: 'password', required: true, full: true },
            { name: 'new_password', label: 'New password', type: 'password', required: true, minLength: 8, full: true },
          ]}
          onSubmit={changePassword} />
      </PageHeader>
      <div className="card pad">
        <Form fields={fields} initial={Object.fromEntries(fields.map((f) => [f.name, user[f.name] ?? '']))}
          onSubmit={async (values) => {
            // Blank text fields are valid (clears them); a blank number is not.
            const body = { ...values }
            if (pro && body.years_experience === '') body.years_experience = 0
            if (!pro) delete body.years_experience
            const { data } = await api.patch('auth/me/', body)
            setUser(data)
            toast('Profile saved')
          }} />
      </div>
    </>
  )
}
