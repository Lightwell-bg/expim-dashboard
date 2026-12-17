import type { ReactNode } from 'react'
import type { Report } from '../types'
import { formatDate, formatMargin, formatRub, marginClass, signClass } from '../format'
import { Async, Section } from './common'
import type { Remote } from '../hooks'

function Card(props: { label: string; value: string; cls?: string; sub?: ReactNode; onClick: () => void }) {
  return (
    <button type="button" className="kpi" onClick={props.onClick}>
      <span className="kpi-label">{props.label}</span>
      <span className={'kpi-value ' + (props.cls ?? '')}>{props.value}</span>
      {props.sub && <span className="kpi-sub">{props.sub}</span>}
    </button>
  )
}

export function Kpis(props: { report: Remote<Report>; onFinance: () => void; onStock: () => void }) {
  return (
    <Section id="overview" title="Обзор">
      <Async remote={props.report}>
        {(r) => {
          const t = r.totals
          return (
            <div className="kpi-grid">
              <Card label="Выручка" value={formatRub(t.revenue_kop)} onClick={props.onFinance} />
              <Card label="Себестоимость (FIFO)" value={formatRub(t.cogs_kop)} onClick={props.onFinance} />
              <Card
                label="Расходы площадок"
                value={formatRub(t.expenses_kop)}
                onClick={props.onFinance}
                sub={`комиссия ${formatRub(t.commission_kop)} / логистика ${formatRub(t.logistics_kop)} / реклама ${formatRub(t.ads_kop)}`}
              />
              <Card label="Прибыль" value={formatRub(t.profit_kop)} cls={signClass(t.profit_kop)} onClick={props.onFinance} />
              <Card label="Маржинальность" value={formatMargin(t.margin_pct)} cls={marginClass(t.margin_pct)} onClick={props.onFinance} />
              <Card
                label="Стоимость остатков"
                value={formatRub(r.stock.total_value_kop)}
                sub={`на ${formatDate(r.stock.as_of)}`}
                onClick={props.onStock}
              />
            </div>
          )
        }}
      </Async>
    </Section>
  )
}
