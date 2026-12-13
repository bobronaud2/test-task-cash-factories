import type { State, Store } from './api';
export default function ShopScene({
  state,
  store,
}: {
  state: State;
  store: Store;
}) {
  const report = state.last_report?.stores
    .filter((s) => s.store_id === store.id)
    .at(-1);
  return (
    <div className="retail-scene">
      <div className="retail-sky">
        <span className="retail-cloud" />
        <span className="retail-sun" />
        <small>
          ДЕНЬ {state.day} ·{' '}
          {store.level === 1 ? 'МАЛЕНЬКОЕ НАЧАЛО' : 'СВОЙ МАГАЗИН'}
        </small>
      </div>
      <div className="retail-street">
        <div className={`retail-shop retail-shop-level-${store.level}`}>
          <div className="retail-shop-sign">
            {store.name}
            <span>открыто для идей</span>
          </div>
          <div className="retail-awning">
            {Array.from({ length: 7 }, (_, i) => (
              <i key={i} />
            ))}
          </div>
          <div className="retail-shop-window">
            <div className="retail-shelf">
              {store.products.slice(0, 6).map((p) => (
                <span
                  key={p.id}
                  className={`retail-pack retail-pack-${p.color} ${p.quantity === 0 ? 'retail-pack-empty' : ''}`}
                  title={`${p.name}: ${p.quantity}`}
                >
                  <b>{p.name.slice(0, 1)}</b>
                </span>
              ))}
            </div>
            <div className="retail-vendor" aria-hidden="true">
              <i />
              <b />
            </div>
          </div>
          <div className="retail-shop-counter">
            <span>{store.used} товаров на полках</span>
            <strong>
              {state.stage === 3
                ? 'Часть вашей сети'
                : 'Хороший день для торговли'}
            </strong>
          </div>
        </div>
        <div
          className="retail-customers"
          aria-label="Покупатели последнего дня"
        >
          {(
            report?.customers.slice(0, 4) ?? [
              { name: 'Аня' },
              { name: 'Максим' },
              { name: 'Нина' },
            ]
          ).map((c, i) => (
            <div className={`retail-customer retail-customer-${i}`} key={i}>
              <i />
              <b />
              <span>{c.name}</span>
            </div>
          ))}
        </div>
        <div className="retail-tree" aria-hidden="true">
          ♣
        </div>
      </div>
      <p>
        {report
          ? `${report.visitors} покупателей · продано ${report.sold_units} ед. · не закрыто ${report.lost_units} ед. спроса`
          : 'Начните с поставки: выберите товар на вкладке «Полки».'}
      </p>
    </div>
  );
}
