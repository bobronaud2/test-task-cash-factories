import { useState } from 'react';
import {
  api,
  memoryLabels,
  styleLabels,
  type Article,
  type News,
  type State,
  type Style,
} from './api';
import Portrait from './Portrait';

export type Action = (
  label: string,
  operation: () => Promise<void>,
) => Promise<void>;
interface Props {
  state: State;
  busy: boolean;
  setState: (state: State) => void;
  run: Action;
}

export function Person({ state }: { state: State }) {
  return (
    <aside className="companion-person">
      <Portrait />
      <span className="companion-kicker">ВЫМЫШЛЕННЫЙ ПЕРСОНАЖ</span>
      <h2>
        {state.persona.name}
        <span>, {state.persona.age}</span>
      </h2>
      <p>{state.persona.occupation}</p>
      <p className="companion-location">
        ⌁ {state.persona.city}, {state.persona.country}
      </p>
      <div className="companion-mood">
        <span className="companion-mood-dot" />
        <div>
          <strong>{state.mood.label}</strong>
          <small>
            Настроение {state.mood.value > 0 ? '+' : ''}
            {state.mood.value} · энергия {state.mood.energy}/5
          </small>
        </div>
      </div>
      <div className="companion-tags">
        {state.persona.traits.map((t) => (
          <span key={t}>{t}</span>
        ))}
      </div>
      <details>
        <summary>Чуть больше обо мне</summary>
        <p>{state.persona.bio}</p>
        <h3>Маленькие привычки</h3>
        <ul>
          {state.persona.habits.map((h) => (
            <li key={h}>{h}</li>
          ))}
        </ul>
        <h3>Мои люди</h3>
        {state.persona.friends.map((f) => (
          <p key={f.name}>
            <strong>{f.name}.</strong> {f.description}
          </p>
        ))}
      </details>
      <p className="companion-footnote">{state.persona.boundaries}</p>
    </aside>
  );
}

export function Life({ state, busy, setState, run }: Props) {
  return (
    <section>
      <div className="companion-section-title">
        <h2>За кадром переписки</h2>
        <span className="companion-tag">ВЫМЫСЕЛ</span>
      </div>
      <p className="companion-muted">
        История развивается при визите в новый день UTC, по одному эпизоду. Для
        проверки можно перейти к следующему эпизоду вручную.
      </p>
      <div className="companion-timeline">
        {[...state.events].reverse().map((e) => (
          <article key={e.id}>
            <span className="companion-kicker">ЭПИЗОД {e.step} / 8</span>
            <h3>{e.title}</h3>
            <p>{e.body}</p>
            <div className="companion-cause">
              {e.mood_delta > 0 ? '+' : ''}
              {e.mood_delta} к настроению · {e.reason}
            </div>
          </article>
        ))}
      </div>
      <button
        disabled={busy || state.story_complete}
        onClick={() =>
          void run('Продолжаем историю…', async () =>
            setState(await api<State>('/story/advance', 'POST')),
          )
        }
      >
        {state.story_complete
          ? 'История выставки завершена'
          : 'Следующий эпизод →'}
      </button>
      <p className="companion-footnote">
        Ручной переход двигает вымышленную историю, а не реальные даты или
        новости. Уже случившиеся события остаются в памяти.
      </p>
    </section>
  );
}

