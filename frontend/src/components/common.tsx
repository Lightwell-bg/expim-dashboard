import { useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import type { Remote } from '../hooks'

/** Section wrapper with an anchor id. */
export function Section(props: { id: string; title: ReactNode; children: ReactNode; actions?: ReactNode }) {
  return (
    <section id={props.id} className="card section">
      <div className="section-head">
        <h2>{props.title}</h2>
        {props.actions}
      </div>
      {props.children}
    </section>
  )
}

export function ErrorBox(props: { message: string; onRetry?: () => void }) {
  return (
    <div className="alert alert-error" role="alert">
      <span>{props.message}</span>
      {props.onRetry && (
        <button type="button" className="btn btn-small" onClick={props.onRetry}>
          Повторить
        </button>
      )}
    </div>
  )
}

export function Loading() {
  return (
    <div className="skeleton" aria-busy="true">
      Загрузка…
    </div>
  )
}

/** Renders loading / error / content for a remote resource. */
export function Async<T>(props: { remote: Remote<T>; children: (data: T) => ReactNode }) {
  const { data, loading, error, reload } = props.remote
  if (error) return <ErrorBox message={error} onRetry={reload} />
  if (data === null) return loading ? <Loading /> : null
  return <div className={loading ? 'stale' : undefined}>{props.children(data)}</div>
}

export function TableWrap(props: { children: ReactNode }) {
  return <div className="table-wrap">{props.children}</div>
}

export type SortDir = 'asc' | 'desc'

/** Client-side sorting state: click on a header toggles direction. */
export function useSort<T>(rows: T[], accessors: Record<string, (r: T) => number | string>, initial?: { key: string; dir: SortDir }) {
  const [sort, setSort] = useState<{ key: string; dir: SortDir } | null>(initial ?? null)
  const sorted = useMemo(() => {
    if (!sort) return rows
    const acc = accessors[sort.key]
    if (!acc) return rows
    const k = sort.dir === 'asc' ? 1 : -1
    return [...rows].sort((a, b) => {
      const x = acc(a)
      const y = acc(b)
      if (typeof x === 'string' && typeof y === 'string') return x.localeCompare(y, 'ru') * k
      return ((x as number) - (y as number)) * k
    })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [rows, sort])
  const toggle = (key: string) =>
    setSort((s) => (s && s.key === key ? { key, dir: s.dir === 'asc' ? 'desc' : 'asc' } : { key, dir: 'desc' }))
  return { sorted, sort, toggle }
}

export function SortTh(props: {
  k: string
  sort: { key: string; dir: SortDir } | null
  onToggle: (k: string) => void
  children: ReactNode
  num?: boolean
}) {
  const active = props.sort?.key === props.k
  const ind = active ? (props.sort!.dir === 'asc' ? ' ▲' : ' ▼') : ''
  return (
    <th
      className={(props.num ? 'num ' : '') + 'sortable'}
      aria-sort={active ? (props.sort!.dir === 'asc' ? 'ascending' : 'descending') : 'none'}
    >
      <button type="button" className="th-btn" onClick={() => props.onToggle(props.k)}>
        {props.children}
        <span className="sort-ind">{ind}</span>
      </button>
    </th>
  )
}

export function scrollToId(id: string) {
  document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' })
}
