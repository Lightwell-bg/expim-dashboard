import { useState } from 'react'
import { api } from '../api'
import { useRemote } from '../hooks'
import type { Period } from '../types'
import { formatDate, formatInt, formatRub } from '../format'
import { Async, Section, TableWrap } from './common'

type Range = { from: string; to: string } | 'all' | null // null = follow the main period

export function ReceiptsBlock(props: { period: Period; version: number }) {
  const [range, setRange] = useState<Range>(null)
  const eff = range === null ? { from: props.period.date_from, to: props.period.date_to } : range
  const [draftFrom, setDraftFrom] = useState<string | null>(null)
  const [draftTo, setDraftTo] = useState<string | null>(null)
  const [err, setErr] = useState<string | null>(null)

  const from = draftFrom ?? (eff === 'all' ? '' : eff.from)
  const to = draftTo ?? (eff === 'all' ? '' : eff.to)

  const remote = useRemote(
    (signal) => (eff === 'all' ? api.receipts(undefined, undefined, signal) : api.receipts(eff.from, eff.to, signal)),
    [eff === 'all' ? 'all' : eff.from, eff === 'all' ? 'all' : eff.to, props.version],
  )

  const apply = () => {
    if (!from || !to) {
      setErr('Укажите обе даты')
      return
    }
    if (from > to) {
      setErr('Дата «с» не может быть позже даты «по»')
      return
    }
    setErr(null)
    setRange({ from, to })
    setDraftFrom(null)
    setDraftTo(null)
  }
  const all = () => {
    setErr(null)
    setRange('all')
    setDraftFrom(null)
    setDraftTo(null)
  }

  return (
    <Section id="receipts" title="Поступления">
      <div className="inline-filter">
        <label>
          с <input type="date" value={from} onChange={(e) => setDraftFrom(e.target.value)} />
        </label>
        <label>
          по <input type="date" value={to} onChange={(e) => setDraftTo(e.target.value)} />
        </label>
        <button type="button" className="btn" onClick={apply}>
          Применить
        </button>
        <button type="button" className="btn btn-ghost" onClick={all}>
          Все
        </button>
      </div>
      {err && <p className="field-error">{err}</p>}
      <p className="note">Текущий остаток — остаток партии с учётом всех внесённых продаж, независимо от выбранного периода. Остатки на конкретную дату — в блоке «Остатки на …».</p>
      <Async remote={remote}>
        {(d) =>
          d.items.length === 0 ? (
            <p className="muted">Поступлений за выбранный период нет</p>
          ) : (
            <TableWrap>
              <table>
                <thead>
                  <tr>
                    <th>Дата</th>
                    <th>Товар</th>
                    <th className="num">Кол-во</th>
                    <th className="num">Цена закупки</th>
                    <th className="num">Сумма</th>
                    <th className="num">Текущий остаток партии, шт.</th>
                    <th className="num">Текущий остаток партии, ₽</th>
                  </tr>
                </thead>
                <tbody>
                  {d.items.map((r) => (
                    <tr key={r.id}>
                      <td>{formatDate(r.receipt_date)}</td>
                      <td>{r.product_name}</td>
                      <td className="num">{formatInt(r.qty)}</td>
                      <td className="num">{formatRub(r.unit_cost_kop)}</td>
                      <td className="num">{formatRub(r.total_cost_kop)}</td>
                      <td className="num">{formatInt(r.current_remaining_qty)}</td>
                      <td className="num">{formatRub(r.current_remaining_value_kop)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </TableWrap>
          )
        }
      </Async>
    </Section>
  )
}
