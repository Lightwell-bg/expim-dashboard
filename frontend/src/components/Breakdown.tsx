import type { Metrics, MetricsRow, Report } from '../types'
import { formatInt, formatMargin, formatRub, marginClass, signClass } from '../format'
import { Async, Section, SortTh, TableWrap, useSort } from './common'
import type { Remote } from '../hooks'

const ACCESSORS: Record<string, (r: MetricsRow) => number | string> = {
  name: (r) => r.name,
  qty: (r) => r.qty,
  revenue: (r) => r.revenue_kop,
  cogs: (r) => r.cogs_kop,
  commission: (r) => r.commission_kop,
  logistics: (r) => r.logistics_kop,
  ads: (r) => r.ads_kop,
  expenses: (r) => r.expenses_kop,
  profit: (r) => r.profit_kop,
  // Sorting only: parsing the percent string for comparison, never for money.
  margin: (r) => (r.margin_pct === null ? Number.NEGATIVE_INFINITY : Number(r.margin_pct)),
}

function MetricCells(props: { m: Metrics }) {
  const m = props.m
  return (
    <>
      <td className="num">{formatInt(m.qty)}</td>
      <td className="num">{formatRub(m.revenue_kop)}</td>
      <td className="num">{formatRub(m.cogs_kop)}</td>
      <td className="num">{formatRub(m.commission_kop)}</td>
      <td className="num">{formatRub(m.logistics_kop)}</td>
      <td className="num">{formatRub(m.ads_kop)}</td>
      <td className="num">{formatRub(m.expenses_kop)}</td>
      <td className={'num ' + signClass(m.profit_kop)}>{formatRub(m.profit_kop)}</td>
      <td className={'num ' + marginClass(m.margin_pct)}>{formatMargin(m.margin_pct)}</td>
    </>
  )
}

function MetricsTable(props: { title: string; rows: MetricsRow[]; totals: Metrics; onPick: (id: number, name: string) => void }) {
  const { sorted, sort, toggle } = useSort(props.rows, ACCESSORS)
  const th = (k: string, label: string, num = true) => (
    <SortTh k={k} sort={sort} onToggle={toggle} num={num}>
      {label}
    </SortTh>
  )
  return (
    <div className="subblock">
      <h3>{props.title}</h3>
      {props.rows.length === 0 && <p className="muted">За выбранный период продаж нет</p>}
      <TableWrap>
        <table>
          <thead>
            <tr>
              {th('name', 'Название', false)}
              {th('qty', 'Продано, шт.')}
              {th('revenue', 'Выручка')}
              {th('cogs', 'Себестоимость')}
              {th('commission', 'Комиссия')}
              {th('logistics', 'Логистика')}
              {th('ads', 'Реклама')}
              {th('expenses', 'Расходы всего')}
              {th('profit', 'Прибыль')}
              {th('margin', 'Маржа')}
              <th />
            </tr>
          </thead>
          <tbody>
            {sorted.map((r) => (
              <tr key={r.id} className="clickable" onClick={() => props.onPick(r.id, r.name)}>
                <td>{r.name}</td>
                <MetricCells m={r} />
                <td>
                  <button
                    type="button"
                    className="btn btn-small btn-link"
                    onClick={(e) => {
                      e.stopPropagation()
                      props.onPick(r.id, r.name)
                    }}
                  >
                    Продажи →
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr>
              <td>Итого</td>
              <MetricCells m={props.totals} />
              <td />
            </tr>
          </tfoot>
        </table>
      </TableWrap>
    </div>
  )
}

export function Breakdown(props: {
  report: Remote<Report>
  onPickProduct: (id: number, name: string) => void
  onPickMarketplace: (id: number, name: string) => void
}) {
  return (
    <Section id="breakdown" title="Товары и площадки">
      <Async remote={props.report}>
        {(r) => (
          <>
            <MetricsTable title="По товарам" rows={r.by_product} totals={r.totals} onPick={props.onPickProduct} />
            <MetricsTable title="По площадкам" rows={r.by_marketplace} totals={r.totals} onPick={props.onPickMarketplace} />
          </>
        )}
      </Async>
    </Section>
  )
}
