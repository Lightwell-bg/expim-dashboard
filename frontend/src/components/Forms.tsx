import { useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { ApiError, NETWORK_ERROR, api } from '../api'
import type { Marketplace, Period, Product } from '../types'
import { formatDate } from '../format'
import { Section } from './common'

/** Local date as YYYY-MM-DD (from local components, not UTC). */
function today(): string {
  const d = new Date()
  const p = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`
}

function Field(props: { label: string; error?: string; children: ReactNode }) {
  return (
    <label className="field">
      <span>{props.label}</span>
      {props.children}
      {props.error && <span className="field-error">{props.error}</span>}
    </label>
  )
}

interface Notice { text: string; date: string }

/** Shared submit/notice/error state for both forms. */
function useSubmit(period: Period, onSaved: () => void, onExtend: (date: string) => void) {
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [fields, setFields] = useState<Record<string, string>>({})
  const [notice, setNotice] = useState<Notice | null>(null)

  async function run(dateValue: string, label: string, localErrors: Record<string, string>, send: () => Promise<unknown>): Promise<boolean> {
    setError(null)
    setNotice(null)
    setFields(localErrors)
    if (Object.keys(localErrors).length > 0) return false
    setSaving(true)
    try {
      await send()
      setNotice({ text: `${label} от ${formatDate(dateValue)} ${label === 'Поступление' ? 'сохранено' : 'сохранена'}`, date: dateValue })
      onSaved()
      return true
    } catch (e) {
      if (e instanceof ApiError) {
        setError(e.message)
        setFields(e.fields)
      } else {
        setError(NETWORK_ERROR)
      }
      return false
    } finally {
      setSaving(false)
    }
  }

  const outside = notice !== null && (notice.date < period.date_from || notice.date > period.date_to)
  const noticeView = notice && (
    <>
      <div className="alert alert-ok" role="status">
        {notice.text}
      </div>
      {outside && (
        <div className="alert alert-warn" role="status">
          <span>Операция от {formatDate(notice.date)} вне выбранного периода</span>
          <button type="button" className="btn btn-small" onClick={() => onExtend(notice.date)}>
            Включить в отчёт
          </button>
        </div>
      )}
    </>
  )
  const errorView = error && (
    <div className="alert alert-error" role="alert">
      {error}
    </div>
  )
  return { saving, fields, run, noticeView, errorView }
}

interface Props {
  products: Product[]
  period: Period
  onSaved: () => void
  onExtend: (date: string) => void
}

function checkCommon(date: string, productId: string, qty: string): Record<string, string> {
  const e: Record<string, string> = {}
  if (!date) e.date = 'Укажите дату'
  if (!productId) e.product_id = 'Выберите товар'
  if (!/^\d+$/.test(qty) || Number(qty) < 1 || Number(qty) > 100000) e.qty = 'Введите целое число от 1 до 100 000'
  return e
}

function ReceiptForm(props: Props) {
  const [date, setDate] = useState(today())
  const [productId, setProductId] = useState('')
  const [qty, setQty] = useState('')
  const [cost, setCost] = useState('')
  const s = useSubmit(props.period, props.onSaved, props.onExtend)

  async function submit(ev: FormEvent) {
    ev.preventDefault()
    const errs = checkCommon(date, productId, qty)
    if (!cost.trim()) errs.unit_cost = 'Укажите цену закупки'
    const ok = await s.run(date, 'Поступление', errs, () =>
      api.addReceipt({ receipt_date: date, product_id: Number(productId), qty: Number(qty), unit_cost: cost }),
    )
    if (ok) {
      setQty('')
      setCost('')
    }
  }

  const f = s.fields
  return (
    <form className="card form" onSubmit={submit} noValidate>
      <h3>Поступление</h3>
      <Field label="Дата" error={f.receipt_date ?? f.date}>
        <input type="date" value={date} onChange={(e) => setDate(e.target.value)} required />
      </Field>
      <Field label="Товар" error={f.product_id}>
        <select value={productId} onChange={(e) => setProductId(e.target.value)} required>
          <option value="">— выберите —</option>
          {props.products.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name}
            </option>
          ))}
        </select>
      </Field>
      <Field label="Количество" error={f.qty}>
        <input type="number" step={1} min={1} max={100000} value={qty} onChange={(e) => setQty(e.target.value)} required />
      </Field>
      <Field label="Цена закупки за ед., ₽" error={f.unit_cost}>
        <input type="text" inputMode="decimal" value={cost} onChange={(e) => setCost(e.target.value)} placeholder="например, 1 500,50" />
      </Field>
      <button type="submit" className="btn btn-primary" disabled={s.saving}>
        {s.saving ? 'Сохранение…' : 'Сохранить поступление'}
      </button>
      {s.noticeView}
      {s.errorView}
    </form>
  )
}

function SaleForm(props: Props & { marketplaces: Marketplace[] }) {
  const [date, setDate] = useState(today())
  const [productId, setProductId] = useState('')
  const [mpId, setMpId] = useState('')
  const [qty, setQty] = useState('')
  const [price, setPrice] = useState('')
  const [commission, setCommission] = useState('0')
  const [logistics, setLogistics] = useState('0')
  const [ads, setAds] = useState('0')
  const s = useSubmit(props.period, props.onSaved, props.onExtend)

  async function submit(ev: FormEvent) {
    ev.preventDefault()
    const errs = checkCommon(date, productId, qty)
    if (!mpId) errs.marketplace_id = 'Выберите площадку'
    if (!price.trim()) errs.unit_price = 'Укажите цену продажи'
    const ok = await s.run(date, 'Продажа', errs, () =>
      api.addSale({
        sale_date: date,
        product_id: Number(productId),
        marketplace_id: Number(mpId),
        qty: Number(qty),
        unit_price: price,
        commission: commission.trim() || '0',
        logistics: logistics.trim() || '0',
        ads: ads.trim() || '0',
      }),
    )
    if (ok) {
      setQty('')
      setPrice('')
      setCommission('0')
      setLogistics('0')
      setAds('0')
    }
  }

  const f = s.fields
  const money = (label: string, v: string, set: (x: string) => void, err?: string) => (
    <Field label={label} error={err}>
      <input type="text" inputMode="decimal" value={v} onChange={(e) => set(e.target.value)} />
    </Field>
  )
  return (
    <form className="card form" onSubmit={submit} noValidate>
      <h3>Продажа</h3>
      <Field label="Дата" error={f.sale_date ?? f.date}>
        <input type="date" value={date} onChange={(e) => setDate(e.target.value)} required />
      </Field>
      <Field label="Товар" error={f.product_id}>
        <select value={productId} onChange={(e) => setProductId(e.target.value)} required>
          <option value="">— выберите —</option>
          {props.products.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name}
            </option>
          ))}
        </select>
      </Field>
      <Field label="Площадка" error={f.marketplace_id}>
        <select value={mpId} onChange={(e) => setMpId(e.target.value)} required>
          <option value="">— выберите —</option>
          {props.marketplaces.map((m) => (
            <option key={m.id} value={m.id}>
              {m.name}
            </option>
          ))}
        </select>
      </Field>
      <Field label="Количество" error={f.qty}>
        <input type="number" step={1} min={1} max={100000} value={qty} onChange={(e) => setQty(e.target.value)} required />
      </Field>
      {money('Цена продажи за ед., ₽', price, setPrice, f.unit_price)}
      {money('Комиссия, ₽', commission, setCommission, f.commission)}
      {money('Логистика, ₽', logistics, setLogistics, f.logistics)}
      {money('Реклама, ₽', ads, setAds, f.ads)}
      <button type="submit" className="btn btn-primary" disabled={s.saving}>
        {s.saving ? 'Сохранение…' : 'Сохранить продажу'}
      </button>
      {s.noticeView}
      {s.errorView}
    </form>
  )
}

export function Forms(props: Props & { marketplaces: Marketplace[] }) {
  return (
    <Section id="entry" title="Ввод операций">
      <div className="forms">
        <ReceiptForm {...props} />
        <SaleForm {...props} />
      </div>
    </Section>
  )
}
