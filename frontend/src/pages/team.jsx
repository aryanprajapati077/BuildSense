import { useState } from 'react'
import Icon from '../components/Icon'
import { ActionButton, Badge, FormButton, Loadable, Modal, PageHeader } from '../components/ui'
import { useAuth, useToast } from '../context/auth'
import api, { errorMessage } from '../lib/api'
import { dateTime } from '../lib/format'
import { useFetch, useList } from '../lib/hooks'

/** A random temporary password that is easy to read out (no 0/O or 1/l/I). */
function generatePassword() {
  const set = 'abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789@#$%'
  return Array.from(crypto.getRandomValues(new Uint32Array(14)), (n) => set[n % set.length]).join('')
}

const messages = (error) => {
  const fields = error.response?.data?.errors || error.response?.data
  if (!fields || typeof fields !== 'object') return errorMessage(error)
  return Object.entries(fields).map(([key, value]) => (key === 'detail' ? value : `${key.replace('_', ' ')}: ${[value].flat().join(' ')}`)).join(' · ')
}

function Permissions({ pages, level, setLevel, selected, setSelected }) {
  const all = selected.length === pages.length
  return (
    <>
      <label className="field"><span>Access</span>
        <select value={level} onChange={(e) => setLevel(e.target.value)}>
          <option value="admin">Admin (choose pages)</option>
          <option value="super">Super admin (everything, including this team)</option>
        </select>
      </label>
      {level === 'admin' && (
        <fieldset className="permissions">
          <legend>
            <span>Page permissions</span>
            <button type="button" className="linklike" onClick={() => setSelected(all ? [] : pages.map((p) => p.key))}>{all ? 'Clear all' : 'Select all'}</button>
          </legend>
          {pages.map((p) => (
            <label className="check" key={p.key}>
              <input type="checkbox" checked={selected.includes(p.key)}
                onChange={(e) => setSelected(e.target.checked ? [...selected, p.key] : selected.filter((k) => k !== p.key))} />
              {p.label}
            </label>
          ))}
        </fieldset>
      )}
    </>
  )
}

function Credentials({ account, onClose }) {
  const toast = useToast()
  const text = `BuildSense admin login\n${window.location.origin}/login\nEmail: ${account.email}\nTemporary password: ${account.password}`
  return (
    <div className="credentials" role="status">
      <strong>Share these sign-in details now</strong>
      <p className="muted small-text">The password is not shown again. They must change it at first sign-in.</p>
      <pre>{text}</pre>
      <div className="actions">
        <button type="button" className="btn small" onClick={() => navigator.clipboard.writeText(text).then(() => toast('Copied'), () => toast('Copy failed — select the text instead', 'error'))}>Copy</button>
        <button type="button" className="btn ghost small" onClick={onClose}>Done</button>
      </div>
    </div>
  )
}

