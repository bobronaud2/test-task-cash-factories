import { useEffect, useState } from 'react';
import { Link, Route, Routes } from 'react-router-dom';
import { MissingPage } from '@portfolio/ui';
import {
  api,
  errorText,
  startSession,
  type Article,
  type News,
  type State,
} from './api';
import {
  Adaptation,
  Life,
  Memory,
  NewsPanel,
  Person,
  type Action,
} from './Details';
import Chat from './Chat';
import './companion.css';

function Companion() {
  const [state, setState] = useState<State | null>(null);
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const [retry, setRetry] = useState<(() => void) | null>(null);
  const [reload, setReload] = useState(0);
  const [tab, setTab] = useState<
    'chat' | 'life' | 'memory' | 'news' | 'adaptation'
  >('chat');
  const [news, setNews] = useState<News | null>(null);
  const [newsMode, setNewsMode] = useState<'live' | 'examples'>('live');
  const [article, setArticle] = useState<Article | null>(null);
  useEffect(() => {
    let active = true;
    startSession()
      .then((s) => {
        if (active) setState(s);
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
  useEffect(() => {
    let active = true;
    setNews(null);
    api<News>(`/news?mode=${newsMode}`)
      .then((n) => {
        if (active) setNews(n);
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
  }, [newsMode, reload]);
  const run: Action = async (label, operation) => {
    setBusy(label);
    setError('');
    setRetry(null);
    try {
      await operation();
    } catch (e) {
      setError(errorText(e));
      setRetry(() => () => {
        void run(label, operation);
      });
    } finally {
      setBusy('');
    }
  };
  const pending =
    state?.messages.some((m) => m.role === 'user' && m.status === 'pending') ??
    false;
  const disabled = !!busy || pending;
  const props = state ? { state, busy: disabled, setState, run } : null;
  const tabs = {
    chat: 'Переписка',
    life: 'Её история',
    memory: 'Память о вас',
    news: 'Новости',
    adaptation: 'Наш темп',
  } as const;
  return (
    <div className="companion-app">
      <header className="companion-app-header">
        <Link to="/">← Все приложения</Link>
        <h1>
          Живой собеседник <span aria-hidden="true">✳</span>
        </h1>
        <span>РАЗГОВОР, КОТОРЫЙ ПРОДОЛЖАЕТСЯ</span>
      </header>
      {error && (
        <div className="companion-error" role="alert">
          <p>{error}</p>
          {retry && !busy && <button onClick={retry}>Повторить</button>}
        </div>
      )}
      {busy && (
        <p className="companion-notice" role="status">
          {busy}
        </p>
      )}
      {!state ? (
        <p className="companion-loading" role="status">
          Знакомимся с собеседником…
        </p>
      ) : (
        <>
          <div className="companion-mode-bar">
            <span>
              {state.mode === 'demo'
                ? 'Сценарный режим · без модели'
                : 'Свободный диалог · Ollama'}
            </span>
            <label>
              Способ ответа
              <select
                value={state.mode}
                disabled={disabled}
                onChange={(e) =>
                  void run('Меняем способ ответа…', async () =>
                    setState(
                      await api<State>('/mode', 'PUT', {
                        mode: e.target.value,
                      }),
                    ),
                  )
                }
              >
                <option value="demo">Сценарный — без настройки</option>
                <option
                  value="ollama"
                  disabled={!state.provider.ollama_configured}
                >
                  Ollama — локальная модель
                  {!state.provider.ollama_configured ? ' (не настроена)' : ''}
                </option>
              </select>
            </label>
          </div>
          <div className="companion-layout">
            <Person state={state} />
            <div className="companion-workspace">
              <nav className="companion-tabs" aria-label="Разделы собеседника">
                {Object.entries(tabs).map(([key, title]) => (
                  <button
                    key={key}
                    aria-current={tab === key ? 'page' : undefined}
                    onClick={() => setTab(key as typeof tab)}
                  >
                    {title}
                    {key === 'memory' && state.memories.length > 0 && (
                      <small>{state.memories.length}</small>
                    )}
                  </button>
                ))}
              </nav>
              <div className="companion-tab-content">
                {tab === 'chat' && (
                  <Chat
                    state={state}
                    busy={!!busy}
                    run={run}
                    setState={setState}
                    article={article}
                    clearArticle={() => setArticle(null)}
                  />
                )}
                {tab === 'life' && props && <Life {...props} />}
                {tab === 'memory' && props && <Memory {...props} />}
                {tab === 'adaptation' && props && <Adaptation {...props} />}
                {tab === 'news' && (
                  <NewsPanel
                    news={news}
                    mode={newsMode}
                    busy={disabled}
                    run={run}
                    setNews={setNews}
                    setMode={(mode) => {
                      setNewsMode(mode);
                      setError('');
                      setRetry(null);
                    }}
                    onDiscuss={(a) => {
                      setArticle(a);
                      setTab('chat');
                    }}
                  />
                )}
              </div>
            </div>
          </div>
          <details className="companion-data-settings">
            <summary>Хранение и удаление данных</summary>
            <p>
              Профиль привязан к cookie этого браузера. История, память и
              настройки хранятся в SQLite на сервере. Сброс адаптации сохраняет
              переписку и память; полное удаление очищает ваш профиль.
            </p>
            <button
              disabled={disabled}
              onClick={() => {
                if (
                  window.confirm(
                    'Удалить всю вашу переписку, память и историю персонажа? Это действие нельзя отменить.',
                  )
                )
                  void run('Удаляем профиль…', async () => {
                    await api('/session', 'DELETE');
                    setState(await api<State>('/session', 'POST'));
                    setArticle(null);
                  });
              }}
            >
              Удалить мои данные
            </button>
          </details>
        </>
      )}
    </div>
  );
}
export default function App() {
  return (
    <Routes>
      <Route index element={<Companion />} />
      <Route path="*" element={<MissingPage />} />
    </Routes>
  );
}
