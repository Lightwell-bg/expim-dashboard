import { Fragment, useState } from 'react'
import { api } from '../api'
import { useRemote } from '../hooks'
import type { Period, SaleItem, SalesFilter } from '../types'
import { formatDate, formatInt, formatMargin, formatRub, marginClass, signClass } from '../format'
import { Async, Section, SortTh, TableWrap, useSort } from './common'

const ACCESSORS: Record<string, (r: SaleItem) => number | string> = {
  date: (r) => r.sale_date + String(r.id).padStart(10, '0'),
  mp: (r) => r.marketplace_name,
  product: (r) => r.product_name,
  qty: (r) => r.qty,
  price: (r) => r.unit_price_kop,
  revenue: (r) => r.revenue_kop,
  cogs: (r) => r.cogs_kop,
  expenses: (r) => r.expenses_kop,
  profit: (r) => r.profit_kop,
  margin: (r) => (r.margin_pct === null ? Number.NEGATIVE_INFINITY : Number(r.margin_pct)),
}

function Details(props: { s: SaleItem }) {
  const s = props.s
  return (
    <div className="details">
      <div>
        <h4>Списание по FIFO</h4>
        <table className="mini">
          <thead>
            <tr>
              <th>Партия</th>
              <th className="num">Кол-во</th>
              <th className="num">Закупочная цена</th>
              <th className="num">Сумма списания</th>
            </tr>
          </thead>
          <tbody>
            {s.allocations.map((a, i) => (
              <tr key={i}>
                <td>Партия от {formatDate(a.receipt_date)}</td>
                <td className="num">{formatInt(a.qty)}</td>
                <td className="num">{formatRub(a.unit_cost_kop)}</td>
                <td className="num">{formatRub(a.cost_kop)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div>
        <h4>Расчёт</h4>
        <dl className="breakdown">
          <dt>Выручка</dt>
          <dd>
            {formatInt(s.qty)} × {formatRub(s.unit_price_kop)} = {formatRub(s.revenue_kop)}
          </dd>
          <dt>Себестоимость</dt>
          <dd>{formatRub(s.cogs_kop)}</dd>
          <dt>Комиссия</dt>
          <dd>{formatRub(s.commission_kop)}</dd>
          <dt>Логистика</dt>
          <dd>{formatRub(s.logistics_kop)}</dd>
          <dt>Реклама</dt>
          <dd>{formatRub(s.ads_kop)}</dd>
          <dt>Расходы итого</dt>
          <dd>{formatRub(s.expenses_kop)}</dd>
          <dt>Прибыль</dt>
          <dd className={signClass(s.profit_kop)}>{formatRub(s.profit_kop)}</dd>
        </dl>
      </div>
    </div>
  )
}

function Table(props: { items: SaleItem[] }) {
  const { sorted, sort, toggle } = useSort(props.items, ACCESSORS, { key: 'date', dir: 'asc' })
  const [open, setOpen] = useState<Set<number>>(new Set())
  const flip = (id: number) =>
    setOpen((o) => {
      const n = new Set(o)
      if (n.has(id)) n.delete(id)
      else n.add(id)
      return n
    })
  const th = (k: string, label: string, num = true) => (
    <SortTh k={k} sort={sort} onToggle={toggle} num={num}>
      {label}
    </SortTh>
  )
  if (props.items.length === 0) return <p className="muted">За выбранный период продаж нет</p>
  return (
    <TableWrap>
      <table>
        <thead>
          <tr>
            {th('date', 'Дата', false)}
            {th('mp', 'Площадка', false)}
            {th('product', 'Товар', false)}
            {th('qty', 'Кол-во')}
            {th('price', 'Цена')}
            {th('revenue', 'Выручка')}
            {th('cogs', 'Себестоимость')}
            {th('expenses', 'Расходы')}
            {th('profit', 'Прибыль')}
            {th('margin', 'Маржа')}
            <th />
          </tr>
        </thead>
        <tbody>
          {sorted.map((s) => {
            const isOpen = open.has(s.id)
            return (
              <Fragment key={s.id}>
                <tr>
                  <td>{formatDate(s.sale_date)}</td>
                  <td>{s.marketplace_name}</td>
                  <td>{s.product_name}</td>
                  <td className="num">{formatInt(s.qty)}</td>
                  <td className="num">{formatRub(s.unit_price_kop)}</td>
                  <td className="num">{formatRub(s.revenue_kop)}</td>
                  <td className="num">{formatRub(s.cogs_kop)}</td>
                  <td className="num">{formatRub(s.expenses_kop)}</td>
                  <td className={'num ' + signClass(s.profit_kop)}>{formatRub(s.profit_kop)}</td>
                  <td className={'num ' + marginClass(s.margin_pct)}>{formatMargin(s.margin_pct)}</td>
                  <td>
                    <button type="button" className="btn btn-small btn-link" aria-expanded={isOpen} onClick={() => flip(s.id)}>
                      {isOpen ? '▾ Скрыть' : '▸ Подробнее'}
                    </button>
                  </td>
                </tr>
                {isOpen && (
                  <tr className="detail-row">
                    <td colSpan={11}>
                      <Details s={s} />
                    </td>
                  </tr>
                )}
              </Fragment>
            )
          })}
        </tbody>
      </table>
    </TableWrap>
  )
}

export function SalesList(props: { period: Period; filter: SalesFilter | null; version: number; onClearFilter: () => void }) {
  const { period, filter, version } = props
  const remote = useRemote(
    (signal) =>
      api.sales(
        period.date_from,
        period.date_to,
        filter?.kind === 'product' ? filter.id : undefined,
        filter?.kind === 'marketplace' ? filter.id : undefined,
        signal,
      ),
    [period.date_from, period.date_to, filter?.kind, filter?.id, version],
  )
  return (
    <Section id="sales" title="Продажи">
      {filter && (
        <div className="chips">
          <span className="chip">
            {filter.kind === 'product' ? 'Товар' : 'Площадка'}: {filter.name}
            <button type="button" aria-label="Сбросить фильтр" onClick={props.onClearFilter}>
              ✕
            </button>
          </span>
        </div>
      )}
      <Async remote={remote}>{(d) => <Table items={d.items} />}</Async>
    </Section>
  )
}
