import { useEffect, useRef, useState } from 'react';
import {
  cents,
  errorText,
  money,
  rubles,
  type Perform,
  type Product,
  type Store,
} from './api';
export default function Stock({
  store,
  busy,
  perform,
}: {
  store: Store;
  busy: boolean;
  perform: Perform;
}) {
  const [q, setQ] = useState('');
  const [filter, setFilter] = useState('all');
  const [edit, setEdit] = useState<{
    product: Product;
    kind: 'purchase' | 'sale' | 'price' | 'rule';
  } | null>(null);
  const [quantity, setQuantity] = useState('10');
  const [price, setPrice] = useState('');
  const [threshold, setThreshold] = useState('5');
  const [target, setTarget] = useState('25');
  const [enabled, setEnabled] = useState(true);
  const [error, setError] = useState('');
  const input = useRef<HTMLInputElement>(null);
  useEffect(() => {
    setEdit(null);
    setQ('');
    setFilter('all');
  }, [store.id]);
  useEffect(() => {
    input.current?.focus();
  }, [edit]);
  const rows = store.products.filter(
    (p) =>
      p.name.toLocaleLowerCase('ru').includes(q.toLocaleLowerCase('ru')) &&
      (filter === 'all' ||
        (filter === 'empty' && p.quantity === 0) ||
        (filter === 'low' && p.quantity <= p.threshold) ||
        (filter === 'auto' && p.enabled)),
  );
  function open(product: Product, kind: NonNullable<typeof edit>['kind']) {
    setEdit({ product, kind });
    setQuantity(kind === 'sale' ? '1' : '10');
    setPrice(rubles(product.price));
    setThreshold(String(product.threshold));
    setTarget(String(product.target));
    setEnabled(!!product.enabled);
    setError('');
  }
  async function submit() {
    if (!edit) return;
    setError('');
    try {
      const base = {
        kind: edit.kind,
        store_id: store.id,
        product_id: edit.product.id,
      };
      await perform(
        edit.kind === 'price'
          ? { ...base, price: cents(price) }
          : edit.kind === 'rule'
            ? {
                ...base,
                enabled,
                threshold: Number(threshold),
                target: Number(target),
              }
            : { ...base, quantity: Number(quantity) },
        () => setEdit(null),
      );
    } catch (e) {
      setError(errorText(e));
    }
  }
  const labels = {
    purchase: 'Принять поставку',
    sale: 'Провести продажу',
    price: 'Изменить цену',
    rule: 'Настроить автозаказ',
  };
  return (
    <section>
      <div className="retail-section-heading">
        <h2>Полки и поставщики</h2>
        <span className="retail-pill">
          ЗАНЯТО {store.used} / {store.capacity}
        </span>
      </div>
      <div className="retail-toolbar">
        <label>
          Поиск товара
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Название товара"
          />
        </label>
        <label>
          Остатки
          <select value={filter} onChange={(e) => setFilter(e.target.value)}>
            <option value="all">Все товары</option>
            <option value="empty">Нет на полке</option>
            <option value="low">Ниже порога</option>
            <option value="auto">С автозаказом</option>
          </select>
        </label>
      </div>
      <div className="retail-table-wrap">
        <table className="retail-table">
          <thead>
            <tr>
              <th>Товар</th>
              <th>Остаток</th>
              <th>Закупка / цена</th>
              <th>Автозаказ</th>
              <th>Действия</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((p) => (
              <tr key={p.id}>
                <td>
                  <span
                    className={`retail-product-dot retail-pack-${p.color}`}
                  />
                  <strong>{p.name}</strong>
                </td>
                <td>
                  {p.quantity} <small>{p.unit}</small>
                </td>
                <td>
                  {money(p.cost)} <span className="retail-muted">/</span>{' '}
                  {money(p.price)}
                </td>
                <td>
                  {p.enabled ? `≤ ${p.threshold} → ${p.target}` : 'Выключен'}
                </td>
                <td>
                  <div className="retail-row-actions">
                    <button disabled={busy} onClick={() => open(p, 'purchase')}>
                      Закупить
                    </button>
                    <button
                      disabled={busy || p.quantity === 0}
                      onClick={() => open(p, 'sale')}
                    >
                      Продать
                    </button>
                    <button disabled={busy} onClick={() => open(p, 'price')}>
                      Цена
                    </button>
                    <button disabled={busy} onClick={() => open(p, 'rule')}>
                      Автозаказ
                    </button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {rows.length === 0 && (
        <p className="retail-empty">По этим условиям товаров нет.</p>
      )}
      {edit && (
        <form
          className="retail-product-editor"
          onSubmit={(e) => {
            e.preventDefault();
            void submit();
          }}
        >
          <div className="retail-section-heading">
            <h3>
              {labels[edit.kind]} · {edit.product.name}
            </h3>
            <button
              type="button"
              aria-label="Закрыть настройку товара"
              disabled={busy}
              onClick={() => setEdit(null)}
            >
              ×
            </button>
          </div>
          {error && (
            <p role="alert" className="retail-error">
              {error}
            </p>
          )}
          {edit.kind === 'price' ? (
            <label>
              Цена продажи, ₽
              <input
                ref={input}
                inputMode="decimal"
                value={price}
                disabled={busy}
                onChange={(e) => setPrice(e.target.value)}
              />
              <small>
                От {money(edit.product.cost)} до{' '}
                {money(edit.product.base_price * 3)}. Цена влияет на готовность
                покупателей купить.
              </small>
            </label>
          ) : edit.kind === 'rule' ? (
            <>
              <label className="retail-inline-check">
                <input
                  type="checkbox"
                  checked={enabled}
                  disabled={busy}
                  onChange={(e) => setEnabled(e.target.checked)}
                />
                Включить автозаказ
              </label>
              <div className="retail-form-grid">
                <label>
                  Заказывать при остатке ≤
                  <input
                    ref={input}
                    type="number"
                    min={0}
                    max={store.capacity - 1}
                    value={threshold}
                    disabled={busy}
                    onChange={(e) => setThreshold(e.target.value)}
                  />
                </label>
                <label>
                  Пополнить до
                  <input
                    type="number"
                    min={1}
                    max={store.capacity}
                    value={target}
                    disabled={busy}
                    onChange={(e) => setTarget(e.target.value)}
                  />
                </label>
              </div>
              <p className="retail-muted">
                Проверка в начале каждого дня после аренды. Если денег или места
                не хватит, заказ целиком пропускается с записью причины.
              </p>
            </>
          ) : (
            <label>
              Количество
              <input
                ref={input}
                type="number"
                min={1}
                max={
                  edit.kind === 'sale'
                    ? edit.product.quantity
                    : store.capacity - store.used
                }
                value={quantity}
                disabled={busy}
                onChange={(e) => setQuantity(e.target.value)}
              />
              <small>
                Сумма:{' '}
                {money(
                  Number(quantity || 0) *
                    (edit.kind === 'sale'
                      ? edit.product.price
                      : edit.product.cost),
                )}
                . Касса: {money(store.cash)}.
              </small>
            </label>
          )}
          <button className="retail-primary" disabled={busy}>
            {edit.kind === 'rule' ? 'Сохранить правило' : labels[edit.kind]}
          </button>
        </form>
      )}
      <p className="retail-footnote">
        Поставки оплачиваются сразу. Продажи возможны только при наличии товара.
        Цена закупки фиксирована; все цены и деньги здесь игровые.
      </p>
    </section>
  );
}
