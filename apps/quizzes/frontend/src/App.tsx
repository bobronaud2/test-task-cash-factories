import { useEffect, useState } from 'react';
import { Link, Route, Routes, useNavigate } from 'react-router-dom';
import { MissingPage } from '@portfolio/ui';
import {
  api,
  errorText,
  loadWorkspace,
  type Attempt,
  type Materials,
  type Topic,
  type TopicList,
  type Workspace,
} from './api';
import Editor from './Editor';
import Player from './Player';
import { ErrorNotice, Picture, Sources } from './Shared';
import './quizzes.css';

function Workshop() {
  const navigate = useNavigate();
  const [workspace, setWorkspace] = useState<Workspace | null>(null);
  const [topics, setTopics] = useState<TopicList | null>(null);
  const [mode, setMode] = useState<'live' | 'examples'>('live');
  const [selected, setSelected] = useState<Topic | null>(null);
  const [materials, setMaterials] = useState<Materials | null>(null);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState('');
  const [reload, setReload] = useState(0);
  const [retry, setRetry] = useState<(() => void) | null>(null);

  useEffect(() => {
    let active = true;
    loadWorkspace()
      .then((data) => {
        if (active) setWorkspace(data);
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
    setTopics(null);
    setSelected(null);
    setMaterials(null);
    setError('');
    setRetry(null);
    api<TopicList>(`/topics?mode=${mode}`)
      .then((data) => {
        if (active) setTopics(data);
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
  }, [mode, reload]);

  async function run(label: string, operation: () => Promise<void>) {
    setBusy(label);
    setError('');
    setRetry(null);
    setNotice('');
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
  }
  async function refresh() {
    await run('Загружаем рейтинг…', async () => {
      const data = await api<TopicList>('/topics/refresh', 'POST');
      setTopics(data);
      setSelected(null);
      setMaterials(null);
      if (data.source.error) throw new Error(data.source.error);
      if (!data.topics.length)
        setNotice(
          'Рейтинг пока пуст. Откройте примеры или повторите обновление через минуту.',
        );
    });
  }
  async function select(topic: Topic) {
    setSelected(topic);
    setMaterials(null);
    await run('Собираем факты и изображения…', async () => {
      try {
        setMaterials(
          await api<Materials>(
            `/materials?topic_id=${encodeURIComponent(topic.id)}`,
          ),
        );
      } catch {
        setMaterials(
          await api<Materials>('/materials/prepare', 'POST', {
            topic_id: topic.id,
          }),
        );
      }
    });
  }
  async function generate() {
    if (!selected) return;
    await run('Создаём пять выпусков…', async () => {
      await api('/batches', 'POST', { topic_id: selected.id });
      setWorkspace(await api<Workspace>('/workspace'));
      setNotice(
        'Пять опросников созданы. Откройте редактор и проверьте вопросы.',
      );
      document.getElementById('quizzes-library')?.scrollIntoView({
        behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches
          ? 'instant'
          : 'smooth',
      });
    });
  }
  const textCount =
    materials?.candidates.filter((q) => q.kind === 'text').length ?? 0;
  const imageCount =
    materials?.candidates.filter((q) => q.kind === 'image').length ?? 0;
  const state = workspace?.adaptation;
  return (
    <>
      <div className="quizzes-intro">
        <div>
          <span className="quizzes-kicker">ЛЮБОПЫТСТВО В ДЕЛЕ / 02</span>
          <h2>
            Большая тема.
            <br />
            <em>Пять поводов узнать больше.</em>
          </h2>
          <p>
            Найдите тему, проверьте факты и превратите их в маленькие открытия.
          </p>
        </div>
        <div className="quizzes-hero-art" aria-hidden="true">
          <span>?</span>
          <span>А</span>
          <span>Б</span>
          <span>✓</span>
          <small>ФАКТЫ → ИГРА</small>
        </div>
      </div>
      <div className="quizzes-steps">
        <span>
          <b>01</b> Найдите тему
        </span>
        <span>
          <b>02</b> Проверьте вопросы
        </span>
        <span>
          <b>03</b> Сыграйте
        </span>
      </div>
      {error && (
        <ErrorNotice error={error} retry={!busy && retry ? retry : undefined} />
      )}
      {(busy || notice) && (
        <p className="quizzes-notice" role="status">
          {busy || notice}
        </p>
      )}
      <div className="quizzes-workbench">
        <section aria-labelledby="quizzes-topics-title">
          <div className="quizzes-section-heading">
            <h2 id="quizzes-topics-title">Что сейчас интересно</h2>
            <span className="quizzes-pill">WIKIMEDIA</span>
          </div>
          <div
            className="quizzes-toolbar"
            role="group"
            aria-label="Источник тем"
          >
            <button
              aria-pressed={mode === 'live'}
              disabled={!!busy}
              onClick={() => setMode('live')}
            >
              Реальный рейтинг
            </button>
            <button
              aria-pressed={mode === 'examples'}
              disabled={!!busy}
              onClick={() => setMode('examples')}
            >
              Примеры без сети
            </button>
            {mode === 'live' && (
              <button disabled={!!busy} onClick={() => void refresh()}>
                Обновить ↻
              </button>
            )}
          </div>
          <p className="quizzes-muted quizzes-source-note">
            {mode === 'live'
              ? 'Популярность — просмотры статей русской Википедии за указанные сутки, а не рейтинг всего интернета.'
              : 'Сохранённые примеры реальных материалов. Просмотры исторические; тексты и изображения доступны для проверки по источникам.'}
          </p>
          {!topics ? (
            <p role="status">Загружаем темы…</p>
          ) : topics.topics.length === 0 ? (
            <div className="quizzes-empty">
              <span aria-hidden="true">↗</span>
              <h3>Начните с любопытства</h3>
              <p>
                Загрузите свежий рейтинг или попробуйте готовые примеры. Ключи и
                подписка не нужны.
              </p>
              <button
                className="quizzes-primary"
                disabled={!!busy}
                onClick={() =>
                  mode === 'live' ? void refresh() : setReload(reload + 1)
                }
              >
                Загрузить темы
              </button>
            </div>
          ) : (
            <div className="quizzes-topic-list">
              {topics.topics.map((topic) => (
                <button
                  className={`quizzes-topic ${selected?.id === topic.id ? 'quizzes-topic-active' : ''}`}
                  key={topic.id}
                  aria-pressed={selected?.id === topic.id}
                  disabled={!!busy || !workspace}
                  onClick={() => void select(topic)}
                >
                  <span className="quizzes-topic-rank">
                    {String(topic.rank).padStart(2, '0')}
                  </span>
                  <span>
                    <strong>{topic.title}</strong>
                    <small>
                      {topic.views.toLocaleString('ru-RU')} просмотров ·{' '}
                      {topic.period}
                    </small>
                  </span>
                  <span aria-hidden="true">↗</span>
                </button>
              ))}
            </div>
          )}
          {topics?.source.error && mode === 'live' && (
            <p className="quizzes-muted">{topics.source.error}</p>
          )}
        </section>
        <aside
          className="quizzes-materials"
          aria-labelledby="quizzes-materials-title"
        >
          <span className="quizzes-kicker">ОТ ИСТОЧНИКА К ВОПРОСУ</span>
          <h2 id="quizzes-materials-title">
            {selected ? selected.title : 'Сначала — факты'}
          </h2>
          {!selected ? (
            <>
              <div className="quizzes-material-symbol" aria-hidden="true">
                ✳
              </div>
              <p>
                Выберите тему слева. Здесь появятся исходные материалы и
                изображения, на которых основаны вопросы.
              </p>
              <div className="quizzes-mini-stats">
                <span>
                  <b>5</b> опросников
                </span>
                <span>
                  <b>2</b> механики
                </span>
              </div>
            </>
          ) : (
            <>
              <Sources
                sources={[
                  { title: 'Статья Википедии', url: selected.url, excerpt: '' },
                  {
                    title: `Рейтинг · ${selected.period}`,
                    url: selected.metric_url,
                    excerpt: `${selected.views.toLocaleString('ru-RU')} просмотров за сутки, место ${selected.rank}`,
                  },
                ]}
              />
              {materials && (
                <>
                  <p className="quizzes-muted">
                    {materials.mode === 'examples'
                      ? 'Сохранённый пример'
                      : 'Загружено'}{' '}
                    ·{' '}
                    {new Date(materials.fetched_at).toLocaleDateString('ru-RU')}
                  </p>
                  <p>{materials.article.excerpt}</p>
                  <div className="quizzes-mini-stats">
                    <span>
                      <b>{textCount}</b> текстовых фактов
                    </span>
                    <span>
                      <b>{imageCount}</b> изображений
                    </span>
                  </div>
                  <details>
                    <summary>Посмотреть материалы и лицензии</summary>
                    {materials.candidates.map((q) => (
                      <div className="quizzes-material-item" key={q.id}>
                        <Sources sources={q.sources ?? []} />
                        {q.media && <Picture media={q.media} reveal />}
                      </div>
                    ))}
                  </details>
                  <button
                    className="quizzes-primary"
                    disabled={!!busy}
                    onClick={() => void generate()}
                  >
                    Создать 5 опросников →
                  </button>
                  {(textCount < 8 || imageCount < 2) && (
                    <p className="quizzes-warning">
                      Материалов мало: нужны 8 текстовых вопросов и 2
                      изображения с лицензией. Обновите материалы или выберите
                      другую тему.
                    </p>
                  )}
                </>
              )}
              <button
                disabled={!!busy}
                onClick={() =>
                  void run('Обновляем материалы…', async () =>
                    setMaterials(
                      await api<Materials>('/materials/prepare', 'POST', {
                        topic_id: selected.id,
                      }),
                    ),
                  )
                }
              >
                Повторить загрузку материалов ↻
              </button>
            </>
          )}
          <p className="quizzes-footnote">
            Без языковой модели: вопросы строятся по описаниям и свойствам
            Wikidata, включая связанные статьи темы. Редактор проверяет факты
            перед игрой.
          </p>
        </aside>
      </div>
      <section
        className="quizzes-library"
        id="quizzes-library"
        aria-labelledby="quizzes-library-title"
      >
        <div className="quizzes-section-heading">
          <h2 id="quizzes-library-title">Ваша мастерская</h2>
          <span className="quizzes-muted">
            Сохраняется в этом браузерном профиле
          </span>
        </div>
        {!workspace ? (
          <p role="status">Открываем мастерскую…</p>
        ) : workspace.batches.length === 0 ? (
          <p className="quizzes-empty-small">
            Здесь появятся ваши выпуски. Выберите тему и создайте первую
            пятёрку.
          </p>
        ) : (
          workspace.batches.map((batch) => (
            <div className="quizzes-batch" key={batch.id}>
              <div className="quizzes-section-heading">
                <h3>{batch.topic.title}</h3>
                <small>
                  {batch.option_count} варианта в вопросе ·{' '}
                  {batch.topic.mode === 'examples'
                    ? 'пример'
                    : 'реальные материалы'}
                </small>
              </div>
              <div className="quizzes-quiz-grid">
                {batch.quizzes.map((quiz, i) => (
                  <article className="quizzes-quiz-card" key={quiz.id}>
                    <span className="quizzes-kicker">
                      ВЫПУСК / {String(i + 1).padStart(2, '0')}
                    </span>
                    <h4>{quiz.title}</h4>
                    <p>5 вопросов · текст + изображение</p>
                    <span className="quizzes-pill">
                      {quiz.status === 'ready' ? 'Готов' : 'Черновик'} · ред.{' '}
                      {quiz.revision}
                    </span>
                    <Link to={`editor/${quiz.id}`}>Открыть редактор ↗</Link>
                    <button
                      disabled={!!busy || quiz.status !== 'ready'}
                      onClick={() =>
                        void run('Открываем игру…', async () => {
                          const a = await api<Attempt>(
                            `/quizzes/${quiz.id}/attempts`,
                            'POST',
                          );
                          navigate(`/quizzes/play/${a.id}`);
                        })
                      }
                    >
                      Пройти →
                    </button>
                  </article>
                ))}
              </div>
            </div>
          ))
        )}
      </section>
      {workspace && (
        <div className="quizzes-bottom-grid">
          <section className="quizzes-panel">
            <span className="quizzes-kicker">ПОДСТРАИВАЕМ СЛОЖНОСТЬ</span>
            <h2>Следующая пятёрка — под вас</h2>
            <div className="quizzes-mini-stats">
              <span>
                <b>{state?.option_count}</b> варианта ответа
              </span>
              <span>
                <b>
                  {state?.accuracy == null
                    ? '—'
                    : `${Math.round(state.accuracy * 100)}%`}
                </b>{' '}
                верных ответов
              </span>
              <span>
                <b>{state?.attempt_count}</b> попыток в расчёте
              </span>
            </div>
            <p>{state?.reason}</p>
            <button
              disabled={!!busy}
              onClick={() =>
                void run('Сбрасываем адаптацию…', async () => {
                  await api('/adaptation/reset', 'POST');
                  setWorkspace(await api<Workspace>('/workspace'));
                  setNotice(
                    'Адаптация сброшена. Выпуски и результаты сохранены.',
                  );
                })
              }
            >
              Сбросить адаптацию
            </button>
          </section>
          <section className="quizzes-panel">
            <span className="quizzes-kicker">ВАШИ ОТКРЫТИЯ</span>
            <h2>История прохождений</h2>
            {workspace.attempts.length === 0 ? (
              <p>
                Пока нет попыток. Проверьте выпуск, отметьте его готовым и
                сыграйте.
              </p>
            ) : (
              <ul className="quizzes-history">
                {workspace.attempts.map((a) => (
                  <li key={a.id}>
                    <Link to={`play/${a.id}`}>
                      <span>
                        {a.title}
                        <small>Редакция {a.revision}</small>
                      </span>
                      <b>{a.completed ? `${a.score}/5 ↗` : 'Продолжить →'}</b>
                    </Link>
                  </li>
                ))}
              </ul>
            )}
            <details>
              <summary>Управление данными</summary>
              <p>
                Удаление затронет все выпуски, редакции, попытки и адаптацию
                только текущего браузерного профиля.
              </p>
              <button
                disabled={!!busy}
                onClick={() => {
                  if (
                    window.confirm(
                      'Удалить все ваши опросники и результаты? Это действие нельзя отменить.',
                    )
                  )
                    void run('Удаляем данные…', async () => {
                      await api('/workspace', 'DELETE');
                      setWorkspace(await api<Workspace>('/workspace'));
                      setNotice('Данные удалены. Можно начать заново.');
                    });
                }}
              >
                Удалить мои данные
              </button>
            </details>
          </section>
        </div>
      )}
    </>
  );
}

export default function App() {
  return (
    <div className="quizzes-app">
      <header className="quizzes-app-header">
        <Link to="/">← Все приложения</Link>
        <h1>
          Фабрика опросников<span aria-hidden="true">✳</span>
        </h1>
        <span>СОБИРАЙТЕ ЗНАНИЯ, ИГРАЯ</span>
      </header>
      <Routes>
        <Route index element={<Workshop />} />
        <Route path="editor/:quizId" element={<Editor />} />
        <Route path="play/:attemptId" element={<Player />} />
        <Route path="*" element={<MissingPage />} />
      </Routes>
    </div>
  );
}
