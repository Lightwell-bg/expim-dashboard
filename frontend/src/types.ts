// API types. All *_kop values are integer kopecks.

export interface Product { id: number; name: string }
export interface Marketplace { id: number; code: string; name: string }
export interface Bounds { min_date: string | null; max_date: string | null }

export interface Metrics {
  sales_count: number
  qty: number
  revenue_kop: number
  cogs_kop: number
  commission_kop: number
  logistics_kop: number
  ads_kop: number
  expenses_kop: number
  profit_kop: number
  margin_pct: string | null
}

export type MetricsRow = Metrics & { id: number; name: string }

export interface StockProduct { product_id: number; product_name: string; qty: number; value_kop: number }
export interface StockBatch {
  receipt_id: number
  product_id: number
  product_name: string
  receipt_date: string
  received_qty: number
  unit_cost_kop: number
  remaining_qty: number
  value_kop: number
}
export interface StockOut {
  as_of: string
  total_qty: number
  total_value_kop: number
  by_product: StockProduct[]
  batches: StockBatch[]
}

export interface Period { date_from: string; date_to: string }

export interface Report {
  period: Period
  totals: Metrics
  by_product: MetricsRow[]
  by_marketplace: MetricsRow[]
  stock: StockOut
}

export interface Allocation {
  receipt_id: number
  receipt_date: string
  qty: number
  unit_cost_kop: number
  cost_kop: number
}

export interface SaleItem {
  id: number
  sale_date: string
  product_id: number
  product_name: string
  marketplace_id: number
  marketplace_code: string
  marketplace_name: string
  qty: number
  unit_price_kop: number
  revenue_kop: number
  cogs_kop: number
  commission_kop: number
  logistics_kop: number
  ads_kop: number
  expenses_kop: number
  profit_kop: number
  margin_pct: string | null
  allocations: Allocation[]
}
export interface SalesOut { period: Period; items: SaleItem[] }

export interface ReceiptItem {
  id: number
  receipt_date: string
  product_id: number
  product_name: string
  qty: number
  unit_cost_kop: number
  total_cost_kop: number
  current_remaining_qty: number
  current_remaining_value_kop: number
}
export interface ReceiptsOut { items: ReceiptItem[] }

export interface ReceiptInput { receipt_date: string; product_id: number; qty: number; unit_cost: string }
export interface SaleInput {
  sale_date: string
  product_id: number
  marketplace_id: number
  qty: number
  unit_price: string
  commission: string
  logistics: string
  ads: string
}

/** Filter for the sales list. */
export interface SalesFilter { kind: 'product' | 'marketplace'; id: number; name: string }
