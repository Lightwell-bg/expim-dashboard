import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { api } from './api'
import { useRemote } from './hooks'
import type { Period, SalesFilter } from './types'
import { formatDate } from './format'
import { ErrorBox, scrollToId } from './components/common'
import { Kpis } from './components/Kpis'
import { Breakdown } from './components/Breakdown'
import { SalesList } from './components/SalesList'
import { ReceiptsBlock } from './components/ReceiptsBlock'
import { StockBlock } from './components/StockBlock'
import { Forms } from './components/Forms'

const NAV: [string, string][] = [
  ['overview', 'Обзор'],
  ['breakdown', 'Товары и площадки'],
  ['sales', 'Продажи'],
  ['receipts', 'Поступления'],
  ['stock', 'Остатки'],
  ['entry', 'Ввод операций'],
]

function localToday(): string {
  const d = new Date()
  const p = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`
}

export default function App() {
  // `version` is bumped after every saved operation so that all blocks refetch.
  const [version, setVersion] = useState(0)
  const bounds = useRemote((s) => api.bounds(s), [version])
  const products = useRemote((s) => api.products(s), [])
  const marketplaces = useRemote((s) => api.marketplaces(s), [])

  const [period, setPeriod] = useState<Period | null>(null)
  const [draftFrom, setDraftFrom] = useState('')
  const [draftTo, setDraftTo] = useState('')
  const [periodError, setPeriodError] = useState<string | null>(null)
  const [filter, setFilter] = useState<SalesFilter | null>(null)

  // Initial period = full data range (applied once, when bounds arrive).
  useEffect(() => {
    if (period || !bounds.data) return
    const t = localToday()
    const p = { date_from: bounds.data.min_date ?? t, date_to: bounds.data.max_date ?? t }
    setPeriod(p)
    setDraftFrom(p.date_from)
    setDraftTo(p.date_to)
  }, [bounds.data, period])

  const report = useRemote(
    (s) => (period ? api.report(period.date_from, period.date_to, s) : Promise.reject(new DOMException('wait', 'AbortError'))),
    [period?.date_from, period?.date_to, version],
  )
  // While the period is not known yet the report stays in "loading" (aborted rejection is ignored).
  const reportView = period ? report : { ...report, data: null, loading: !bounds.error, error: bounds.error, reload: bounds.reload }

  function applyPeriod(from: string, to: string) {
    if (!from || !to) {
      setPeriodError('Укажите обе даты периода')
      return
    }
    if (from > to) {
      setPeriodError('Дата «с» не может быть позже даты «по»')
      return
    }
    setPeriodError(null)
    setPeriod({ date_from: from, date_to: to })
    setDraftFrom(from)
    setDraftTo(to)
  }

  function onApply(e: FormEvent) {
    e.preventDefault()
    applyPeriod(draftFrom, draftTo)
  }

  function onAllPeriod() {
    const b = bounds.data
    if (b?.min_date && b.max_date) applyPeriod(b.min_date, b.max_date)
    else setPeriodError('В базе пока нет операций')
  }

  function onExtend(date: string) {
    if (!period) return
    applyPeriod(date < period.date_from ? date : period.date_from, date > period.date_to ? date : period.date_to)
  }

  function financeClick() {
    setFilter(null)
    scrollToId('sales')
  }
  function pick(f: SalesFilter) {
    setFilter(f)
    scrollToId('sales')
  }

  return (
    <>
      <header className="topbar">
        <div className="topbar-inner">
          <h1>Управленческая аналитика · Ozon и WB</h1>
          <nav aria-label="Разделы">
            {NAV.map(([id, label]) => (
              <a key={id} href={`#${id}`}>
                {label}
              </a>
            ))}
          </nav>
          <form className="period" onSubmit={onApply}>
            <label>
              с <input type="date" value={draftFrom} onChange={(e) => setDraftFrom(e.target.value)} />
            </label>
            <label>
              по <input type="date" value={draftTo} onChange={(e) => setDraftTo(e.target.value)} />
            </label>
            <button type="submit" className="btn btn-primary">
              Применить
            </button>
            <button type="button" className="btn" onClick={onAllPeriod}>
              Весь период
            </button>
          </form>
          <div className="period-text">
            {period ? `Период: ${formatDate(period.date_from)} — ${formatDate(period.date_to)}` : 'Период: загрузка…'}
          </div>
          {periodError && (
            <div className="alert alert-error" role="alert">
              {periodError}
            </div>
          )}
        </div>
      </header>

      <main>
        <Kpis report={reportView} onFinance={financeClick} onStock={() => scrollToId('stock')} />
        <Breakdown
          report={reportView}
          onPickProduct={(id, name) => pick({ kind: 'product', id, name })}
          onPickMarketplace={(id, name) => pick({ kind: 'marketplace', id, name })}
        />
        {period && <SalesList period={period} filter={filter} version={version} onClearFilter={() => setFilter(null)} />}
        {period && <ReceiptsBlock period={period} version={version} />}
        <StockBlock report={reportView} />
        {(products.error || marketplaces.error) && (
          <ErrorBox
            message={products.error ?? marketplaces.error ?? ''}
            onRetry={() => {
              products.reload()
              marketplaces.reload()
            }}
          />
        )}
        {period && (
          <Forms
            products={products.data ?? []}
            marketplaces={marketplaces.data ?? []}
            period={period}
            onSaved={() => setVersion((v) => v + 1)}
            onExtend={onExtend}
          />
        )}
      </main>
    </>
  )
}
