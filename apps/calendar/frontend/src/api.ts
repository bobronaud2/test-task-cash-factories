export const topics: Record<string, string> = {
  science: 'Наука и технологии',
  culture: 'Культура',
  sport: 'Спорт',
  travel: 'Путешествия',
  economy: 'Экономика',
  world: 'Мир',
  society: 'Общество',
  lifestyle: 'Образ жизни',
};

export async function api<T>(
  path: string,
  method = 'GET',
  body?: unknown,
): Promise<T> {
  const response = await fetch(`/api/calendar${path}`, {
    method,
    credentials: 'same-origin',
    cache: 'no-store',
    headers:
      body === undefined ? undefined : { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!response.headers.get('content-type')?.includes('application/json')) {
    throw new Error('Сервис временно недоступен. Попробуйте ещё раз.');
  }
  const data = await response.json();
  if (!response.ok) {
    const detail = data.detail;
    throw new Error(
      Array.isArray(detail)
        ? detail
            .map((item: { msg: string }) =>
              item.msg.replace('Value error, ', ''),
            )
            .join('. ')
        : typeof detail === 'string'
          ? detail
          : 'Не удалось выполнить действие. Попробуйте ещё раз.',
    );
  }
  return data as T;
}

let session: Promise<unknown> | undefined;
export function ensureSession() {
  session ??= api('/session', 'POST', {
    timezone:
      Intl.DateTimeFormat().resolvedOptions().timeZone || 'Europe/Moscow',
  }).catch((error: unknown) => {
    session = undefined;
    throw error;
  });
  return session;
}

export function localDate(value: string) {
  const [year, month, day] = value.split('-').map(Number);
  return new Date(year, month - 1, day, 12);
}
export function isoDate(date: Date) {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`;
}
export function validDate(value: string | null): value is string {
  if (
    !value ||
    !/^\d{4}-\d{2}-\d{2}$/.test(value) ||
    value < '1900-01-01' ||
    value > '2100-12-31'
  )
    return false;
  return isoDate(localDate(value)) === value;
}
export function shiftDay(value: string, offset: number) {
  const date = localDate(value);
  date.setDate(date.getDate() + offset);
  return isoDate(date);
}
export function formatDay(
  value: string,
  options: Intl.DateTimeFormatOptions = { day: 'numeric', month: 'long' },
) {
  return new Intl.DateTimeFormat('ru-RU', options).format(localDate(value));
}
export function number(value: number) {
  return new Intl.NumberFormat('ru-RU', {
    maximumFractionDigits: 2,
    signDisplay: 'exceptZero',
  }).format(value);
}
export function errorText(error: unknown) {
  return error instanceof TypeError
    ? 'Нет связи с приложением. Проверьте подключение и повторите.'
    : error instanceof Error
      ? error.message
      : 'Не удалось выполнить действие.';
}

export function todayInZone(timezone: string) {
  const parts = new Intl.DateTimeFormat('en-CA', {
    timeZone: timezone,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).formatToParts(new Date());
  const part = (type: string) =>
    parts.find((value) => value.type === type)!.value;
  return `${part('year')}-${part('month')}-${part('day')}`;
}
export function ageLabel(value: number | null) {
  if (value === null) return '';
  const tens = value % 100;
  const ones = value % 10;
  return `${value} ${tens >= 11 && tens <= 14 ? 'лет' : ones === 1 ? 'год' : ones >= 2 && ones <= 4 ? 'года' : 'лет'}`;
}
