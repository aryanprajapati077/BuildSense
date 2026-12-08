import { Fragment, useEffect, useRef, useState } from 'react'
import { Link, Navigate, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/auth'
import { canOpen, pageFor } from '../lib/access'
import { stackTables } from '../lib/stackTables'
import api from '../lib/api'
import { ROLES } from '../lib/format'
import Icon from './Icon'
import Logo from './Logo'
import { Form } from './ui'

const Brand = () => <Link to="/" className="brand"><Logo /></Link>

export function PublicLayout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  return (
    <>
      <header className="topbar">
        <Brand />
        <nav>
          <NavLink to="/properties">Properties</NavLink>
          <NavLink to="/providers">Professionals</NavLink>
          <NavLink to="/tools">Calculators</NavLink>
        </nav>
        <div className="actions">
          {user ? (
            <>
              <Link to="/app/dashboard" className="btn small">Dashboard</Link>
              <button type="button" className="btn ghost small" onClick={async () => { await logout(); navigate('/') }}>Logout</button>
            </>
          ) : (
            <>
              <Link to="/login" className="btn ghost small">Login</Link>
              <Link to="/register" className="btn small">Get started</Link>
            </>
          )}
        </div>
      </header>
      <main><Outlet /></main>
      <footer className="footer">
        <Logo />
        <span>Build smarter. Invest better.</span>
        <span>One platform · Six roles · Shared workflows</span>
      </footer>
    </>
  )
}

// Each role gets its own dashboard navigation (requirements, section 6).
const NAV = {
  buyer: [['properties', 'Browse properties'], ['saved', 'Saved'], ['enquiries', 'My enquiries'], ['visits', 'Site visits'], ['offers', 'My offers'], ['recommendations', 'Recommendations'], ['requests', 'Construction requests'], ['projects', 'My projects'], ['payments', 'Payments'], ['professionals', 'Professionals'], ['tools', 'Calculators']],
  seller: [['listings', 'My properties'], ['enquiries', 'Enquiries'], ['visits', 'Site visits'], ['offers', 'Offers'], ['commissions', 'Broker commissions'], ['payments', 'Payments'], ['professionals', 'Brokers']],
  broker: [['listings', 'Listings'], ['enquiries', 'Enquiries'], ['visits', 'Site visits'], ['offers', 'Offers'], ['commissions', 'Commissions & earnings'], ['recommendations', 'Recommendations'], ['payments', 'Payments']],
  construction: [['requests', 'Construction requests'], ['quotations', 'Quotations'], ['projects', 'Projects'], ['expenses', 'Expenses'], ['payments', 'Payments'], ['professionals', 'Architects']],
  architect: [['requests', 'Design requests'], ['designs', 'My designs'], ['projects', 'Projects'], ['payments', 'Fees'], ['professionals', 'Builders']],
  admin: [['admin/users', 'Users & verification'], ['admin/listings', 'Listing review'], ['requests', 'Construction requests'], ['projects', 'Projects'], ['offers', 'Sales'], ['payments', 'Transactions'], ['commissions', 'Commissions'], ['admin/team', 'Team'], ['admin/activity', 'Activity log']],
}

const ICONS = {
  dashboard: 'grid', properties: 'search', listings: 'home', saved: 'heart', enquiries: 'message', visits: 'calendar',
  offers: 'tag', recommendations: 'star', requests: 'clipboard', projects: 'building', payments: 'card',
  professionals: 'users', tools: 'calculator', messages: 'message', notifications: 'bell', profile: 'user',
  commissions: 'chart', quotations: 'receipt', expenses: 'receipt', designs: 'pencil', 'admin/users': 'shield',
  'admin/listings': 'building', 'admin/activity': 'activity', 'admin/team': 'users',
}

