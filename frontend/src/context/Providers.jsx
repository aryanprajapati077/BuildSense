import { useCallback, useEffect, useMemo, useState } from 'react'
import api, { token } from '../lib/api'
import { AuthContext, ToastContext } from './auth'

export default function Providers({ children }) {
  const [user, setUser] = useState(null)
  const [ready, setReady] = useState(!token.get())
  const [toasts, setToasts] = useState([])

  useEffect(() => {
    if (!token.get()) return
    api.get('auth/me/').then((r) => setUser(r.data)).catch(() => {}).finally(() => setReady(true))
  }, [])

  const toast = useCallback((message, kind = 'success') => {
    const id = Date.now() + Math.random()
    setToasts((list) => [...list, { id, message, kind }])
    setTimeout(() => setToasts((list) => list.filter((t) => t.id !== id)), 4500)
  }, [])

  const auth = useMemo(() => {
    const signIn = (data) => { token.set(data.token); setUser(data.user); return data.user }
    return {
      user,
      setUser,
      login: async (body) => signIn((await api.post('auth/login/', body)).data),
      register: async (body) => signIn((await api.post('auth/register/', body)).data),
      changePassword: async (body) => signIn((await api.post('auth/change-password/', body)).data),
      logout: async () => {
        await api.post('auth/logout/').catch(() => {})
        token.set(null)
        setUser(null)
      },
    }
  }, [user])

  return (
    <AuthContext.Provider value={auth}>
      <ToastContext.Provider value={toast}>
        {ready ? children : <div className="spinner" aria-label="Loading" />}
        <div className="toasts" role="status">
          {toasts.map((t) => <div key={t.id} className={`toast ${t.kind}`}>{t.message}</div>)}
        </div>
      </ToastContext.Provider>
    </AuthContext.Provider>
  )
}
