import axios from 'axios'

const api = axios.create({ baseURL: import.meta.env.VITE_API_URL || '/api/' })
const TOKEN_KEY = 'buildsense.token'

export const token = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (value) => (value ? localStorage.setItem(TOKEN_KEY, value) : localStorage.removeItem(TOKEN_KEY)),
}

api.interceptors.request.use((config) => {
  const t = token.get()
  if (t) config.headers.Authorization = `Token ${t}`
  return config
})

api.interceptors.response.use(
  (response) => response,
  (error) => {
    // An expired / revoked token: drop it and start over as a visitor.
    if (error.response?.status === 401 && token.get()) {
      token.set(null)
      window.location.assign('/login')
    }
    return Promise.reject(error)
  },
)

export function errorMessage(error) {
  const data = error.response?.data
  if (!error.response) return 'Cannot reach the BuildSense server. Is the backend running?'
  if (typeof data === 'string') return error.response.status >= 500 ? 'Something went wrong on the server.' : data
  return data?.detail || 'Request failed.'
}

export default api
