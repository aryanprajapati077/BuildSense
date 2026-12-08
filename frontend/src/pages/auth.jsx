import { useState } from 'react'
import { Link, Navigate, useLocation } from 'react-router-dom'
import { clean, Form } from '../components/ui'
import { useAuth } from '../context/auth'
import { ROLES } from '../lib/format'
import Logo from '../components/Logo'

function AuthShell({ photo, wide, title, subtitle, children, footer }) {
  return (
    <div className="auth-page">
      <img className="auth-bg" src={photo} alt="" />
      <div className={`auth-card ${wide ? 'wide' : ''}`}>
        <Link to="/" className="auth-logo"><Logo /></Link>
        <h1>{title}</h1>
        <p className="muted">{subtitle}</p>
        {children}
        <p className="auth-foot">{footer}</p>
      </div>
    </div>
  )
}

export function LoginPage() {
  const { user, login } = useAuth()
  const location = useLocation()
  if (user) return <Navigate to={location.state?.from || '/app/dashboard'} replace />
  return (
    <AuthShell photo="/photos/villa.jpg" title="Welcome back" subtitle="Sign in to your BuildSense dashboard."
      footer={<>New here? <Link to="/register">Create an account</Link></>}>
      <Form submitLabel="Sign in" onSubmit={login} fields={[
        { name: 'email', label: 'Email', type: 'email', required: true, full: true, autoComplete: 'email', placeholder: 'you@example.com' },
        { name: 'password', label: 'Password', type: 'password', required: true, full: true, autoComplete: 'current-password' },
      ]} />
    </AuthShell>
  )
}

const PRO = ['broker', 'architect', 'construction']
const BLURB = {
  buyer: 'Search properties or request construction',
  seller: 'List property and answer buyers',
  broker: 'Manage listings, visits and commissions',
  construction: 'Quote and manage building projects',
  architect: 'Design homes and estimate materials',
}

export function RegisterPage() {
  const { user, register } = useAuth()
  const [role, setRole] = useState('buyer')
  if (user) return <Navigate to="/app/dashboard" replace />

  const fields = [
    { name: 'first_name', label: 'First name', required: true },
    { name: 'last_name', label: 'Last name' },
    { name: 'email', label: 'Email', type: 'email', required: true, autoComplete: 'email' },
    { name: 'password', label: 'Password', type: 'password', required: true, minLength: 8, autoComplete: 'new-password', hint: 'At least 8 characters, not too common.' },
    { name: 'phone', label: 'Phone', type: 'tel' },
    { name: 'city', label: 'City' },
    ...(PRO.includes(role) ? [
      { name: 'company_name', label: 'Company / firm name', required: role === 'construction' },
      { name: 'license_number', label: 'Licence / registration no.', hint: 'Used by the admin to verify you.' },
      { name: 'specialization', label: 'Specialisation' },
      { name: 'years_experience', label: 'Years of experience', type: 'number', min: 0, max: 80 },
    ] : []),
  ]

  return (
    <AuthShell photo="/photos/living.jpg" wide title="Create your account" subtitle="Choose how you will use BuildSense."
      footer={<>Already registered? <Link to="/login">Sign in</Link></>}>
      <div className="role-picker" role="radiogroup" aria-label="Account type">
        {Object.keys(BLURB).map((key) => (
          <button type="button" key={key} role="radio" className={role === key ? 'active' : ''} aria-checked={role === key} onClick={() => setRole(key)}>
            <strong>{ROLES[key]}</strong><small>{BLURB[key]}</small>
          </button>
        ))}
      </div>
      <Form submitLabel="Create account" fields={fields} onSubmit={(values) => {
        const allowed = fields.map((f) => f.name)
        return register({ ...clean(Object.fromEntries(Object.entries(values).filter(([k]) => allowed.includes(k)))), role })
      }} />
    </AuthShell>
  )
}
