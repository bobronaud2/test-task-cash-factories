import { useEffect, useState } from 'react';
import { Link, Route, Routes } from 'react-router-dom';
import { MissingPage } from '@portfolio/ui';
import {
  api,
  cents,
  errorText,
  loadWorkspace,
  money,
  type Action,
  type Perform,
  type State,
} from './api';
import ShopScene from './ShopScene';
import Stock from './Stock';
import Journal from './Journal';
import './retail.css';
function Retail() {
  const [state, setState] = useState<State | null>(null);
  const [selected, setSelected] = useState('');
  const [tab, setTab] = useState<'stock' | 'journal' | 'growth' | 'demand'>(
    'stock',
  );
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [retry, setRetry] = useState<(() => void) | null>(null);
  const [reload, setReload] = useState(0);
  const [version, setVersion] = useState(0);
  const [days, setDays] = useState(1);
  const [withdraw, setWithdraw] = useState('100');
  const [transfer, setTransfer] = useState('1000');
  const [destination, setDestination] = useState('');
  const [name, setName] = useState('Уголок на набережной');
  useEffect(() => {
    let active = true;
    void loadWorkspace()
      .then((s) => {
        if (active) {
          setState(s);
          setSelected((id) =>
            s.stores.some((shop) => shop.id === id) ? id : s.stores[0].id,
          );
          setError('');
        }
      })
      .catch((e) => {
        if (active) {
          setError(errorText(e));
          setRetry(() => () => setReload((v) => v + 1));
        }
      });
    return () => {
      active = false;
    };
  }, [reload]);
  const perform: Perform = async (action, after) => {
    const body = { ...action, client_key: crypto.randomUUID() };
    const run = async () => {
      setBusy(true);
      setError('');
      setRetry(null);
      setNotice('');
      try {
        const result = await api<{
          state: State;
          receipt: { message: string };
        }>('/actions', 'POST', body);
        setState(result.state);
        setVersion((v) => v + 1);
        setNotice(result.receipt.message);
        after?.();
      } catch (e) {
        setError(errorText(e));
        setRetry(() => () => {
          void run();
        });
      } finally {
        setBusy(false);
      }
    };
    await run();
  };
  function moneyAction(kind: 'withdraw' | 'transfer') {
    if (!shop) return;
    try {
      void perform(
        kind === 'withdraw'
          ? { kind, store_id: shop.id, amount: cents(withdraw) }
          : {
              kind,
              store_id: shop.id,
              destination_id: destination,
              amount: cents(transfer),
            },
      );
    } catch (e) {
      setError(errorText(e));
    }
  }
  const shop = state?.stores.find((s) => s.id === selected) ?? state?.stores[0];
  if (!state || !shop)
    return (
      <div className="retail-app">
        <h1>От ларька до торговой сети</h1>
        {error ? (
          <div className="retail-error" role="alert">
            <p>{error}</p>
            {retry && <button onClick={retry}>Повторить</button>}
          </div>
        ) : (
          <p className="retail-loading" role="status">
            Открываем ваш ларёк…
          </p>
        )}
      </div>
    );
  const tabs = {
    stock: 'Полки',
    journal: 'Журнал и сверка',
    growth: 'Развитие',
    demand: 'Покупательский спрос',
  } as const;
  const apply = (kind: Action['kind'], extra: Partial<Action> = {}) =>
    void perform({ kind, store_id: shop.id, ...extra });
  return (
    <div className="retail-app">
      <header className="retail-app-header">
        <Link to="/">← Все приложения</Link>
        <h1>
          От ларька до торговой сети <span aria-hidden="true">✳</span>
        </h1>
        <span>БОЛЬШОЕ НАЧИНАЕТСЯ С МАЛОГО</span>
      </header>
      <div className="retail-intro">
        <div>
          <span className="retail-kicker">СВОЁ ДЕЛО / 05</span>
          <h2>
            Маленький магазин.
            <br />
            <em>Большие планы.</em>
          </h2>
        </div>
        <div className="retail-game-stage">
          <span className="retail-pill">
            {state.stage_name} · день {state.day}
          </span>
          <p>
            Все деньги и события — игровые.
            <br />
            Партия сохраняется автоматически.
          </p>
        </div>
      </div>
      {error && (
        <div className="retail-error" role="alert">
          <p>{error}</p>
          {retry && !busy && <button onClick={retry}>Повторить</button>}
        </div>
      )}
      {(busy || notice) && (
        <p className="retail-notice" role="status">
          {busy ? 'Проводим операции и сохраняем игру…' : notice}
        </p>
      )}
      <section className="retail-kpis" aria-label="Показатели компании">
        <article>
          <span>Кассы компании</span>
          <strong>{money(state.cash)}</strong>
          <small>Точек: {state.stores.length}</small>
        </article>
        <article>
          <span>Выручка за игру</span>
          <strong>{money(state.totals.revenue)}</strong>
          <small>Без стартового капитала</small>
        </article>
        <article>
          <span>Игровой результат</span>
          <strong className={state.totals.profit < 0 ? 'retail-negative' : ''}>
            {money(state.totals.profit)}
          </strong>
          <small>После себестоимости и расходов</small>
        </article>
        <article>
          <span>Личный кошелёк</span>
          <strong>{money(state.wallet)}</strong>
          <small>Изъято из заработанного</small>
        </article>
      </section>
      <div className="retail-world">
        <div>
          <div className="retail-store-selector">
            <label>
              Ваша точка
              <select
                value={shop.id}
                disabled={busy}
                onChange={(e) => {
                  setSelected(e.target.value);
                  setDestination('');
                }}
              >
                {state.stores.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name} · {s.level === 1 ? 'ларёк' : 'магазин'}
                  </option>
                ))}
              </select>
            </label>
            <span>
              Касса: <b>{money(shop.cash)}</b> · аренда {money(shop.rent)}/день
            </span>
          </div>
          <ShopScene state={state} store={shop} />
        </div>
        <aside className="retail-day-panel">
          <span className="retail-kicker">СЛЕДУЮЩИЙ ХОД</span>
          <h3>Откроем двери?</h3>
          <p>
            Сначала аренда и автозаказы, затем покупатели. Один ход проходит
            сразу для всех ваших точек.
          </p>
          <label>
            Сколько игровых дней
            <select
              value={days}
              disabled={busy}
              onChange={(e) => setDays(Number(e.target.value))}
            >
              {[1, 3, 7, 30].map((n) => (
                <option key={n} value={n}>
                  {n} {n === 1 ? 'день' : 'дней'}
                </option>
              ))}
            </select>
          </label>
          <button
            className="retail-primary"
            disabled={busy}
            onClick={() => void perform({ kind: 'simulate', days })}
          >
            {days === 1
              ? 'Начать новый день →'
              : `Смоделировать ${days} дней →`}
          </button>
          <p className="retail-muted">
            Аренда сети за ход: до{' '}
            {money(state.stores.reduce((sum, s) => sum + s.rent, 0) * days)}.
            Проверьте запас и правила перед большим пакетом.
          </p>
          {state.last_report && (
            <div className="retail-last-report">
              <span>Последний ход · {state.last_report.days} дн.</span>
              <div>
                <b>{state.last_report.visitors}</b> покупателей
              </div>
              <div>
                <b>{state.last_report.sold_units}</b> ед. продано
              </div>
              <div>
                <b>{state.last_report.lost_units}</b> ед. спроса не закрыто
              </div>
              <small>
                Автозаказов: {state.last_report.auto_orders} · пропусков:{' '}
                {state.last_report.auto_skips} · закрытых дней точек:{' '}
                {state.last_report.closed_days}
              </small>
            </div>
          )}
        </aside>
      </div>
      <nav className="retail-tabs" aria-label="Разделы торговой игры">
        {Object.entries(tabs).map(([id, title]) => (
          <button
            key={id}
            aria-current={tab === id ? 'page' : undefined}
            onClick={() => setTab(id as typeof tab)}
          >
            {title}
          </button>
        ))}
      </nav>
      {tab === 'stock' && <Stock store={shop} busy={busy} perform={perform} />}
      {tab === 'journal' && <Journal state={state} version={version} />}
      {tab === 'growth' && (
        <section>
          <div className="retail-section-heading">
            <h2>От первой полки к своей сети</h2>
            <span className="retail-pill">ЭТАП {state.stage} / 3</span>
          </div>
          <div className="retail-growth-grid">
            <article className="retail-panel">
              <span className="retail-kicker">01 → 02 / МАГАЗИН</span>
              <h3>Больше места. Новые товары.</h3>
              <p>
                120 → 320 мест на полках, ещё три товара и больше покупателей.
                Аренда вырастет со 150 до 250 ₽ в день.
              </p>
              <ul>
                <li>
                  {state.day >= 3 ? '✓' : '○'} День {state.day} / 3
                </li>
                <li>
                  {state.totals.revenue >= 500000 ? '✓' : '○'} Выручка{' '}
                  {money(state.totals.revenue)} / 5 000 ₽
                </li>
                <li>Расширение: {money(state.progress.upgrade.cost)}</li>
              </ul>
              <button
                className="retail-primary"
                disabled={
                  busy ||
                  !state.progress.upgrade.eligible ||
                  shop.cash < state.progress.upgrade.cost
                }
                onClick={() => apply('upgrade')}
              >
                {state.stage >= 2
                  ? 'Магазин уже открыт'
                  : 'Расширить до магазина'}
              </button>
            </article>
            <article className="retail-panel">
              <span className="retail-kicker">02 → 03 / СЕТЬ</span>
              <h3>Ваше дело в новом районе</h3>
              <p>
                Новая точка с отдельной кассой, остатками и правилами. Можно
                открыть до трёх точек и переводить между ними деньги.
              </p>
              <ul>
                <li>{state.stage >= 2 ? '✓' : '○'} Открыть магазин</li>
                <li>
                  {state.day >= 7 ? '✓' : '○'} День {state.day} / 7
                </li>
                <li>
                  {state.totals.revenue >= 1500000 ? '✓' : '○'} Выручка{' '}
                  {money(state.totals.revenue)} / 15 000 ₽
                </li>
                <li>6 000 ₽ на открытие + 3 000 ₽ переводом в новую кассу</li>
              </ul>
              <label>
                Название новой точки
                <input
                  value={name}
                  maxLength={40}
                  disabled={busy}
                  onChange={(e) => setName(e.target.value)}
                />
              </label>
              <button
                className="retail-primary"
                disabled={
                  busy ||
                  !state.progress.network.eligible ||
                  shop.cash < 900000 ||
                  !name.trim()
                }
                onClick={() => apply('open_store', { name })}
              >
                Открыть новую точку
              </button>
            </article>
          </div>
          <div className="retail-growth-grid">
            <section className="retail-panel">
              <h3>Забрать часть заработанного</h3>
              <p>
                Из этой точки доступно {money(shop.withdraw_available)}.
                Учитываются прибыль компании, прибыль точки, прежние изъятия и
                касса. Стартовый капитал забрать нельзя.
              </p>
              <label>
                Забрать себе, ₽
                <input
                  inputMode="decimal"
                  value={withdraw}
                  disabled={busy}
                  onChange={(e) => setWithdraw(e.target.value)}
                />
              </label>
              <button
                disabled={busy || shop.withdraw_available === 0}
                onClick={() => moneyAction('withdraw')}
              >
                В личный кошелёк
              </button>
            </section>
            <section className="retail-panel">
              <h3>Перевод между кассами</h3>
              <p>
                Переводы не являются доходом или расходом компании. Две записи
                одной группы сохраняются вместе.
              </p>
              <label>
                Получатель
                <select
                  value={destination}
                  disabled={busy || state.stores.length < 2}
                  onChange={(e) => setDestination(e.target.value)}
                >
                  <option value="">Выберите другую точку</option>
                  {state.stores
                    .filter((s) => s.id !== shop.id)
                    .map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.name}
                      </option>
                    ))}
                </select>
              </label>
              <label>
                Сумма перевода, ₽
                <input
                  inputMode="decimal"
                  value={transfer}
                  disabled={busy}
                  onChange={(e) => setTransfer(e.target.value)}
                />
              </label>
              <button
                disabled={busy || !destination}
                onClick={() => moneyAction('transfer')}
              >
                Перевести
              </button>
            </section>
          </div>
        </section>
      )}
      {tab === 'demand' && (
        <section>
          <div className="retail-section-heading">
            <h2>Покупатели меняют привычки</h2>
            <span className="retail-pill">ПЕРИОД {state.epoch}</span>
          </div>
          <p>{state.demand_rule}</p>
          <p className="retail-muted">
            Таблица показывает поправки следующего дня для точки «{shop.name}».
            На протяжении одного дня они фиксированы. При смене цены шанс
            покупки тоже меняется; начальный уровень — примерно 85% при базовой
            цене.
          </p>
          <div className="retail-table-wrap">
            <table className="retail-table">
              <thead>
                <tr>
                  <th>Товар</th>
                  <th>Запрошено</th>
                  <th>Продано</th>
                  <th>Не закрыто</th>
                  <th>Вес следующего спроса</th>
                </tr>
              </thead>
              <tbody>
                {shop.demand.map((d) => (
                  <tr key={d.product_id}>
                    <td>{d.name}</td>
                    <td>{d.requested}</td>
                    <td>{d.sold}</td>
                    <td>{d.lost}</td>
                    <td>
                      <strong>{d.factor}%</strong>
                      <small>Исходно 100% · предел 75–135%</small>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <button
            disabled={busy}
            onClick={() => void perform({ kind: 'reset_adaptation' })}
          >
            Сбросить адаптацию спроса
          </button>
          <p className="retail-footnote">
            Сброс сохраняет игру, дневные отчёты и операции; начинается новый
            период спроса. Прошлые продажи сохраняют цену, себестоимость и
            использованную поправку.
          </p>
          {state.last_report && (
            <details>
              <summary>Что происходило в последнем пакете дней</summary>
              <p className="retail-muted">
                Последние 9 отчётов по точкам. Полный поток доступен в журнале.
              </p>
              {state.last_report.stores.map((r, i) => (
                <div className="retail-report-row" key={i}>
                  <strong>
                    День {r.day} · {r.store_name}
                  </strong>
                  <p>
                    {r.closed
                      ? 'Точка не открылась: не хватило денег на аренду.'
                      : `${r.visitors} покупателей, продано ${r.sold_units} ед., не закрыто ${r.lost_units} ед. спроса. Автозаказов ${r.auto_orders}, пропущено ${r.auto_skips}.`}
                  </p>
                </div>
              ))}
            </details>
          )}
        </section>
      )}
      <details className="retail-accounting">
        <summary>Как устроены деньги, результат и сохранение</summary>
        <p>
          Игровой результат = выручка − себестоимость проданного − аренда −
          развитие. Закупки увеличивают запас и уменьшают кассу; расход в
          результате возникает при продаже. Развитие списывается сразу. Личные
          изъятия и внутренние переводы не меняют прибыль.
        </p>
        <p>
          Касса = стартовый капитал + выручка − поставки − аренда − развитие −
          изъятия + входящие переводы − исходящие. Сверка доступна во вкладке
          журнала. Здесь нет налогов, зарплат, кредитов, порчи и переоценки
          товара.
        </p>
        <p>
          Прогресс хранится на сервере и привязан к cookie этого браузера. Все
          операции атомарны. Новая игра удаляет текущую партию и начинает с 15
          000 ₽.
        </p>
        <button
          disabled={busy}
          onClick={() => {
            if (
              window.confirm(
                'Удалить текущую игру, все магазины и операции? Новая игра начнётся с нуля.',
              )
            ) {
              setBusy(true);
              void api('/workspace', 'DELETE')
                .then(() => api<State>('/workspace'))
                .then((s) => {
                  setState(s);
                  setSelected(s.stores[0].id);
                  setTab('stock');
                  setVersion((v) => v + 1);
                  setNotice('Новая игра началась.');
                  setError('');
                  setRetry(null);
                })
                .catch((e) => {
                  setError(errorText(e));
                  setRetry(() => () => setReload((v) => v + 1));
                })
                .finally(() => setBusy(false));
            }
          }}
        >
          Начать новую игру
        </button>
      </details>
    </div>
  );
}
export default function App() {
  return (
    <Routes>
      <Route index element={<Retail />} />
      <Route path="*" element={<MissingPage />} />
    </Routes>
  );
}
