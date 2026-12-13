import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, Route, Routes, useSearchParams } from 'react-router-dom';
import { MissingPage } from '@portfolio/ui';
import {
  api,
  ageLabel,
  ensureSession,
  errorText,
  formatDay,
  isoDate,
  shiftDay,
  validDate,
} from './api';
import { ConfirmDialog, HabitDialog, ProfileDialog } from './Dialogs';
import { Month } from './Month';
import { NewsPanel } from './NewsPanel';
import { Rituals } from './Rituals';
import type { Day, Habit, History, News, Profile } from './types';
import './calendar.css';

type Modal =
  | { kind: 'profile' | 'reset' }
  | { kind: 'habit'; habit?: Habit }
  | { kind: 'archive'; habit: Habit };

function Dashboard() {
  const [params, setParams] = useSearchParams();
  const [profile, setProfile] = useState<Profile | null>(null);
  const [boot, setBoot] = useState(0);
  const [bootError, setBootError] = useState('');
  const selected = validDate(params.get('date'))
    ? params.get('date')!
    : (profile?.today ?? isoDate(new Date()));
  const [month, setMonth] = useState(selected.slice(0, 7));
  const [day, setDay] = useState<Day | null>(null);
  const [history, setHistory] = useState<History | null>(null);
  const [dayError, setDayError] = useState('');
  const [revision, setRevision] = useState(0);
  const mode = params.get('feed') === 'examples' ? 'examples' : 'live';
  function setMode(value: 'live' | 'examples') {
    setParams((current) => {
      const next = new URLSearchParams(current);
      next.set('feed', value);
      return next;
    });
  }
  const [news, setNews] = useState<News | null>(null);
  const [newsLoading, setNewsLoading] = useState(false);
  const [newsError, setNewsError] = useState('');
  const [newsReceived, setNewsReceived] = useState(0);
  const [clock, setClock] = useState(Date.now());
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [modal, setModal] = useState<Modal | null>(null);
  const newsSequence = useRef(0);
  const interests = profile?.interests.join(',');
  const cooldown = Math.max(
    0,
    Math.max(0, ...(news?.sources.map((source) => source.retry_after) ?? [])) -
      Math.floor((clock - newsReceived) / 1000),
  );

  useEffect(() => {
    let active = true;
    setBootError('');
    ensureSession()
      .then(() => api<Profile>('/profile'))
      .then((value) => {
        if (!active) return;
        setProfile(value);
        if (!validDate(params.get('date'))) {
          if (params.get('date'))
            setNotice(
              'Некорректная дата в ссылке: показываем сегодняшний день.',
            );
          setParams(
            (current) => {
              const next = new URLSearchParams(current);
              next.set('date', value.today);
              return next;
            },
            { replace: true },
          );
        }
        if (!value.birth_date) setModal({ kind: 'profile' });
      })
      .catch((error: unknown) => {
        if (active) setBootError(errorText(error));
      });
    return () => {
      active = false;
    };
  }, [boot]);

  useEffect(() => {
    setMonth(selected.slice(0, 7));
  }, [selected]);
  useEffect(() => {
    if (!profile) return;
    let active = true;
    setDay((current) => (current?.date === selected ? current : null));
    setDayError('');
    api<Day>(`/day?date=${selected}`)
      .then((value) => {
        if (active) setDay(value);
      })
      .catch((error: unknown) => {
        if (active) setDayError(errorText(error));
      });
    return () => {
      active = false;
    };
  }, [selected, revision, profile?.timezone, profile?.birth_date]);
  useEffect(() => {
    if (!profile) return;
    let active = true;
    setHistory(null);
    api<History>(`/history?month=${month}`)
      .then((value) => {
        if (active) setHistory(value);
      })
      .catch((error: unknown) => {
        if (active) setDayError(errorText(error));
      });
    return () => {
      active = false;
    };
  }, [month, revision, profile?.timezone]);

  const acceptNews = useCallback((value: News) => {
    setNews(value);
    setNewsReceived(Date.now());
    setClock(Date.now());
  }, []);
  const loadNews = useCallback(
    async (force = false) => {
      const sequence = ++newsSequence.current;
      setNewsLoading(true);
      setNewsError('');
      try {
        const value = await api<News>(
          force && mode === 'live' ? '/news/refresh' : `/news?mode=${mode}`,
          force && mode === 'live' ? 'POST' : 'GET',
        );
        if (sequence === newsSequence.current) acceptNews(value);
      } catch (error) {
        if (sequence === newsSequence.current) setNewsError(errorText(error));
      } finally {
        if (sequence === newsSequence.current) setNewsLoading(false);
      }
    },
    [mode, acceptNews],
  );
  useEffect(() => {
    if (!profile) return;
    setNews(null);
    void loadNews();
    return () => {
      ++newsSequence.current;
    };
  }, [loadNews, interests]);
  useEffect(() => {
    if (!news || !newsReceived) return;
    const max = Math.max(
      0,
      ...news.sources.map((source) => source.retry_after),
    );
    if (!max) return;
    const timer = window.setInterval(() => {
      const now = Date.now();
      setClock(now);
      if (now >= newsReceived + max * 1000) window.clearInterval(timer);
    }, 1000);
    return () => window.clearInterval(timer);
  }, [newsReceived, news]);

  function selectDate(date: string) {
    setParams((current) => {
      const next = new URLSearchParams(current);
      next.set('date', date);
      return next;
    });
  }
  async function run(action: () => Promise<unknown>, message: string) {
    setBusy(true);
    setError('');
    try {
      await action();
      setNotice(message);
    } catch (error) {
      setError(errorText(error));
    } finally {
      setRevision((value) => value + 1);
      setBusy(false);
    }
  }
  if (!profile)
    return (
      <section className="calendar-app calendar-initial" aria-live="polite">
        <span className="calendar-eyebrow">ВАШ НОВЫЙ РИТМ</span>
        <h1>Мой день</h1>
        {bootError ? (
          <>
            <p className="calendar-error" role="alert">
              {bootError}
            </p>
            <button
              className="calendar-button"
              onClick={() => setBoot(boot + 1)}
            >
              Попробовать ещё раз
            </button>
          </>
        ) : (
          <p role="status">Готовим ваше пространство…</p>
        )}
      </section>
    );
  const done = day?.habits.filter((habit) => habit.completed).length ?? 0;
  const total = day?.habits.length ?? 0;
  return (
    <div className="calendar-app">
      <div className="calendar-breadcrumb">
        <Link to="/">Коллекция</Link>
        <span>/</span>
        <span>Личный календарь и новости</span>
        <span className="calendar-private">
          <i />
          Только ваш профиль
        </span>
      </div>
      <header className="calendar-welcome">
        <div>
          <span className="calendar-eyebrow">ПРОСТРАНСТВО ДЛЯ СЕБЯ</span>
          <h1>
            {profile.name
              ? `Хорошего дня, ${profile.name}.`
              : 'Пусть этот день будет вашим.'}
          </h1>
          <p>Немного порядка, немного любопытства и время на то, что важно.</p>
        </div>
        <button
          className="calendar-profile-button"
          onClick={() => setModal({ kind: 'profile' })}
        >
          <span className="calendar-avatar">
            {profile.name ? profile.name[0].toLocaleUpperCase('ru') : 'Я'}
          </span>
          <span>
            <strong>{profile.name || 'Ваш профиль'}</strong>
            <small>
              {profile.zodiac
                ? `${profile.zodiac} · ${ageLabel(profile.age)}`
                : 'Настроить под себя'}
              <span aria-hidden="true"> ↗</span>
            </small>
          </span>
        </button>
      </header>
      {(error || notice) && (
        <div
          className={
            error
              ? 'calendar-error calendar-flash'
              : 'calendar-notice calendar-flash'
          }
          role={error ? 'alert' : 'status'}
        >
          <span>{error || notice}</span>
          <button
            aria-label="Скрыть сообщение"
            className="calendar-icon-button"
            onClick={() => {
              setError('');
              setNotice('');
            }}
          >
            ×
          </button>
        </div>
      )}
      <div className="calendar-dashboard">
        <aside className="calendar-sidebar">
          <Month
            month={month}
            selected={selected}
            today={profile.today}
            history={history}
            onMonth={setMonth}
            onSelect={selectDate}
          />
          <div className="calendar-profile-note">
            <span aria-hidden="true">✳</span>
            <p>
              Этот ритм принадлежит вам.
              <br />
              Профиль и отметки сохраняются после перезагрузки.
            </p>
          </div>
          <div className="calendar-zone">
            Ваш часовой пояс{' '}
            <strong>{profile.timezone.replaceAll('_', ' ')}</strong>
          </div>
        </aside>
        <div className="calendar-day-column">
          <section
            className="calendar-panel calendar-habits"
            aria-labelledby="calendar-habit-title"
          >
            <header className="calendar-panel-heading">
              <div>
                <span className="calendar-eyebrow">
                  {selected === profile.today
                    ? 'СЕГОДНЯ'
                    : selected > profile.today
                      ? 'ВПЕРЕДИ'
                      : 'ВАША ИСТОРИЯ'}
                </span>
                <h2 id="calendar-habit-title">
                  {formatDay(selected)}
                  <small>{formatDay(selected, { weekday: 'long' })}</small>
                </h2>
              </div>
              <div className="calendar-navigation">
                <button
                  className="calendar-icon-button"
                  aria-label="Предыдущий день"
                  disabled={selected === '1900-01-01'}
                  onClick={() => selectDate(shiftDay(selected, -1))}
                >
                  ‹
                </button>
                <button
                  className="calendar-icon-button"
                  aria-label="Следующий день"
                  disabled={selected === '2100-12-31'}
                  onClick={() => selectDate(shiftDay(selected, 1))}
                >
                  ›
                </button>
              </div>
            </header>
            <div className="calendar-habit-caption">
              <h3>Маленькие шаги</h3>
              <span>
                {done} из {total} выполнено
              </span>
            </div>
            <div
              className="calendar-progress"
              role="progressbar"
              aria-label="Выполнение привычек"
              aria-valuenow={done}
              aria-valuemax={total || 1}
              aria-valuemin={0}
            >
              <i style={{ width: total ? `${(done / total) * 100}%` : '0%' }} />
            </div>
            {dayError ? (
              <div className="calendar-error" role="alert">
                {dayError}
                <button
                  className="calendar-text-button"
                  onClick={() => setRevision(revision + 1)}
                >
                  Повторить
                </button>
              </div>
            ) : !day ? (
              <p className="calendar-loading" role="status">
                Открываем выбранный день…
              </p>
            ) : !day.habits.length ? (
              <div className="calendar-habit-empty">
                <span aria-hidden="true">↗</span>
                <div>
                  <h4>
                    {selected < profile.today
                      ? 'Здесь ещё не было привычек'
                      : 'Хорошие дни начинаются с малого'}
                  </h4>
                  <p>
                    Добавьте первое ежедневное действие. Оно появится начиная с
                    сегодняшнего дня.
                  </p>
                </div>
              </div>
            ) : (
              <ul className="calendar-habit-list">
                {day.habits.map((habit) => (
                  <li
                    key={habit.id}
                    className={habit.completed ? 'calendar-completed' : ''}
                  >
                    <label>
                      <input
                        type="checkbox"
                        checked={habit.completed}
                        disabled={!habit.writable || busy}
                        onChange={() => {
                          setDay(
                            (current) =>
                              current && {
                                ...current,
                                habits: current.habits.map((item) =>
                                  item.id === habit.id
                                    ? { ...item, completed: !habit.completed }
                                    : item,
                                ),
                              },
                          );
                          void run(
                            () =>
                              api(
                                `/habits/${habit.id}/entries/${selected}`,
                                'PUT',
                                { completed: !habit.completed },
                              ),
                            habit.completed
                              ? 'Отметка снята для выбранного дня.'
                              : 'Ещё один маленький шаг сделан. Отметка сохранена.',
                          );
                        }}
                      />
                      <span className="calendar-checkbox" aria-hidden="true">
                        {habit.completed ? '✓' : ''}
                      </span>
                      <span>
                        {habit.title}
                        {habit.archived && <small>Архив · только чтение</small>}
                      </span>
                    </label>
                    {!habit.archived && (
                      <div className="calendar-habit-actions">
                        <button
                          className="calendar-icon-button"
                          aria-label={`Переименовать: ${habit.title}`}
                          disabled={busy}
                          onClick={() => setModal({ kind: 'habit', habit })}
                        >
                          ✎
                        </button>
                        <button
                          className="calendar-icon-button"
                          aria-label={`В архив: ${habit.title}`}
                          disabled={busy}
                          onClick={() => setModal({ kind: 'archive', habit })}
                        >
                          −
                        </button>
                      </div>
                    )}
                  </li>
                ))}
              </ul>
            )}
            {selected > profile.today && (
              <p className="calendar-fineprint">
                Будущий день можно посмотреть. Отметить привычку получится,
                когда он наступит.
              </p>
            )}
            <button
              className="calendar-add-habit"
              onClick={() => setModal({ kind: 'habit' })}
            >
              <span aria-hidden="true">+</span> Добавить привычку
            </button>
          </section>
          <section className="calendar-affirmation">
            <div className="calendar-affirmation-orbit" aria-hidden="true">
              <i />
              <i />
              <span>✳</span>
            </div>
            <div>
              <span className="calendar-eyebrow">
                УСТАНОВКА ДНЯ · РАЗВЛЕЧЕНИЕ
              </span>
              <p>{day?.affirmation ?? 'Оставьте немного места для себя.'}</p>
              <span className="calendar-affirmation-date">
                {formatDay(selected)} · ваш собственный темп
              </span>
            </div>
          </section>
        </div>
      </div>
      <NewsPanel
        news={news}
        loading={newsLoading}
        error={newsError}
        mode={mode}
        busy={busy}
        cooldown={cooldown}
        profile={profile}
        onMode={setMode}
        onRefresh={() => void loadNews(true)}
        onProfile={() => setModal({ kind: 'profile' })}
        onReset={() => setModal({ kind: 'reset' })}
        onRate={(id, value) =>
          void run(
            async () => {
              ++newsSequence.current;
              acceptNews(
                await api<News>(`/news/${id}/feedback`, 'PUT', { value }),
              );
            },
            value
              ? 'Оценка сохранена. Вес темы и порядок ленты пересчитаны.'
              : 'Оценка снята. Вес темы пересчитан.',
          )
        }
      />
      {day && (
        <Rituals
          key={selected}
          day={day}
          profile={profile}
          busy={busy}
          onProfile={() => setModal({ kind: 'profile' })}
          onReveal={(kind) =>
            void run(
              async () => {
                await api<Day>(`/rituals/${selected}/${kind}`, 'POST');
              },
              kind === 'tarot'
                ? 'Карта сохранена для выбранного дня.'
                : 'Результат броска сохранён.',
            )
          }
        />
      )}
      <div className="calendar-endnote">
        <span>Ваши привычки. Ваши интересы. Ваш день.</span>
        <button
          className="calendar-text-button"
          onClick={() => setModal({ kind: 'profile' })}
        >
          Настроить под себя ↗
        </button>
      </div>
      {modal?.kind === 'profile' && (
        <ProfileDialog
          profile={profile}
          onClose={() => setModal(null)}
          onSaved={(value) => {
            setProfile(value);
            setRevision(revision + 1);
            setModal(null);
            setNotice('Профиль сохранён. Подборка учитывает ваши интересы.');
          }}
        />
      )}
      {modal?.kind === 'habit' && (
        <HabitDialog
          initial={modal.habit?.title}
          onClose={() => setModal(null)}
          onSave={async (title) => {
            await api(
              modal.habit ? `/habits/${modal.habit.id}` : '/habits',
              modal.habit ? 'PUT' : 'POST',
              { title },
            );
            setRevision(revision + 1);
            setNotice(
              modal.habit
                ? 'Название обновлено.'
                : 'Привычка добавлена с сегодняшнего дня.',
            );
          }}
        />
      )}
      {modal?.kind === 'archive' && (
        <ConfirmDialog
          title="Отправить привычку в архив?"
          description={`«${modal.habit.title}» исчезнет из следующих дней. Прошлые отметки сохранятся, архивная привычка станет доступна только для чтения.`}
          button="В архив"
          onClose={() => setModal(null)}
          onConfirm={async () => {
            await api(`/habits/${modal.habit.id}`, 'DELETE');
            setRevision(revision + 1);
            setNotice('Привычка в архиве. Её история сохранена.');
          }}
        />
      )}
      {modal?.kind === 'reset' && (
        <ConfirmDialog
          title="Начать обучение заново?"
          description="Веса тем станут нулевыми, прежние оценки перейдут в архив и перестанут влиять на ленту. Выбранные интересы, профиль, привычки и развлечения сохранятся."
          button="Сбросить обучение"
          onClose={() => setModal(null)}
          onConfirm={async () => {
            await api('/adaptation/reset', 'POST');
            await loadNews();
            setNotice(
              'Обучение сброшено. Лента снова учитывает только интересы и свежесть.',
            );
          }}
        />
      )}
    </div>
  );
}

export default function App() {
  return (
    <Routes>
      <Route index element={<Dashboard />} />
      <Route path="*" element={<MissingPage />} />
    </Routes>
  );
}
