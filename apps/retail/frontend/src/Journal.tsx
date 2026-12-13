import { useEffect, useState } from 'react';
import { api, errorText, money, type Journal as Data, type State } from './api';
export default function Journal({
  state,
  version,
}: {
  state: State;
  version: number;
}) {
  const [store, setStore] = useState('');
  const [kind, setKind] = useState('');
  const [product, setProduct] = useState('');
  const [q, setQ] = useState('');
  const [start, setStart] = useState('0');
  const [end, setEnd] = useState('');
  const [page, setPage] = useState(1);
  const [limit, setLimit] = useState(25);
  const [data, setData] = useState<Data | null>(null);
  const [error, setError] = useState('');
  const [reload, setReload] = useState(0);
  useEffect(() => {
    let active = true;
    setError('');
    setData(null);
    const timer = window.setTimeout(() => {
      const params = new URLSearchParams({
        page: String(page),
        limit: String(limit),
        start: start || '0',
        end: end || String(state.day),
        q,
      });
      if (store) params.set('store_id', store);
      if (kind) params.set('kind', kind);
      if (product) params.set('product_id', product);
      void api<Data>('/operations?' + params)
        .then((d) => {
          if (active) setData(d);
        })
        .catch((e) => {
          if (active) setError(errorText(e));
        });
    }, 180);
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [
    store,
    kind,
    product,
    q,
    start,
    end,
    page,
    limit,
    version,
    reload,
    state.day,
  ]);
  return (
    <section>
      <div className="retail-section-heading">
        <h2>Журнал операций</h2>
        <span className="retail-pill">УЧЁТ В КОПЕЙКАХ</span>
      </div>
      <div className="retail-journal-filters">
        <label>
          Поиск по журналу
          <input
            value={q}
            placeholder="Товар, точка или событие"
            onChange={(e) => {
              setQ(e.target.value);
              setPage(1);
            }}
          />
        </label>
        <label>
          Магазин
          <select
            value={store}
            onChange={(e) => {
              setStore(e.target.value);
              setPage(1);
            }}
          >
            <option value="">Все точки</option>
            {state.stores.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          Тип операции
          <select
            value={kind}
            onChange={(e) => {
              setKind(e.target.value);
              setPage(1);
            }}
          >
            <option value="">Все операции</option>
            {Object.entries(state.types).map(([id, label]) => (
              <option key={id} value={id}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <label>
          Товар
          <select
            value={product}
            onChange={(e) => {
              setProduct(e.target.value);
              setPage(1);
            }}
          >
            <option value="">Все товары</option>
            {state.catalog.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          С игрового дня
          <input
            type="number"
            min={0}
            value={start}
            onChange={(e) => {
              setStart(e.target.value);
              setPage(1);
            }}
          />
        </label>
        <label>
          По игровой день
          <input
            type="number"
            min={0}
            value={end}
            placeholder={String(state.day)}
            onChange={(e) => {
              setEnd(e.target.value);
              setPage(1);
            }}
          />
        </label>
      </div>
      {error && (
        <div className="retail-error" role="alert">
          <p>{error}</p>
          <button onClick={() => setReload(reload + 1)}>
            Повторить загрузку журнала
          </button>
        </div>
      )}
      {!data ? (
        !error && <p role="status">Читаем журнал…</p>
      ) : (
        <>
          <div className="retail-period-totals">
            <span>
              Найдено: <b>{data.summary.count}</b>
            </span>
            <span>
              Изменение денег: <b>{money(data.summary.cash_delta)}</b>
            </span>
            <span>
              Игровой результат: <b>{money(data.summary.profit)}</b>
            </span>
          </div>
          <p className="retail-muted">
            Итоги относятся ко всем записям текущего фильтра, а не только к
            странице. Изъятия и переводы меняют деньги, но не прибыль; закупки
            превращают деньги в запас.
          </p>
          <div className="retail-table-wrap">
            <table className="retail-table retail-ledger">
              <thead>
                <tr>
                  <th>День / точка</th>
                  <th>Операция / товар</th>
                  <th>Количество</th>
                  <th>Деньги</th>
                  <th>Результат</th>
                  <th>Касса после</th>
                  <th>Подробности</th>
                </tr>
              </thead>
              <tbody>
                {data.rows.map((o) => (
                  <tr key={o.id}>
                    <td>
                      <strong>День {o.day}</strong>
                      <small>
                        {o.store_name} · #{o.id}
                      </small>
                    </td>
                    <td>
                      <strong>{state.types[o.type]}</strong>
                      <small>{o.product_name ?? '—'}</small>
                    </td>
                    <td>
                      {o.quantity || '—'}
                      {o.quantity_delta !== 0 && (
                        <small>Остаток: {o.stock_after}</small>
                      )}
                    </td>
                    <td
                      className={
                        o.amount < 0 ? 'retail-negative' : 'retail-positive'
                      }
                    >
                      {o.amount > 0 ? '+' : ''}
                      {money(o.amount)}
                    </td>
                    <td>{money(o.profit_delta)}</td>
                    <td>{money(o.cash_after)}</td>
                    <td>
                      <details>
                        <summary>{o.note}</summary>
                        <p>Группа {o.batch_id.slice(0, 8)}</p>
                        {o.unit_price > 0 && (
                          <p>Цена единицы: {money(o.unit_price)}</p>
                        )}
                        {o.metadata.automatic === true && (
                          <p>Сработала автоматизация</p>
                        )}
                        {typeof o.metadata.unserved === 'number' && (
                          <p>Незакрытый спрос: {o.metadata.unserved}</p>
                        )}
                        {typeof o.metadata.requested_quantity === 'number' && (
                          <p>
                            Запрошено автозаказом:{' '}
                            {o.metadata.requested_quantity}
                          </p>
                        )}
                        {typeof o.metadata.cost_of_goods === 'number' && (
                          <p>
                            Себестоимость: {money(o.metadata.cost_of_goods)}
                          </p>
                        )}
                        {typeof o.metadata.demand_factor === 'number' && (
                          <p>Поправка спроса: {o.metadata.demand_factor}%</p>
                        )}
                      </details>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {data.rows.length === 0 && (
            <p className="retail-empty">По выбранным условиям операций нет.</p>
          )}
          <div className="retail-pagination">
            <button disabled={page <= 1} onClick={() => setPage(page - 1)}>
              ← Назад
            </button>
            <span>
              Страница {page} из{' '}
              {Math.max(1, Math.ceil(data.summary.count / limit))}
            </span>
            <button
              disabled={page * limit >= data.summary.count}
              onClick={() => setPage(page + 1)}
            >
              Далее →
            </button>
            <label>
              На странице
              <select
                value={limit}
                onChange={(e) => {
                  setLimit(Number(e.target.value));
                  setPage(1);
                }}
              >
                {[10, 25, 50, 100].map((n) => (
                  <option key={n} value={n}>
                    {n}
                  </option>
                ))}
              </select>
            </label>
          </div>
        </>
      )}
      <details className="retail-reconcile">
        <summary>Сверить деньги и остатки с журналом</summary>
        <p
          className={
            state.reconciliation.matches ? 'retail-positive' : 'retail-negative'
          }
        >
          {state.reconciliation.matches
            ? 'Сверка пройдена: деньги, товары и личные изъятия совпадают с операциями.'
            : 'Обнаружено расхождение учёта.'}
        </p>
        <p>
          Кассы + запасы + личные изъятия ={' '}
          {money(state.reconciliation.assets + state.wallet)}. Начальный капитал
          + игровой результат ={' '}
          {money(state.reconciliation.capital_plus_profit)}.
        </p>
        <p>
          Личный кошелёк: {money(state.wallet)} · журнал изъятий:{' '}
          {money(state.reconciliation.ledger_withdrawn)}. Внутренние переводы в
          сумме дают ноль.
        </p>
        {state.reconciliation.stores.map((s) => (
          <div key={s.id}>
            <h3>{s.name}</h3>
            <p>
              Касса {money(s.cash)} · сумма проводок {money(s.ledger_cash)}
            </p>
            <ul>
              {s.stock.map((i) => (
                <li key={i.product_id}>
                  {i.name}: {i.actual} на полке / {i.expected} по журналу
                </li>
              ))}
            </ul>
          </div>
        ))}
        <p className="retail-muted">
          Сверка — за всю игру. Показатели периода выше учитывают фильтры.
        </p>
      </details>
    </section>
  );
}
