// Tiny sanity check of the kopeck formatting algorithm (mirrors src/format.ts).
const THIN = ' '
function fmt(kop) {
  const neg = kop < 0
  const abs = Math.abs(kop)
  const rub = Math.floor(abs / 100)
  const rest = abs % 100
  const s = String(rub).replace(/\B(?=(\d{3})+(?!\d))/g, THIN)
  return (neg ? '−' : '') + s + (rest ? ',' + String(rest).padStart(2, '0') : '') + ' ₽'
}
const cases = [
  [690000, `6${THIN}900 ₽`],
  [150050, `1${THIN}500,50 ₽`],
  [-20000, '−200 ₽'],
  [5, '0,05 ₽'],
]
let bad = 0
for (const [k, e] of cases) if (fmt(k) !== e) { console.error('FAIL', k, fmt(k)); bad++ }
console.log(bad ? 'format check failed' : 'format check ok')
process.exit(bad ? 1 : 0)
