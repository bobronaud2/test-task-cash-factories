export interface Totals {
  operation_count: number;
  cash_delta: number;
  profit: number;
  revenue: number;
  purchases: number;
  rent: number;
  development: number;
  withdrawn: number;
  capital: number;
  transfers: number;
  cost_of_goods: number;
}
export interface Product {
  id: string;
  name: string;
  unit: string;
  cost: number;
  base_price: number;
  demand: number;
  level: number;
  color: string;
  quantity: number;
  price: number;
  enabled: number;
  threshold: number;
  target: number;
}
export interface Demand {
  product_id: string;
  name: string;
  factor: number;
  requested: number;
  sold: number;
  lost: number;
  total_requested: number;
  sku_count: number;
}
export interface Store {
  id: string;
  name: string;
  level: number;
  cash: number;
  products: Product[];
  totals: Totals;
  capacity: number;
  rent: number;
  used: number;
  inventory_value: number;
  withdraw_available: number;
  demand: Demand[];
}
export interface Report {
  days: number;
  epoch: number;
  visitors: number;
  sold_units: number;
  lost_units: number;
  auto_orders: number;
  auto_skips: number;
  closed_days: number;
  stores: {
    day: number;
    store_id: string;
    store_name: string;
    visitors: number;
    sold_units: number;
    lost_units: number;
    auto_orders: number;
    auto_skips: number;
    closed: boolean;
    customers: {
      name: string;
      product: string;
      requested: number;
      sold: number;
    }[];
  }[];
}
export interface State {
  day: number;
  stage: number;
  stage_name: string;
  wallet: number;
  epoch: number;
  cash: number;
  inventory_value: number;
  stores: Store[];
  totals: Totals;
  catalog: Product[];
  types: Record<string, string>;
  progress: {
    upgrade: {
      day_required: number;
      revenue_required: number;
      cost: number;
      eligible: boolean;
    };
    network: {
      day_required: number;
      revenue_required: number;
      cost: number;
      seed_cash: number;
      eligible: boolean;
    };
    max_stores: number;
  };
  last_report: Report | null;
  demand_rule: string;
  reconciliation: {
    matches: boolean;
    wallet_matches: boolean;
    wallet: number;
    ledger_withdrawn: number;
    assets: number;
    capital_plus_profit: number;
    equity_matches: boolean;
    transfers_match: boolean;
    stores: {
      id: string;
      name: string;
      cash: number;
      ledger_cash: number;
      cash_matches: boolean;
      stock: {
        product_id: string;
        name: string;
        actual: number;
        expected: number;
        matches: boolean;
      }[];
    }[];
  };
}
export interface Operation {
  id: number;
  store_id: string;
  store_name: string;
  day: number;
  type: string;
  product_id: string | null;
  product_name: string | null;
  quantity: number;
  quantity_delta: number;
  amount: number;
  unit_price: number;
  profit_delta: number;
  cash_after: number;
  stock_after: number | null;
  note: string;
  batch_id: string;
  metadata: Record<string, unknown>;
}
export interface Journal {
  rows: Operation[];
  summary: { count: number; cash_delta: number; profit: number };
  page: number;
  limit: number;
}
export interface Action {
  kind:
    | 'purchase'
    | 'sale'
    | 'price'
    | 'rule'
    | 'withdraw'
    | 'upgrade'
    | 'open_store'
    | 'transfer'
    | 'simulate'
    | 'reset_adaptation';
  store_id?: string;
  product_id?: string;
  quantity?: number;
  amount?: number;
  price?: number;
  enabled?: boolean;
  threshold?: number;
  target?: number;
  days?: number;
  destination_id?: string;
  name?: string;
}
export type Perform = (action: Action, after?: () => void) => Promise<void>;
export const money = (value: number) =>
  new Intl.NumberFormat('ru-RU', {
    style: 'currency',
    currency: 'RUB',
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
  }).format(value / 100);
export function cents(value: string): number {
  const match = /^(\d+)(?:[.,](\d{1,2}))?$/.exec(value.trim());
  if (!match)
    throw new Error(
      'Введите сумму в рублях: не более двух знаков после запятой.',
    );
  const result =
    Number(match[1]) * 100 + Number((match[2] ?? '').padEnd(2, '0'));
  if (!Number.isSafeInteger(result)) throw new Error('Слишком большая сумма.');
  return result;
}
export const rubles = (value: number) => (value / 100).toFixed(2);
let workspaceRequest: Promise<State> | undefined;
export function loadWorkspace(): Promise<State> {
  workspaceRequest ??= api<State>('/workspace').finally(() => {
    workspaceRequest = undefined;
  });
  return workspaceRequest;
}

export async function api<T>(
  path: string,
  method = 'GET',
  body?: unknown,
): Promise<T> {
  let response: Response;
  try {
    response = await fetch('/api/retail' + path, {
      method,
      credentials: 'same-origin',
      headers:
        body === undefined ? undefined : { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new Error(
      'Не удалось связаться с сервером. Повторите действие: принятые операции не будут продублированы.',
    );
  }
  let data;
  try {
    data = await response.json();
  } catch {
    throw new Error('Сервер недоступен. Повторите действие.');
  }
  if (!response.ok)
    throw new Error(
      typeof data.detail === 'string'
        ? data.detail
        : 'Проверьте поля: нужны целые количества и корректные суммы.',
    );
  return data as T;
}
export const errorText = (e: unknown) =>
  e instanceof Error ? e.message : 'Не удалось выполнить действие.';
