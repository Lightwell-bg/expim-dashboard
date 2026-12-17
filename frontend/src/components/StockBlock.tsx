import type { Report } from '../types'
import { formatDate, formatInt, formatRub } from '../format'
import { Async, Section, TableWrap } from './common'
import type { Remote } from '../hooks'

export function StockBlock(props: { report: Remote<Report> }) {
  const asOf = props.report.data?.stock.as_of
  return (
    <Section id="stock" title={asOf ? `Остатки на ${formatDate(asOf)}` : 'Остатки'}>
      <Async remote={props.report}>
        {(r) => {
          const s = r.stock
          if (s.batches.length === 0 && s.by_product.length === 0) return <p className="muted">На эту дату остатков нет</p>
          return (
            <>
              <div className="subblock">
                <h3>По товарам</h3>
                <TableWrap>
                  <table>
                    <thead>
                      <tr>
                        <th>Товар</th>
                        <th className="num">Кол-во</th>
                        <th className="num">Стоимость</th>
                      </tr>
                    </thead>
                    <tbody>
                      {s.by_product.map((p) => (
                        <tr key={p.product_id}>
                          <td>{p.product_name}</td>
                          <td className="num">{formatInt(p.qty)}</td>
                          <td className="num">{formatRub(p.value_kop)}</td>
                        </tr>
                      ))}
                    </tbody>
                    <tfoot>
                      <tr>
                        <td>Итого</td>
                        <td className="num">{formatInt(s.total_qty)}</td>
                        <td className="num">{formatRub(s.total_value_kop)}</td>
                      </tr>
                    </tfoot>
                  </table>
                </TableWrap>
              </div>
              <div className="subblock">
                <h3>По партиям</h3>
                <TableWrap>
                  <table>
                    <thead>
                      <tr>
                        <th>Товар</th>
                        <th>Партия от</th>
                        <th className="num">Получено</th>
                        <th className="num">Остаток</th>
                        <th className="num">Цена</th>
                        <th className="num">Стоимость</th>
                      </tr>
                    </thead>
                    <tbody>
                      {s.batches.map((b) => (
                        <tr key={b.receipt_id}>
                          <td>{b.product_name}</td>
                          <td>{formatDate(b.receipt_date)}</td>
                          <td className="num">{formatInt(b.received_qty)}</td>
                          <td className="num">{formatInt(b.remaining_qty)}</td>
                          <td className="num">{formatRub(b.unit_cost_kop)}</td>
                          <td className="num">{formatRub(b.value_kop)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </TableWrap>
              </div>
            </>
          )
        }}
      </Async>
    </Section>
  )
}
