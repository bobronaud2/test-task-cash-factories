import { useEffect, useState } from 'react';
import { Link, Route, Routes } from 'react-router-dom';
import { MissingPage } from '@portfolio/ui';
import {
  api,
  errorText,
  loadWorkspace,
  statusLabels,
  type Action,
  type Adaptation,
  type Input,
  type Knowledge,
  type Observation,
  type SpeciesId,
  type Workspace,
} from './api';
import AnimalArt from './AnimalArt';
import Result, { SourceList } from './Result';
import './animals.css';

const empty: Input = { species: 'cat', signals: [], contexts: [], note: '' };
function Animals() {
  const [kb, setKb] = useState<Knowledge | null>(null);
  const [workspace, setWorkspace] = useState<Workspace | null>(null);
  const [draft, setDraft] = useState<Input>(empty);
  const [clientKey, setClientKey] = useState(() => crypto.randomUUID());
  const [observation, setObservation] = useState<Observation | null>(null);
  const [tab, setTab] = useState<
    'observe' | 'history' | 'adaptation' | 'sources'
  >('observe');
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const [retry, setRetry] = useState<(() => void) | null>(null);
  const [reload, setReload] = useState(0);
  const [notice, setNotice] = useState('');
  useEffect(() => {
    let active = true;
    Promise.all([api<Knowledge>('/knowledge'), loadWorkspace()])
      .then(([k, w]) => {
        if (active) {
          setKb(k);
          setWorkspace(w);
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
  const run: Action = async (label, operation) => {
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
  };
  const change = (next: Input) => {
    setDraft(next);
    setObservation(null);
    setClientKey(crypto.randomUUID());
    setError('');
    setRetry(null);
    setNotice('');
  };
  async function analyse() {
    await run('Сопоставляем признаки с правилами…', async () => {
      const result = await api<Observation>('/observations', 'POST', {
        ...draft,
        client_key: clientKey,
      });
      setObservation(result);
      setDraft(result.result.input);
      setClientKey(crypto.randomUUID());
      setWorkspace(await api<Workspace>('/workspace'));
      setNotice(
        'Наблюдение сохранено. Результат — гипотеза, которую можно сравнить с дальнейшим поведением.',
      );
    });
  }
  async function open(id: string) {
    await run('Открываем наблюдение…', async () => {
      const result = await api<Observation>(`/observations/${id}`);
      setObservation(result);
      setDraft(result.result.input);
      setClientKey(crypto.randomUUID());
      setTab('observe');
    });
  }
  function feedbackChanged(result: Observation, adaptation: Adaptation) {
    setObservation(result);
    setWorkspace((w) => (w ? { ...w, adaptation } : w));
    setNotice(
      'Отзыв сохранён. Личная поправка применяется к следующим наблюдениям; этот результат остаётся прежним.',
    );
  }
  if (!kb || !workspace)
    return (
      <div className="animals-app">
        <div className="animals-app-header">
          <h1>Переводчик животных</h1>
        </div>
        {error ? (
          <div className="animals-error" role="alert">
            <p>{error}</p>
            {retry && <button onClick={retry}>Повторить</button>}
          </div>
        ) : (
          <p className="animals-loading" role="status">
            Открываем базу наблюдений…
          </p>
        )}
      </div>
    );
  const selected = kb.species.find((s) => s.id === draft.species)!;
  const speciesLabel = (id: SpeciesId) =>
    kb.species.find((s) => s.id === id)!.label;
  const contextLabel = (key: string) =>
    key
      ? key
          .split(',')
          .map((id) => kb.contexts.find((c) => c.id === id)?.label ?? id)
          .join(' · ')
      : 'Контекст не указан';
  const tabs = {
    observe: 'Наблюдение',
    history: 'История',
    adaptation: 'Адаптация',
    sources: 'Источники и правила',
  } as const;
  return (
    <div className="animals-app">
      <header className="animals-app-header">
        <Link to="/">← Все приложения</Link>
        <h1>
          Переводчик животных <span aria-hidden="true">✳</span>
        </h1>
        <span>ЧУТЬ ЛУЧШЕ ПОНИМАТЬ ТЕХ, КТО РЯДОМ</span>
      </header>
      <div className="animals-intro">
        <div>
          <span className="animals-kicker">
            СИГНАЛЫ, КОНТЕКСТ, ОБЪЯСНЕНИЯ / 04
          </span>
          <h2>
            Меньше догадок.
            <br />
            <em>Больше наблюдений.</em>
          </h2>
          <p>
            Хвост, уши, движения. Соберём признаки вместе и посмотрим, какие
            объяснения у них могут быть.
          </p>
        </div>
        <div className="animals-hero-art" aria-hidden="true">
          <AnimalArt species="cat" />
          <AnimalArt species="dog" />
          <AnimalArt species="rabbit" />
          <span>Разные виды — разные сигналы</span>
        </div>
      </div>
      <nav className="animals-tabs" aria-label="Разделы переводчика">
        {Object.entries(tabs).map(([id, title]) => (
          <button
            key={id}
            aria-current={tab === id ? 'page' : undefined}
            onClick={() => setTab(id as typeof tab)}
          >
            {title}
            {id === 'history' && workspace.observations.length > 0 && (
              <small>{workspace.observations.length}</small>
            )}
          </button>
        ))}
      </nav>
      {error && (
        <div className="animals-error" role="alert">
          <p>{error}</p>
          {retry && !busy && <button onClick={retry}>Повторить</button>}
        </div>
      )}
      {(busy || notice) && (
        <p className="animals-notice" role="status">
          {busy || notice}
        </p>
      )}
      {tab === 'observe' && (
        <div className="animals-workbench">
          <section
            className="animals-observation"
            aria-labelledby="animals-input-title"
          >
            <div className="animals-section-title">
              <h2 id="animals-input-title">Что вы заметили?</h2>
              <span className="animals-pill">01 / НАБЛЮДЕНИЕ</span>
            </div>
            <div
              className="animals-species"
              role="group"
              aria-label="Вид животного"
            >
              {kb.species.map((s) => (
                <button
                  key={s.id}
                  aria-pressed={draft.species === s.id}
                  disabled={!!busy}
                  onClick={() => change({ ...empty, species: s.id })}
                >
                  <AnimalArt species={s.id} />
                  <strong>{s.label}</strong>
                  <small>{s.latin}</small>
                </button>
              ))}
            </div>
            <p className="animals-muted">
              {selected.description} Отмечайте признаки одного эпизода;
              неизвестное оставьте без отметки.
            </p>
            <div className="animals-examples">
              <span>Попробовать пример</span>
              {selected.examples.map((example) => (
                <button
                  key={example.title}
                  disabled={!!busy}
                  onClick={() =>
                    change({
                      species: selected.id,
                      signals: example.signals,
                      contexts: example.contexts,
                      note: example.note,
                    })
                  }
                >
                  {example.title} ↗
                </button>
              ))}
            </div>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                void analyse();
              }}
            >
              <fieldset disabled={!!busy}>
                <legend>
                  Наблюдаемые признаки <span>{draft.signals.length}</span>
                </legend>
                <div className="animals-checkbox-grid">
                  {selected.signals.map((s) => (
                    <label key={s.id}>
                      <input
                        type="checkbox"
                        checked={draft.signals.includes(s.id)}
                        onChange={(e) =>
                          change({
                            ...draft,
                            signals: e.target.checked
                              ? [...draft.signals, s.id]
                              : draft.signals.filter((id) => id !== s.id),
                          })
                        }
                      />
                      <span>{s.label}</span>
                    </label>
                  ))}
                </div>
              </fieldset>
              <fieldset disabled={!!busy}>
                <legend>
                  Обстоятельства <span>необязательно</span>
                </legend>
                <div className="animals-contexts">
                  {kb.contexts.map((c) => (
                    <label key={c.id}>
                      <input
                        type="checkbox"
                        checked={draft.contexts.includes(c.id)}
                        onChange={(e) =>
                          change({
                            ...draft,
                            contexts: e.target.checked
                              ? [...draft.contexts, c.id]
                              : draft.contexts.filter((id) => id !== c.id),
                          })
                        }
                      />
                      <span>{c.label}</span>
                    </label>
                  ))}
                </div>
              </fieldset>
              <label className="animals-note-label">
                Описание эпизода
                <textarea
                  rows={3}
                  maxLength={1500}
                  value={draft.note}
                  disabled={!!busy}
                  onChange={(e) => change({ ...draft, note: e.target.value })}
                  placeholder="Что было до сигнала и что произошло после?"
                />
              </label>
              <p className="animals-muted">
                Описание сохраняется как заметка. Для расчёта используются
                отмеченные признаки и обстоятельства; текст и аудио
                автоматически не распознаются.
              </p>
              <button
                className="animals-primary animals-analyse"
                disabled={!!busy}
              >
                Разобрать наблюдение →
              </button>
            </form>
          </section>
          {observation ? (
            <Result
              observation={observation}
              kb={kb}
              busy={!!busy}
              run={run}
              epoch={workspace.adaptation.epoch}
              onChange={feedbackChanged}
            />
          ) : (
            <aside className="animals-result-placeholder">
              <span className="animals-kicker">02 / ТРАКТОВКА</span>
              <div className="animals-placeholder-art" aria-hidden="true">
                <AnimalArt species={selected.id} />
                <span>?</span>
              </div>
              <h2>
                Один сигнал —<br />
                несколько объяснений
              </h2>
              <p>
                Здесь появятся гипотезы, альтернативы и основания. Неоднозначные
                сигналы не станут однозначным «переводом».
              </p>
              <div className="animals-mini-stats">
                <span>
                  <b>3</b> вида животных
                </span>
                <span>
                  <b>6</b> источников
                </span>
                <span>
                  <b>9</b> правил
                </span>
              </div>
              <p className="animals-footnote">
                Индекс согласованности — показатель прототипа, не научная
                вероятность и не диагноз. Все расчёты работают без ключей и
                платных сервисов.
              </p>
            </aside>
          )}
        </div>
      )}
      {tab === 'history' && (
        <section className="animals-section">
          <div className="animals-section-title">
            <h2>Дневник наблюдений</h2>
            <span className="animals-pill">СНИМКИ РЕЗУЛЬТАТОВ</span>
          </div>
          <p className="animals-muted">
            Сохраняются исходные признаки, контекст, версия правил и поправки на
            момент расчёта. Отзывы и сброс не пересчитывают прежние результаты.
          </p>
          {workspace.observations.length === 0 ? (
            <p className="animals-empty">
              Пока нет наблюдений. Выберите животное и отметьте то, что
              заметили.
            </p>
          ) : (
            <div className="animals-history">
              {workspace.observations.map((o) => (
                <button
                  key={o.id}
                  disabled={!!busy}
                  onClick={() => void open(o.id)}
                >
                  <AnimalArt species={o.species} />
                  <span>
                    <small>
                      {speciesLabel(o.species)} ·{' '}
                      {new Date(o.created_at).toLocaleString('ru-RU')}
                    </small>
                    <strong>{o.title}</strong>
                    <span>{statusLabels[o.status]}</span>
                  </span>
                  <b>{o.score === null ? '—' : `${o.score}/85`} ↗</b>
                </button>
              ))}
            </div>
          )}
        </section>
      )}
      {tab === 'adaptation' && (
        <section className="animals-section">
          <span className="animals-kicker">
            ОБРАТНАЯ СВЯЗЬ БЕЗ ПОДМЕНЫ ФАКТОВ
          </span>
          <h2>Подстраивается порядок, сохраняются основания</h2>
          <p>{workspace.adaptation.reason}</p>
          <div className="animals-mini-stats">
            <span>
              <b>{workspace.adaptation.feedback_count}</b> отзывов в расчёте
            </span>
            <span>
              <b>±6</b> предел поправки
            </span>
            <span>
              <b>0</b> начальная поправка
            </span>
          </div>
          {workspace.adaptation.weights.length === 0 ? (
            <p className="animals-empty">
              Активных поправок пока нет. Сопоставьте гипотезу с дальнейшим
              наблюдением и оставьте обоснованный отзыв.
            </p>
          ) : (
            <div className="animals-weights">
              {workspace.adaptation.weights.map((w) => (
                <article key={`${w.species}-${w.context_key}-${w.rule_id}`}>
                  <div>
                    <span className="animals-kicker">
                      {speciesLabel(w.species)}
                    </span>
                    <h3>{w.title}</h3>
                    <p>{contextLabel(w.context_key)}</p>
                    <small>
                      {w.count} отзывов · сумма голосов {w.votes}
                    </small>
                  </div>
                  <b>
                    {w.bonus > 0 ? '+' : ''}
                    {w.bonus}
                  </b>
                </article>
              ))}
            </div>
          )}
          <button
            disabled={!!busy}
            onClick={() =>
              void run('Сбрасываем личные поправки…', async () => {
                const a = await api<Adaptation>('/adaptation/reset', 'POST');
                setWorkspace({ ...workspace, adaptation: a });
                if (observation)
                  setObservation(
                    await api<Observation>(`/observations/${observation.id}`),
                  );
                setNotice(
                  'Поправки сброшены. История и прежние результаты сохранены; создайте новое наблюдение для сравнения.',
                );
              })
            }
          >
            Сбросить адаптацию
          </button>
          <h3>Последние обоснования</h3>
          {workspace.adaptation.recent.length === 0 ? (
            <p className="animals-muted">История обратной связи пока пуста.</p>
          ) : (
            <ul className="animals-feedback-history">
              {workspace.adaptation.recent.map((f, i) => (
                <li key={i}>
                  <small>
                    {speciesLabel(f.species)} ·{' '}
                    {f.epoch === workspace.adaptation.epoch
                      ? 'текущий период'
                      : 'архив до сброса'}{' '}
                    · {new Date(f.updated_at).toLocaleString('ru-RU')}
                  </small>
                  <p>{f.reason}</p>
                  <span>
                    {f.value > 0
                      ? 'Похоже на наблюдение'
                      : f.value < 0
                        ? 'Не похоже'
                        : 'Вклад отменён'}{' '}
                    · {contextLabel(f.context_key)}
                  </span>
                </li>
              ))}
            </ul>
          )}
          <p className="animals-footnote">
            Обоснование — запись наблюдателя, а не научная проверка.
            Неподдержанные гипотезы не получают поправок. Сброс сохраняет
            исходные данные; новый отзыв к старому наблюдению после сброса
            относится к новому периоду.
          </p>
        </section>
      )}
      {tab === 'sources' && (
        <section className="animals-section">
          <div className="animals-section-title">
            <h2>На что опирается трактовка</h2>
            <span className="animals-pill">БАЗА {kb.version}</span>
          </div>
          <p className="animals-muted">
            Это локальная подборка проверяемых руководств о поведении. Численные
            веса и формула — авторская эвристика прототипа, а не опубликованная
            модель точности.
          </p>
          {kb.species.map((s) => (
            <section className="animals-knowledge-species" key={s.id}>
              <h3>
                {s.label} · {s.latin}
              </h3>
              <SourceList
                sources={kb.sources.filter((source) =>
                  kb.rules.some(
                    (r) =>
                      r.species === s.id && r.source_ids.includes(source.id),
                  ),
                )}
              />
              {kb.rules
                .filter((r) => r.species === s.id)
                .map((rule) => (
                  <details key={rule.id}>
                    <summary>{rule.title}</summary>
                    <p>{rule.meaning}</p>
                    <p>
                      <strong>Поддерживающие признаки:</strong>{' '}
                      {Object.entries(rule.support)
                        .map(
                          ([id, value]) =>
                            `${s.signals.find((signal) => signal.id === id)!.label} (+${value})`,
                        )
                        .join(' · ')}
                    </p>
                    <p>
                      <strong>Противоречат:</strong>{' '}
                      {rule.against
                        .map(
                          (id) =>
                            s.signals.find((signal) => signal.id === id)!.label,
                        )
                        .join(' · ')}
                    </p>
                    <p>
                      <strong>Контексты:</strong>{' '}
                      {contextLabel(rule.contexts.join(','))}
                    </p>
                    <p className="animals-limitation">
                      {rule.limitation} {rule.scope}
                    </p>
                  </details>
                ))}
            </section>
          ))}
        </section>
      )}
      <details className="animals-data-settings">
        <summary>Хранение и удаление данных</summary>
        <p>
          Наблюдения и отзывы привязаны к cookie этого браузера и хранятся в
          отдельной SQLite-базе на сервере. Полное удаление очищает ваш профиль;
          сброс адаптации сохраняет дневник.
        </p>
        <button
          disabled={!!busy}
          onClick={() => {
            if (
              window.confirm(
                'Удалить все ваши наблюдения, отзывы и поправки? Это действие нельзя отменить.',
              )
            )
              void run('Удаляем данные профиля…', async () => {
                await api('/workspace', 'DELETE');
                setWorkspace(await api<Workspace>('/workspace'));
                setObservation(null);
                change(empty);
                setNotice('Данные удалены. Можно начать новый дневник.');
              });
          }}
        >
          Удалить мои данные
        </button>
      </details>
    </div>
  );
}
export default function App() {
  return (
    <Routes>
      <Route index element={<Animals />} />
      <Route path="*" element={<MissingPage />} />
    </Routes>
  );
}
