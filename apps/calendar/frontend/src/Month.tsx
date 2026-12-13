import { formatDay, isoDate, localDate } from './api';
import type { History } from './types';

export function Month({
  month,
  selected,
  today,
  history,
  onMonth,
  onSelect,
}: {
  month: string;
  selected: string;
  today: string;
  history: History | null;
  onMonth: (month: string) => void;
  onSelect: (date: string) => void;
}) {
  const first = localDate(month + '-01');
  const offset = (first.getDay() + 6) % 7;
  const total = new Date(
    first.getFullYear(),
    first.getMonth() + 1,
    0,
  ).getDate();
  function move(amount: number) {
    const date = localDate(month + '-01');
    date.setMonth(date.getMonth() + amount);
    onMonth(isoDate(date).slice(0, 7));
  }
  return (
    <section
      className="calendar-panel calendar-month"
      aria-label="Календарь привычек"
    >
      <header className="calendar-panel-heading">
        <h2>{formatDay(month + '-01', { month: 'long', year: 'numeric' })}</h2>
        <div className="calendar-navigation">
          <button
            className="calendar-icon-button"
            aria-label="Предыдущий месяц"
            disabled={month === '1900-01'}
            onClick={() => move(-1)}
          >
            ‹
          </button>
          <button
            className="calendar-icon-button"
            aria-label="Следующий месяц"
            disabled={month === '2100-12'}
            onClick={() => move(1)}
          >
            ›
          </button>
        </div>
      </header>
      <div className="calendar-weekdays" aria-hidden="true">
        {['пн', 'вт', 'ср', 'чт', 'пт', 'сб', 'вс'].map((day) => (
          <span key={day}>{day}</span>
        ))}
      </div>
      <div className="calendar-month-grid">
        {Array.from(
          { length: Math.ceil((total + offset) / 7) * 7 },
          (_, index) => {
            const day = index - offset + 1;
            if (day < 1 || day > total) return <span key={index} />;
            const value = `${month}-${String(day).padStart(2, '0')}`;
            const completed =
              history?.days.find((item) => item.date === value)?.completed ?? 0;
            return (
              <button
                key={index}
                className={`${selected === value ? 'calendar-selected' : ''} ${value === today ? 'calendar-today' : ''}`}
                aria-pressed={selected === value}
                aria-current={value === today ? 'date' : undefined}
                aria-label={`${formatDay(value)}. Выполнено привычек: ${completed}`}
                onClick={() => onSelect(value)}
              >
                <span>{day}</span>
                {completed > 0 && (
                  <i
                    aria-hidden="true"
                    style={{ opacity: Math.min(1, 0.4 + completed * 0.2) }}
                  />
                )}
              </button>
            );
          },
        )}
      </div>
      <div className="calendar-month-legend">
        <span>
          <i />
          Есть выполненные привычки
        </span>
        <button
          className="calendar-text-button"
          onClick={() => onSelect(today)}
        >
          Сегодня ↗
        </button>
      </div>
      <details className="calendar-history">
        <summary>
          История и архив{' '}
          <span>
            {history?.days.reduce((sum, day) => sum + day.completed, 0) ?? 0}{' '}
            отметок за месяц
          </span>
        </summary>
        <p>
          Зелёные точки показывают дни с выполненными привычками. Выберите день,
          чтобы увидеть его отметки.
        </p>
        {history?.archived.length ? (
          <ul>
            {history.archived.map((habit) => (
              <li key={habit.id}>
                <strong>{habit.title}</strong>
                <span>
                  В архиве с{' '}
                  {formatDay(habit.archived_on, {
                    day: 'numeric',
                    month: 'short',
                    year: 'numeric',
                  })}
                </span>
              </li>
            ))}
          </ul>
        ) : (
          <p>Архивных привычек пока нет.</p>
        )}
      </details>
    </section>
  );
}