function AddMember({ pages, onCreated }) {
  const empty = { full_name: '', email: '', password: '' }
  const [values, setValues] = useState(empty)
  const [level, setLevel] = useState('admin')
  const [selected, setSelected] = useState([])
  const [show, setShow] = useState(false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [created, setCreated] = useState(null)
  const set = (key) => (e) => setValues({ ...values, [key]: e.target.value })

  const submit = async (e) => {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      await api.post('admin/team/', { ...values, level, pages: selected })
      setCreated(values)
      setValues(empty)
      setSelected([])
      setShow(false)
      onCreated()
    } catch (err) {
      setError(messages(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="card pad stack">
      <h2 className="row"><Icon name="users" />Add team member</h2>
      {created && <Credentials account={created} onClose={() => setCreated(null)} />}
      <form className="stack" onSubmit={submit} autoComplete="off">
        <label className="field"><span>Full name</span><input required value={values.full_name} onChange={set('full_name')} autoComplete="off" /></label>
        <label className="field"><span>Email</span><input required type="email" value={values.email} onChange={set('email')} autoComplete="off" /></label>
        <label className="field"><span>Temporary password</span>
          <input required type={show ? 'text' : 'password'} value={values.password} onChange={set('password')} autoComplete="new-password" minLength={8} />
        </label>
        <div className="actions">
          <button type="button" className="btn ghost small" onClick={() => { setValues({ ...values, password: generatePassword() }); setShow(true) }}>Generate</button>
          <button type="button" className="btn ghost small" onClick={() => setShow(!show)}>{show ? 'Hide' : 'Show'}</button>
        </div>
        <Permissions pages={pages} level={level} setLevel={setLevel} selected={selected} setSelected={setSelected} />
        {error && <div className="alert" role="alert">{error}</div>}
        <button type="submit" className="btn block" disabled={busy}>{busy ? 'Creating…' : 'Create login'}</button>
      </form>
    </section>
  )
}

function EditPermissions({ member, pages, onSaved }) {
  const [open, setOpen] = useState(false)
  const [level, setLevel] = useState('admin')
  const [selected, setSelected] = useState([])
  const [error, setError] = useState('')
  const toast = useToast()
  const start = () => {
    setLevel(member.is_super_admin ? 'super' : 'admin')
    setSelected(member.is_super_admin ? pages.map((p) => p.key) : member.admin_pages)
    setError('')
    setOpen(true)
  }
  const save = async () => {
    try {
      await api.patch(`admin/team/${member.id}/`, { level, pages: selected })
      toast('Permissions updated')
      setOpen(false)
      onSaved()
    } catch (err) {
      setError(messages(err))
    }
  }
  return (
    <>
      <button type="button" className="btn ghost small" onClick={start}>Edit permissions</button>
      {open && (
        <Modal title={member.display_name} onClose={() => setOpen(false)}>
          <div className="stack">
            <Permissions pages={pages} level={level} setLevel={setLevel} selected={selected} setSelected={setSelected} />
            {error && <div className="alert" role="alert">{error}</div>}
            <div className="form-actions"><button type="button" className="btn" onClick={save}>Save</button></div>
          </div>
        </Modal>
      )}
    </>
  )
}

export default function TeamPage() {
  const { user: me } = useAuth()
  const { rows, data, loading, error, reload } = useList('admin/team/?page_size=100')
  const pages = useFetch('admin/team/pages/').data || []

  return (
    <>
      <PageHeader title="Team" subtitle="Create admin logins with page-level permissions. Members only see the pages you grant." />
      <div className="team">
        <AddMember pages={pages} onCreated={reload} />
        <section className="card pad">
          <h2>All admins</h2>
          <p className="muted small-text">{data?.count ?? 0} account(s)</p>
          <Loadable loading={loading && !data} error={error}>
            {rows.map((m) => (
              <article className="member" key={m.id}>
                <div className="grow">
                  <strong>{m.display_name}{m.id === me.id && ' (you)'}</strong>
                  <div className="muted small-text">{m.email} · {m.last_login ? `last sign-in ${dateTime(m.last_login)}` : 'never signed in'}</div>
                  <div className="chips">
                    <Badge value={m.is_super_admin ? 'approved' : 'draft'} label={m.is_super_admin ? 'Super admin' : 'Admin'} />
                    <Badge value={m.is_active ? 'approved' : 'rejected'} label={m.is_active ? 'Active' : 'Deactivated'} />
                    {!m.is_super_admin && (
                      <span title={pages.filter((p) => m.admin_pages.includes(p.key)).map((p) => p.label).join(', ')}>
                        {m.admin_pages.length} {m.admin_pages.length === 1 ? 'page' : 'pages'}
                      </span>
                    )}
                    {m.must_change_password && <Badge value="pending" label="Temporary password" />}
                  </div>
                </div>
                {m.id !== me.id && (
                  <div className="actions">
                    <EditPermissions member={m} pages={pages} onSaved={reload} />
                    <FormButton label="Reset password" className="btn ghost small" success="Password reset. Share it with them."
                      fields={[{ name: 'password', label: 'New temporary password', required: true, help: 'At least 8 characters. They must change it at next sign-in.' }]}
                      onSubmit={async (v) => { await api.post(`admin/team/${m.id}/reset_password/`, v); reload() }} />
                    <ActionButton url={`admin/team/${m.id}/set_active/`} body={{ active: !m.is_active }} className={`btn small ${m.is_active ? 'danger' : 'ghost'}`}
                      label={m.is_active ? 'Deactivate' : 'Reactivate'} confirm={m.is_active ? `Deactivate ${m.display_name}? They will be signed out.` : undefined} onDone={reload} />
                  </div>
                )}
              </article>
            ))}
          </Loadable>
        </section>
      </div>
    </>
  )
}
