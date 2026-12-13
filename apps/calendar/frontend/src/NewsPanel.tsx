import { useState } from 'react';
import { number, topics } from './api';
import type { News, Profile } from './types';

export function NewsPanel({
  news,
  loading,
  error,
  mode,
  busy,
  cooldown,
  profile,
  onMode,
  onRefresh,
  onRate,
  onReset,
  onProfile,
}: {
  news: News | null;
  loading: boolean;
  error: string;
  mode: 'live' | 'examples';
  busy: boolean;
  cooldown: number;
  profile: Profile;
  onMode: (mode: 'live' | 'examples') => void;
  onRefresh: () => void;
  onRate: (id: string, value: number) => void;
  onReset: () => void;
  onProfile: () => void;
}) {
  const [filter, setFilter] = useState('');
  const [limit, setLimit] = useState(6);
  const [explain, setExplain] = useState(false);
  const articles =
    news?.articles.filter((item) => !filter || item.topic === filter) ?? [];
  return (
    <section className="calendar-news" aria-labelledby="calendar-news-title">
      <div className="calendar-section-heading">
        <div>
          <span className="calendar-eyebrow">МИР ЗА ОКНОМ</span>
          <h2 id="calendar-news-title">
            Новости для вас
            <span className="calendar-live-dot" />
          </h2>
        </div>
        <button
          className="calendar-text-button"
          onClick={() => setExplain(!explain)}
          aria-expanded={explain}
        >
          {explain ? 'Скрыть объяснение ↑' : 'Как устроена моя лента ↗'}
        </button>
      </div>
      <div className="calendar-news-controls">
        <div className="calendar-segment" aria-label="Режим новостей">
          <button
            aria-pressed={mode === 'live'}
            disabled={busy}
            onClick={() => onMode('live')}
          >
            Сейчас
          </button>
          <button
            aria-pressed={mode === 'examples'}
            disabled={busy}
            onClick={() => onMode('examples')}
          >
            Примеры без сети
          </button>
        </div>
        {mode === 'live' && (
          <button
            className="calendar-text-button"
            disabled={loading || busy || cooldown > 0}
            onClick={onRefresh}
          >
            {loading
              ? 'Загружаем…'
              : cooldown > 0
                ? `Обновить через ${cooldown} с`
                : 'Обновить ↻'}
          </button>
        )}
      </div>
      {mode === 'examples' && (
        <p className="calendar-notice">
          Архив примеров: реальные публикации от 11–13 декабря 2026 года.
          Заголовки кратко пересказаны; оригиналы доступны по ссылкам. Это
          демонстрация, а не актуальная лента.
        </p>
      )}
      <div className="calendar-topic-filters" aria-label="Фильтр тем">
        <button
          aria-pressed={!filter}
          onClick={() => {
            setFilter('');
            setLimit(6);
          }}
        >
          Все темы
        </button>
        {Object.entries(topics).map(([id, label]) => (
          <button
            key={id}
            aria-pressed={filter === id}
            onClick={() => {
              setFilter(id);
              setLimit(6);
            }}
          >
            {label}
          </button>
        ))}
      </div>
      {explain && (
        <div className="calendar-adaptation">
          <div className="calendar-adaptation-heading">
            <div>
              <h3>Лента учится на ваших оценках</h3>
              <p>
                Интерес из профиля: +3. Каждая оценка: ±0,5 к теме, до ±2.
                Свежесть: от 0 до +1 за последние 72 часа.
              </p>
            </div>
            <button className="calendar-text-button" onClick={onProfile}>
              Изменить интересы ↗
            </button>
          </div>
          <div className="calendar-weight-grid">
            {Object.entries(topics).map(([id, label]) => {
              const weight = news?.adaptation.weights[id] ?? 0;
              return (
                <div key={id}>
                  <span>
                    {label}
                    {profile.interests.includes(id) && (
                      <small>ваш интерес +3</small>
                    )}
                  </span>
                  <strong className={weight < 0 ? 'calendar-negative' : ''}>
                    {number(weight)}
                  </strong>
                  <div className="calendar-weight-track">
                    <i
                      style={{
                        width: `${(Math.abs(weight) / 2) * 50}%`,
                        left:
                          weight < 0
                            ? `${50 - (Math.abs(weight) / 2) * 50}%`
                            : '50%',
                      }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
          <div className="calendar-adaptation-bottom">
            <p>
              Оценок в текущем периоде:{' '}
              <strong>{news?.adaptation.active_count ?? 0}</strong>. В архиве до
              сброса: {news?.adaptation.archived_count ?? 0}.
            </p>
            <button
              className="calendar-text-button"
              disabled={busy}
              onClick={onReset}
            >
              Сбросить обучение ↺
            </button>
          </div>
          {news?.adaptation.recent.length ? (
            <details className="calendar-feedback-history">
              <summary>Что изменило подборку</summary>
              <ul>
                {news.adaptation.recent.map((item, index) => (
                  <li key={index}>
                    <span>
                      {item.value > 0
                        ? '+0,5'
                        : item.value < 0
                          ? '−0,5'
                          : 'Оценка снята'}{' '}
                      · {topics[item.topic]}
                    </span>
                    {item.title}
                  </li>
                ))}
              </ul>
            </details>
          ) : (
            <p className="calendar-fineprint">
              Пока учитываются ваши интересы и свежесть. Оцените новость, чтобы
              изменить вес её темы.
            </p>
          )}
        </div>
      )}
      {mode === 'live' && news && (
        <details className="calendar-source-status">
          <summary>
            Источники:{' '}
            {
              news.sources.filter((source) => !source.error && !source.stale)
                .length
            }{' '}
            из {news.sources.length} обновлены <span>Проверить состояние</span>
          </summary>
          <ul>
            {news.sources.map((source) => (
              <li key={source.id}>
                <a href={source.url} target="_blank" rel="noopener noreferrer">
                  {source.name} ↗
                </a>
                <span>
                  {source.error ??
                    (source.updated_at
                      ? `Обновлено ${new Date(source.updated_at).toLocaleString('ru-RU', { timeZone: profile.timezone })}${source.stale ? ' · сохранённая копия' : ''}`
                      : 'Данных пока нет')}
                </span>
              </li>
            ))}
          </ul>
        </details>
      )}
      {mode === 'live' &&
        news?.sources.some((source) => source.error || source.stale) && (
          <p className="calendar-notice">
            Часть источников сейчас недоступна или требует обновления.
            Показываем доступные публикации и сохранённые копии с исходными
            датами.
          </p>
        )}
      {error && (
        <div className="calendar-error" role="alert">
          {error}{' '}
          <button className="calendar-text-button" onClick={onRefresh}>
            Повторить
          </button>
        </div>
      )}
      {loading && !news && (
        <div className="calendar-news-skeleton" role="status">
          Собираем вашу ленту из реальных источников…
          <div />
          <div />
          <div />
        </div>
      )}
      {!loading && !error && !articles.length && (
        <div className="calendar-empty">
          <span aria-hidden="true">↗</span>
          <h3>
            {filter
              ? 'В этой теме пока нет публикаций'
              : 'Новостям нужно немного времени'}
          </h3>
          <p>
            {filter
              ? 'Выберите другую тему или обновите источники.'
              : 'Обновите ленту или откройте примеры без сети, чтобы проверить персонализацию.'}
          </p>
        </div>
      )}
      <div className="calendar-news-grid" aria-busy={loading}>
        {articles.slice(0, limit).map((article, index) => (
          <article
            className={`calendar-news-card calendar-topic-${article.topic}`}
            key={article.id}
          >
            <div className="calendar-news-card-top">
              <span>{topics[article.topic]}</span>
              <span>{String(index + 1).padStart(2, '0')}</span>
            </div>
            <a href={article.url} target="_blank" rel="noopener noreferrer">
              <h3>{article.title}</h3>
              <span className="calendar-news-external" aria-hidden="true">
                ↗
              </span>
            </a>
            <p className="calendar-news-meta">
              {news?.sources.find((source) => source.id === article.source)
                ?.name ?? article.source}{' '}
              ·{' '}
              {new Date(article.published_at).toLocaleDateString('ru-RU', {
                day: 'numeric',
                month: 'short',
                hour: '2-digit',
                minute: '2-digit',
                timeZone: profile.timezone,
              })}
            </p>
            <details className="calendar-reason">
              <summary>
                Почему в моей ленте <span>{number(article.score)}</span>
              </summary>
              <p>
                {article.reason.interest
                  ? 'Совпадает с вашим интересом: +3.'
                  : 'Тема для знакомства: +0.'}{' '}
                Оценки темы: {number(article.reason.learned)}. Свежесть:{' '}
                {number(article.reason.freshness)}. Итог:{' '}
                {number(article.score)}.
              </p>
            </details>
            <div className="calendar-feedback">
              <span>Больше такого?</span>
              <button
                aria-label={`Интересно: ${article.title}`}
                aria-pressed={article.feedback === 1}
                disabled={busy || loading}
                onClick={() =>
                  onRate(article.id, article.feedback === 1 ? 0 : 1)
                }
              >
                Да <span aria-hidden="true">+</span>
              </button>
              <button
                aria-label={`Не интересно: ${article.title}`}
                aria-pressed={article.feedback === -1}
                disabled={busy || loading}
                onClick={() =>
                  onRate(article.id, article.feedback === -1 ? 0 : -1)
                }
              >
                Нет <span aria-hidden="true">−</span>
              </button>
            </div>
          </article>
        ))}
      </div>
      {articles.length > limit && (
        <button
          className="calendar-button calendar-button-secondary calendar-load-more"
          onClick={() => setLimit(limit + 6)}
        >
          Ещё новости <span aria-hidden="true">↓</span>
        </button>
      )}
    </section>
  );
}