export function Memory({ state, busy, setState, run }: Props) {
  const [kind, setKind] = useState('note');
  const [value, setValue] = useState('');
  return (
    <section>
      <div className="companion-section-title">
        <h2>Помнить важное</h2>
        <span className="companion-tag">О ВАС</span>
      </div>
      <p className="companion-muted">
        Явные фразы «Меня зовут…», «Я живу в…», «Я работаю…», «Я люблю…» и
        «Запомни: …» сохраняются автоматически. Остальное можно добавить здесь.
      </p>
      <form
        className="companion-memory-form"
        onSubmit={(e) => {
          e.preventDefault();
          void run('Сохраняем факт…', async () => {
            setState(await api<State>('/memory', 'PUT', { kind, value }));
            setValue('');
          });
        }}
      >
        <label>
          Что запомнить
          <select
            value={kind}
            disabled={busy}
            onChange={(e) => setKind(e.target.value)}
          >
            {Object.entries(memoryLabels).map(([k, label]) => (
              <option key={k} value={k}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <label>
          Факт
          <input
            value={value}
            maxLength={300}
            disabled={busy}
            onChange={(e) => setValue(e.target.value)}
            required
            placeholder="Например: люблю прогулки у воды"
          />
        </label>
        <button className="companion-primary" disabled={busy || !value.trim()}>
          Сохранить
        </button>
      </form>
      {state.memories.length === 0 ? (
        <div className="companion-empty">
          Пока чистая страница. Расскажите немного о себе — здесь появятся
          первые записи.
        </div>
      ) : (
        <ul className="companion-memories">
          {state.memories.map((m) => (
            <li key={m.id}>
              <div>
                <small>
                  {memoryLabels[m.kind] ?? m.kind} ·{' '}
                  {m.source_message_id ? 'из разговора' : 'добавлено вручную'}
                </small>
                <p>{m.value}</p>
              </div>
              <div>
                <button
                  disabled={busy}
                  onClick={() => {
                    setKind(m.kind);
                    setValue(m.value);
                    document
                      .querySelector<HTMLInputElement>(
                        '.companion-memory-form input',
                      )
                      ?.focus();
                  }}
                >
                  Изменить
                </button>
                <button
                  disabled={busy}
                  onClick={() =>
                    void run('Удаляем факт…', async () =>
                      setState(await api<State>(`/memory/${m.id}`, 'DELETE')),
                    )
                  }
                >
                  Забыть
                </button>
              </div>
            </li>
          ))}
        </ul>
      )}
      <p className="companion-footnote">
        «Забыть» удаляет запись из памяти, сохраняя исходную переписку. На
        каждый вид факта хранится одна актуальная запись; новое значение
        заменяет прежнее.
      </p>
    </section>
  );
}

export function Adaptation({ state, busy, setState, run }: Props) {
  return (
    <section>
      <h2>Наш темп разговора</h2>
      <div className="companion-stats">
        <span>
          <b>
            {state.adaptation.length}
            <small>/3</small>
          </b>
          Длина ответов
        </span>
        <span>
          <b>
            {state.adaptation.initiative}
            <small>/3</small>
          </b>
          Инициатива
        </span>
        <span>
          <b>{state.adaptation.feedback_count}</b>Ваших отзывов
        </span>
      </div>
      <p>{state.adaptation.reason}</p>
      <h3>Каким темам давать больше места</h3>
      <div className="companion-topic-weights">
        {Object.entries(state.adaptation.weights).map(([key, value]) => (
          <span key={key}>
            {state.topics[key]}{' '}
            <b>
              {value > 0 ? '+' : ''}
              {value}
            </b>
          </span>
        ))}
      </div>
      <p className="companion-muted">
        Используйте отзыв под ответом Миры. Он влияет на следующие ответы,
        сохраняя характер и биографию.
      </p>
      <h3>Последние изменения</h3>
      {state.adaptation.recent.length === 0 ? (
        <p className="companion-muted">Отзывы пока не поступали.</p>
      ) : (
        <ul>
          {[...state.adaptation.recent].reverse().map((r, i) => (
            <li key={i}>
              {styleLabels[r.style as Style]} · {state.topics[r.topic]}{' '}
              {r.topic_vote > 0 ? '+' : ''}
              {r.topic_vote}
            </li>
          ))}
        </ul>
      )}
      <button
        disabled={busy}
        onClick={() =>
          void run('Сбрасываем адаптацию…', async () =>
            setState(await api<State>('/adaptation/reset', 'POST')),
          )
        }
      >
        Сбросить адаптацию
      </button>
      <h3>Что изменило настроение</h3>
      <ul className="companion-causes">
        {state.messages
          .filter((m) => m.metadata.reason)
          .slice(-5)
          .reverse()
          .map((m) => (
            <li key={m.id}>
              {m.metadata.reason} → {m.metadata.mood_after}
            </li>
          ))}
      </ul>
      <p className="companion-footnote">
        Диапазон настроения −3…+3, энергии 1–5. Тёплые слова добавляют 1,
        тяжёлая тема уменьшает на 1; это реакция персонажа, а не оценка ваших
        чувств. Причины событий жизни показаны во вкладке истории.
      </p>
    </section>
  );
}

export function NewsPanel({
  news,
  mode,
  busy,
  run,
  setNews,
  setMode,
  onDiscuss,
}: {
  news: News | null;
  mode: 'live' | 'examples';
  busy: boolean;
  run: Action;
  setNews: (news: News) => void;
  setMode: (mode: 'live' | 'examples') => void;
  onDiscuss: (article: Article) => void;
}) {
  return (
    <section>
      <div className="companion-section-title">
        <h2>А за окном — настоящий мир</h2>
        <span className="companion-tag">ИСТОЧНИКИ</span>
      </div>
      <p className="companion-muted">
        Новости России — страны Миры. События из ленты не становятся событиями
        её личной жизни.
      </p>
      <div className="companion-toolbar">
        <button
          aria-pressed={mode === 'live'}
          disabled={busy}
          onClick={() => setMode('live')}
        >
          Реальная лента
        </button>
        <button
          aria-pressed={mode === 'examples'}
          disabled={busy}
          onClick={() => setMode('examples')}
        >
          Сохранённые примеры
        </button>
        {mode === 'live' && (
          <button
            disabled={busy}
            onClick={() =>
              void run('Загружаем новости…', async () => {
                const n = await api<News>('/news/refresh', 'POST');
                setNews(n);
                if (n.source.error) throw new Error(n.source.error);
              })
            }
          >
            Обновить ↻
          </button>
        )}
      </div>
      {news?.source.error && mode === 'live' && (
        <p role="alert" className="companion-error">
          {news.source.error}
        </p>
      )}
      {!news ? (
        <p role="status">Открываем ленту…</p>
      ) : news.articles.length === 0 ? (
        <p className="companion-empty">
          Обновите ленту или откройте сохранённые примеры. Источники могут быть
          временно недоступны.
        </p>
      ) : (
        <div className="companion-news-list">
          {news.articles.map((a) => (
            <article key={a.id}>
              <span className="companion-kicker">
                ЛЕНТА.РУ ·{' '}
                {a.mode === 'examples' ? 'АРХИВНЫЙ ПРИМЕР' : 'НОВОСТЬ'} ·{' '}
                {new Date(a.published_at).toLocaleDateString('ru-RU')}
              </span>
              <h3>{a.title}</h3>
              <p>{a.description}</p>
              <div>
                <a href={a.url} target="_blank" rel="noreferrer">
                  Открыть источник ↗
                </a>
                <button disabled={busy} onClick={() => onDiscuss(a)}>
                  Обсудить с Мирой →
                </button>
              </div>
            </article>
          ))}
        </div>
      )}
      <p className="companion-footnote">
        Сохранённые примеры — реальные публикации с датами и ссылками. Мира
        обсуждает только заголовок и выдержку, без выдуманных подробностей.
      </p>
    </section>
  );
}
