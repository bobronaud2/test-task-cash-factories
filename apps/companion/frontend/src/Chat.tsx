import { useEffect, useRef, useState } from 'react';
import { api, styleLabels, type Article, type State, type Style } from './api';
import type { Action } from './Details';

export default function Chat({
  state,
  busy,
  run,
  setState,
  article,
  clearArticle,
}: {
  state: State;
  busy: boolean;
  run: Action;
  setState: (state: State) => void;
  article: Article | null;
  clearArticle: () => void;
}) {
  const [text, setText] = useState('');
  const [draftKey, setDraftKey] = useState(() => crypto.randomUUID());
  useEffect(() => {
    setDraftKey(crypto.randomUUID());
  }, [article?.id]);
  const end = useRef<HTMLDivElement>(null);
  const pending = state.messages.some(
    (m) => m.role === 'user' && m.status === 'pending',
  );
  const latest = state.messages.at(-1)?.id;
  useEffect(() => {
    end.current?.scrollIntoView({ block: 'nearest', behavior: 'instant' });
  }, [latest]);
  useEffect(() => {
    const hasPending = state.messages.some(
      (m) => m.role === 'user' && m.status === 'pending',
    );
    if (!hasPending) return;
    const timer = window.setInterval(() => {
      void api<State>('/state')
        .then(setState)
        .catch(() => {});
    }, 3000);
    return () => window.clearInterval(timer);
  }, [state.messages, setState]);
  async function submit() {
    if (!text.trim()) return;
    const message = text;
    await run('Мира подбирает слова…', async () => {
      const next = await api<State>('/messages', 'POST', {
        client_key: draftKey,
        text: message,
        news_id: article?.id ?? null,
      });
      setState(next);
      setText('');
      setDraftKey(crypto.randomUUID());
      clearArticle();
    });
  }
  async function sendFeedback(
    id: string,
    patch: Partial<{ style: Style; topic_vote: number }>,
  ) {
    const current = {
      ...(state.messages.find((m) => m.id === id)?.feedback ?? {
        style: 'neutral' as Style,
        topic_vote: 0,
      }),
      ...patch,
    };
    await run('Подстраиваем разговор…', async () => {
      setState(await api<State>(`/messages/${id}/feedback`, 'PUT', current));
    });
  }
  return (
    <section className="companion-chat" aria-labelledby="companion-chat-title">
      <div className="companion-chat-heading">
        <div>
          <span className="companion-kicker">ЕСТЬ ВРЕМЯ ПОГОВОРИТЬ</span>
          <h2 id="companion-chat-title">
            У каждой беседы
            <br />
            <em>есть продолжение.</em>
          </h2>
        </div>
        <span className="companion-live-badge">
          {state.mode === 'demo' ? 'Сценарный режим' : 'Локальная модель'}
        </span>
      </div>
      <div
        className="companion-chat-log"
        role="log"
        aria-label="Переписка с Мирой"
        aria-live="polite"
      >
        {state.messages.map((m) => (
          <article
            key={m.id}
            className={`companion-message companion-message-${m.role} ${m.metadata.kind === 'story' ? 'companion-story-message' : ''}`}
          >
            <div className="companion-message-label">
              <strong>{m.role === 'user' ? 'Вы' : 'Мира'}</strong>
              <span>
                {m.metadata.kind === 'story'
                  ? 'Эпизод вымышленной истории'
                  : new Date(m.created_at).toLocaleTimeString('ru-RU', {
                      hour: '2-digit',
                      minute: '2-digit',
                    })}
              </span>
              {m.metadata.kind === 'reply' && (
                <span>
                  {m.metadata.mode === 'demo' ? 'Сценарий' : 'Ollama'}
                </span>
              )}
            </div>
            <p>{m.content}</p>
            {m.metadata.article && (
              <a
                className="companion-message-source"
                href={m.metadata.article.url}
                target="_blank"
                rel="noreferrer"
              >
                {m.metadata.article.mode === 'examples'
                  ? 'Архивная публикация'
                  : 'Источник'}{' '}
                · Лента.ру ↗
              </a>
            )}
            {m.metadata.kind === 'reply' && (
              <details className="companion-feedback">
                <summary>Настроить следующий ответ</summary>
                <div className="companion-feedback-controls">
                  <label>
                    Стиль
                    <select
                      aria-label="Стиль ответа"
                      value={m.feedback?.style ?? 'neutral'}
                      disabled={busy || pending}
                      onChange={(e) =>
                        void sendFeedback(m.id, {
                          style: e.target.value as Style,
                        })
                      }
                    >
                      {Object.entries(styleLabels).map(([value, label]) => (
                        <option key={value} value={value}>
                          {label}
                        </option>
                      ))}
                    </select>
                  </label>
                  <div role="group" aria-label="Интерес к теме">
                    <button
                      disabled={busy || pending}
                      aria-pressed={m.feedback?.topic_vote === 1}
                      onClick={() =>
                        void sendFeedback(m.id, {
                          topic_vote: m.feedback?.topic_vote === 1 ? 0 : 1,
                        })
                      }
                    >
                      Больше этой темы
                    </button>
                    <button
                      disabled={busy || pending}
                      aria-pressed={m.feedback?.topic_vote === -1}
                      onClick={() =>
                        void sendFeedback(m.id, {
                          topic_vote: m.feedback?.topic_vote === -1 ? 0 : -1,
                        })
                      }
                    >
                      Меньше этой темы
                    </button>
                  </div>
                </div>
                <p className="companion-muted">
                  При ответе: длина {m.metadata.adaptation?.length}/3,
                  инициатива {m.metadata.adaptation?.initiative}/3.{' '}
                  {m.metadata.reason}
                </p>
              </details>
            )}
            {m.role === 'user' && m.status === 'failed' && (
              <div className="companion-send-error" role="alert">
                <p>{m.error}</p>
                <button
                  disabled={busy || pending}
                  onClick={() =>
                    void run('Повторяем ответ…', async () =>
                      setState(
                        await api<State>(`/turns/${m.turn_id}/retry`, 'POST'),
                      ),
                    )
                  }
                >
                  Повторить ответ
                </button>
              </div>
            )}
            {m.role === 'user' && m.status === 'pending' && (
              <p className="companion-muted" role="status">
                Мира отвечает… Сообщение уже сохранено.
              </p>
            )}
          </article>
        ))}
        <div ref={end} />
      </div>
      {article && (
        <div className="companion-selected-news">
          <div>
            <small>
              ОБСУЖДАЕМ{' '}
              {article.mode === 'examples' ? 'АРХИВНУЮ ПУБЛИКАЦИЮ' : 'НОВОСТЬ'}
            </small>
            <p>{article.title}</p>
          </div>
          <button
            aria-label="Убрать выбранную новость"
            disabled={busy}
            onClick={clearArticle}
          >
            ×
          </button>
        </div>
      )}
      <div className="companion-suggestions">
        {[
          'Что нового у Ники?',
          'Что ты помнишь обо мне?',
          'Сегодня я устал.',
        ].map((value) => (
          <button
            key={value}
            disabled={busy || pending}
            onClick={() => {
              setText(value);
              setDraftKey(crypto.randomUUID());
            }}
          >
            {value}
          </button>
        ))}
      </div>
      <form
        className="companion-composer"
        onSubmit={(e) => {
          e.preventDefault();
          void submit();
        }}
      >
        <label htmlFor="companion-message-input">Ваше сообщение</label>
        <textarea
          id="companion-message-input"
          rows={3}
          maxLength={2000}
          value={text}
          disabled={busy || pending}
          placeholder={
            state.mode === 'demo'
              ? 'Например: Меня зовут Алексей. Я люблю книги.'
              : 'О чём хочется поговорить?'
          }
          onChange={(e) => {
            setText(e.target.value);
            setDraftKey(crypto.randomUUID());
          }}
        />
        <div>
          <span>{text.length}/2000 · ответы сохраняются на сервере</span>
          <button
            className="companion-primary"
            disabled={busy || pending || !text.trim()}
          >
            Отправить ↗
          </button>
        </div>
      </form>
      <p className="companion-footnote">
        {state.mode === 'demo'
          ? state.provider.demo_note
          : `Ответы создаёт локальная модель ${state.provider.model}. Она может ошибаться; сверяйте новости с источником.`}
      </p>
    </section>
  );
}
