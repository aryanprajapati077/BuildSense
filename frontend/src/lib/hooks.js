import { useCallback, useEffect, useState } from 'react'
import api, { errorMessage } from './api'

/** GET a URL; `url = null` skips the request. */
export function useFetch(url) {
  const [state, setState] = useState({ data: null, loading: !!url, error: '', url })
  const [version, setVersion] = useState(0)

  useEffect(() => {
    if (!url) return undefined
    let alive = true
    api.get(url)
      .then((r) => alive && setState({ data: r.data, loading: false, error: '', url }))
      .catch((e) => alive && setState({ data: null, loading: false, error: errorMessage(e), url }))
    return () => { alive = false }
  }, [url, version])

  const reload = useCallback(() => setVersion((v) => v + 1), [])
  const stale = url !== state.url
  return {
    data: stale ? null : state.data,
    loading: !!url && (stale || state.loading),
    error: stale ? '' : state.error,
    reload,
  }
}

/** Paginated list endpoint → rows + count. */
export function useList(url) {
  const sep = url?.includes('?') ? '&' : '?'
  const full = url && !url.includes('page_size') ? `${url}${sep}page_size=100` : url
  const result = useFetch(full)
  return { ...result, rows: result.data?.results || [], count: result.data?.count || 0 }
}
