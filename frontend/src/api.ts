import type {
  Bounds, Marketplace, Product, ReceiptInput, ReceiptsOut, Report, SaleInput, SalesOut, StockOut,
} from './types'

export const NETWORK_ERROR = 'Не удалось связаться с сервером'

/** Error returned by the API (or a network failure when status === 0). */
export class ApiError extends Error {
  status: number
  code: string
  fields: Record<string, string>
  constructor(status: number, code: string, message: string, fields: Record<string, string> = {}) {
    super(message)
    this.status = status
    this.code = code
    this.fields = fields
  }
}

type Query = Record<string, string | number | null | undefined>

function qs(q: Query): string {
  const p = new URLSearchParams()
  for (const [k, v] of Object.entries(q)) if (v !== null && v !== undefined && v !== '') p.set(k, String(v))
  const s = p.toString()
  return s ? '?' + s : ''
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response
  try {
    res = await fetch(path, init)
  } catch (e) {
    if (e instanceof DOMException && e.name === 'AbortError') throw e
    throw new ApiError(0, 'network_error', NETWORK_ERROR)
  }
  let body: unknown = null
  try {
    body = await res.json()
  } catch {
    body = null
  }
  if (!res.ok) {
    const err = (body as { error?: { code?: string; message?: string; fields?: Record<string, string> } } | null)?.error
    throw new ApiError(res.status, err?.code ?? 'error', err?.message ?? `Ошибка сервера (${res.status})`, err?.fields ?? {})
  }
  return body as T
}

function post<T>(path: string, data: unknown): Promise<T> {
  return request<T>(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  })
}

export const api = {
  products: (s?: AbortSignal) => request<Product[]>('/api/products', { signal: s }),
  marketplaces: (s?: AbortSignal) => request<Marketplace[]>('/api/marketplaces', { signal: s }),
  bounds: (s?: AbortSignal) => request<Bounds>('/api/bounds', { signal: s }),
  report: (date_from: string, date_to: string, s?: AbortSignal) =>
    request<Report>('/api/report' + qs({ date_from, date_to }), { signal: s }),
  sales: (date_from: string, date_to: string, product_id?: number, marketplace_id?: number, s?: AbortSignal) =>
    request<SalesOut>('/api/sales' + qs({ date_from, date_to, product_id, marketplace_id }), { signal: s }),
  receipts: (date_from?: string, date_to?: string, s?: AbortSignal) =>
    request<ReceiptsOut>('/api/receipts' + qs({ date_from, date_to }), { signal: s }),
  stock: (as_of: string, s?: AbortSignal) => request<StockOut>('/api/stock' + qs({ as_of }), { signal: s }),
  addReceipt: (d: ReceiptInput) => post<{ id: number }>('/api/receipts', d),
  addSale: (d: SaleInput) => post<{ id: number }>('/api/sales', d),
}