/** Shown until a team member replaces the temporary password they were given. */
function FirstSignIn() {
  const { changePassword } = useAuth()
  return (
    <div className="card pad first-sign-in">
      <h1>Set your own password</h1>
      <p className="muted">You signed in with a temporary password. Choose a new one to continue.</p>
      <Form submitLabel="Save and continue" onSubmit={changePassword}
        fields={[
          { name: 'current_password', label: 'Temporary password', type: 'password', required: true, full: true },
          { name: 'new_password', label: 'New password', type: 'password', required: true, minLength: 8, full: true },
        ]} />
    </div>
  )
}

// Admin sidebar headings, placed before the first visible item of each group.
const GROUPS = { 'admin/users': 'Manage', requests: 'Manage', offers: 'Money', payments: 'Money', commissions: 'Money', 'admin/team': 'System', 'admin/activity': 'System', messages: 'Account', notifications: 'Account' }
const groupAt = (items, i) => { for (let j = i; j >= 0; j -= 1) if (GROUPS[items[j][0]]) return GROUPS[items[j][0]]; return '' }

export function AppLayout() {
  const { user, logout } = useAuth()
  const location = useLocation()
  const navigate = useNavigate()
  const [unread, setUnread] = useState(0)
  const [open, setOpen] = useState(false)
  const content = useRef(null)
  const admin = user.role === 'admin'
  const items = [['dashboard', 'Dashboard'], ...NAV[user.role], ['messages', 'Messages'], ['notifications', 'Notifications'], ['profile', 'Profile']]
    .filter(([to]) => canOpen(user, pageFor(to)))

  useEffect(() => (admin ? stackTables(content.current) : undefined), [admin])

  useEffect(() => {
    if (user.must_change_password) return undefined
    const poll = () => api.get('notifications/unread_count/').then((r) => setUnread(r.data.count)).catch(() => {})
    poll()
    const timer = setInterval(poll, 30000)
    window.addEventListener('notifications-changed', poll)
    return () => { clearInterval(timer); window.removeEventListener('notifications-changed', poll) }
  }, [location.pathname, user.must_change_password])

  return (
    <div className={`shell ${admin ? 'admin' : ''}`}>
      <header className="topbar">
        <button type="button" className="menu-btn" onClick={() => setOpen(!open)} aria-label="Toggle menu"><Icon name="menu" /></button>
        <Brand />
        <div className="grow" />
        <Link to="/app/notifications" className="bell" aria-label={`${unread} unread notifications`}>
          <Icon name="bell" />{unread > 0 && <b>{unread > 99 ? '99+' : unread}</b>}
        </Link>
        <Link to="/app/profile" className="who">
          <span className="avatar">{user.display_name[0].toUpperCase()}</span>
          <span>{user.display_name}<small>{ROLES[user.role]}</small></span>
        </Link>
        <button type="button" className="icon-btn" aria-label="Logout" title="Logout" onClick={async () => { await logout(); navigate('/') }}><Icon name="logout" /></button>
      </header>
      {open && <div className="scrim" onClick={() => setOpen(false)} />}
      <aside className={`sidebar ${open ? 'open' : ''}`}>
        <div className="side-title">{user.role.toUpperCase()} WORKSPACE</div>
        {items.map(([to, label], i) => (
          <Fragment key={to}>
            {admin && groupAt(items, i) && groupAt(items, i) !== (i ? groupAt(items, i - 1) : '') && <div className="side-group">{groupAt(items, i)}</div>}
            <NavLink to={`/app/${to}`} onClick={() => setOpen(false)}><Icon name={ICONS[to]} size={18} />{label}</NavLink>
          </Fragment>
        ))}
      </aside>
      <main className="content" ref={content}>
        {user.verification_status !== 'verified' && ['broker', 'construction', 'architect'].includes(user.role) && (
          <div className="notice">
            Your account is {user.verification_status === 'rejected' ? 'not verified' : 'awaiting admin verification'}.
            Buyers can find and invite you once you are verified. {user.verification_note}
          </div>
        )}
        {user.must_change_password ? <FirstSignIn />
          : canOpen(user, pageFor(location.pathname)) ? <Outlet key={location.pathname} />
            : <Navigate to="/app/dashboard" replace />}
      </main>
    </div>
  )
}
