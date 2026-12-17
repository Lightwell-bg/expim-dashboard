// Formatting helpers. Money is integer kopecks; no float math.

const NBSP = ' '
const THIN = ' '
const MINUS = '−'

function groupThousands(n: number): string {
  const s = String(n)
  let out = ''
  for (let i = 0; i < s.length; i++) {
    if (i > 0 && (s.length - i) % 3 === 0) out += THIN
    out += s[i]
  }
  return out
}

/** Integer kopecks -> "1 500,50 ₽" (kopecks shown only when non-zero). */
export function formatRub(kop: number): string {
  const neg = kop < 0
  const abs = Math.abs(Math.trunc(kop))
  const rub = Math.floor(abs / 100)
  const rest = abs % 100
  let s = groupThousands(rub)
  if (rest !== 0) s += ',' + (rest < 10 ? '0' : '') + rest
  return (neg ? MINUS : '') + s + NBSP + '₽'
}

/** Integer with thousands grouping. */
export function formatInt(n: number): string {
  return (n < 0 ? MINUS : '') + groupThousands(Math.abs(Math.trunc(n)))
}

/** ISO YYYY-MM-DD -> DD.MM.YYYY by slicing (no Date object, no timezone shift). */
export function formatDate(iso: string): string {
  if (!/^\d{4}-\d{2}-\d{2}/.test(iso)) return iso
  return `${iso.slice(8, 10)}.${iso.slice(5, 7)}.${iso.slice(0, 4)}`
}

/** "23.33" -> "23,33%", null -> "—". */
export function formatMargin(m: string | null): string {
  if (m === null || m === undefined) return '—'
  return m.replace('.', ',').replace('-', MINUS) + '%'
}

/** CSS class for sign of a profit-like value. */
export function signClass(kop: number): string {
  return kop > 0 ? 'pos' : kop < 0 ? 'neg' : ''
}

/** Sign class based on a margin string. */
export function marginClass(m: string | null): string {
  if (m === null) return ''
  return m.startsWith('-') ? 'neg' : m === '0.00' || m === '0' ? '' : 'pos'
}
