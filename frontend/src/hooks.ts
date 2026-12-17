import { useCallback, useEffect, useRef, useState } from 'react'
import { ApiError, NETWORK_ERROR } from './api'

export interface Remote<T> {
  data: T | null
  loading: boolean
  error: string | null
  reload: () => void
}

/**
 * Fetch data whenever `deps` change or `reload` is called.
 * Previous in-flight request is aborted and stale responses are ignored.
 */
export function useRemote<T>(fetcher: (signal: AbortSignal) => Promise<T>, deps: unknown[]): Remote<T> {
  const [data, setData] = useState<T | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [tick, setTick] = useState(0)
  const reqId = useRef(0)
  const fetcherRef = useRef(fetcher)
  fetcherRef.current = fetcher

  useEffect(() => {
    const id = ++reqId.current
    const ctl = new AbortController()
    setLoading(true)
    setError(null)
    fetcherRef.current(ctl.signal)
      .then((d) => {
        if (id !== reqId.current) return
        setData(d)
        setLoading(false)
      })
      .catch((e: unknown) => {
        if (id !== reqId.current) return
        if (e instanceof DOMException && e.name === 'AbortError') return
        setError(e instanceof ApiError ? e.message : NETWORK_ERROR)
        setLoading(false)
      })
    return () => ctl.abort()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, tick])

  const reload = useCallback(() => setTick((t) => t + 1), [])
  return { data, loading, error, reload }
}
