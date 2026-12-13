import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { api, errorText, type Attempt, type Question, type Quiz } from './api';
import { ErrorNotice, Picture, Sources } from './Shared';

export default function Editor() {
  const { quizId } = useParams();
  const navigate = useNavigate();
  const [quiz, setQuiz] = useState<Quiz | null>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [notice, setNotice] = useState('');
  const [reload, setReload] = useState(0);
  useEffect(() => {
    let active = true;
    setQuiz(null);
    setDirty(false);
    setError('');
    api<Quiz>(`/quizzes/${quizId}`)
      .then((q) => {
        if (active) setQuiz(q);
      })
      .catch((e) => {
        if (active) setError(errorText(e));
      });
    return () => {
      active = false;
    };
  }, [quizId, reload]);
  useEffect(() => {
    if (!dirty) return;
    const handler = (e: BeforeUnloadEvent) => {
      e.preventDefault();
    };
    window.addEventListener('beforeunload', handler);
    return () => window.removeEventListener('beforeunload', handler);
  }, [dirty]);

  function updateQuestion(index: number, patch: Partial<Question>) {
    if (!quiz) return;
    setQuiz({
      ...quiz,
      questions: quiz.questions.map((q, i) =>
        i === index ? { ...q, ...patch } : q,
      ),
    });
    setDirty(true);
    setNotice('');
  }
  async function save() {
    if (!quiz) return;
    setBusy(true);
    setError('');
    try {
      const saved = await api<Quiz>(`/quizzes/${quiz.id}`, 'PUT', {
        revision: quiz.revision,
        title: quiz.title,
        questions: quiz.questions.map((q) => ({
          id: q.id,
          prompt: q.prompt,
          options: q.options,
          answer: q.answer,
          explanation: q.explanation,
        })),
      });
      setQuiz(saved);
      setDirty(false);
      setNotice('Новая редакция сохранена. Проверьте её и отметьте готовой.');
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }
  async function ready() {
    if (!quiz) return;
    setBusy(true);
    setError('');
    try {
      await api(`/quizzes/${quiz.id}/status`, 'PUT', {
        revision: quiz.revision,
        status: quiz.status === 'ready' ? 'draft' : 'ready',
      });
      setQuiz({ ...quiz, status: quiz.status === 'ready' ? 'draft' : 'ready' });
      setNotice(
        quiz.status === 'ready'
          ? 'Возвращён в черновик.'
          : 'Готово! Можно пройти опросник.',
      );
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }
  async function play() {
    if (!quiz) return;
    setBusy(true);
    setError('');
    try {
      const attempt = await api<Attempt>(
        `/quizzes/${quiz.id}/attempts`,
        'POST',
      );
      navigate(`/quizzes/play/${attempt.id}`);
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <Link
        className="quizzes-back"
        to="/quizzes/"
        onClick={(e) => {
          if (dirty && !window.confirm('Выйти без сохранения правок?'))
            e.preventDefault();
        }}
      >
        ← В мастерскую
      </Link>
      {error && (
        <ErrorNotice
          error={error}
          retry={!quiz ? () => setReload(reload + 1) : undefined}
        />
      )}
      {!quiz ? (
        !error && <p role="status">Открываем редактор…</p>
      ) : (
        <>
          <div className="quizzes-section-heading">
            <div>
              <span className="quizzes-kicker">
                РЕДАКТОР · РЕДАКЦИЯ {quiz.revision}
              </span>
              <h2>Проверьте, прежде чем играть</h2>
            </div>
            <span className="quizzes-pill">
              {dirty
                ? 'Есть несохранённые правки'
                : quiz.status === 'ready'
                  ? 'Готов к прохождению'
                  : 'Черновик'}
            </span>
          </div>
          <p className="quizzes-muted">
            Проверьте факты по источникам. Ваши правки создают новую редакцию;
            результаты прежних попыток сохраняются.
          </p>
          <fieldset className="quizzes-editor-fields" disabled={busy}>
            <label className="quizzes-title-label">
              Название опросника
              <input
                maxLength={200}
                value={quiz.title}
                onChange={(e) => {
                  setQuiz({ ...quiz, title: e.target.value });
                  setDirty(true);
                }}
              />
            </label>
            {quiz.questions.map((q, index) => (
              <article className="quizzes-panel quizzes-question" key={q.id}>
                <span className="quizzes-kicker">
                  ВОПРОС {index + 1} / 05 ·{' '}
                  {q.kind === 'image' ? 'ПО КАРТИНКЕ' : 'ВЫБОР ОТВЕТА'}
                </span>
                {q.media && <Picture media={q.media} reveal />}
                <label>
                  Текст вопроса
                  <textarea
                    maxLength={1200}
                    value={q.prompt}
                    onChange={(e) =>
                      updateQuestion(index, { prompt: e.target.value })
                    }
                  />
                </label>
                <p className="quizzes-muted">Отметьте один правильный ответ.</p>
                {q.options.map((option, j) => (
                  <div className="quizzes-option-edit" key={j}>
                    <input
                      type="radio"
                      name={`correct-${q.id}`}
                      aria-label={`Вопрос ${index + 1}: правильный вариант ${j + 1}`}
                      checked={q.answer === option}
                      onChange={() => updateQuestion(index, { answer: option })}
                    />
                    <input
                      aria-label={`Вопрос ${index + 1}: вариант ${j + 1}`}
                      maxLength={1000}
                      value={option}
                      onChange={(e) =>
                        updateQuestion(index, {
                          options: q.options.map((v, k) =>
                            k === j ? e.target.value : v,
                          ),
                          answer:
                            q.answer === option ? e.target.value : q.answer,
                        })
                      }
                    />
                  </div>
                ))}
                <label>
                  Пояснение к ответу
                  <textarea
                    maxLength={2000}
                    value={q.explanation ?? ''}
                    onChange={(e) =>
                      updateQuestion(index, { explanation: e.target.value })
                    }
                  />
                </label>
                <details>
                  <summary>Проверить источники и исходный факт</summary>
                  <Sources sources={q.sources ?? []} />
                </details>
              </article>
            ))}
          </fieldset>
          <div className="quizzes-editor-bar">
            <button
              className="quizzes-primary"
              disabled={busy || !dirty}
              onClick={() => void save()}
            >
              {busy ? 'Сохраняем…' : 'Сохранить правки'}
            </button>
            <button disabled={busy || dirty} onClick={() => void ready()}>
              {quiz.status === 'ready'
                ? 'Вернуть в черновик'
                : 'Проверено, готов к игре'}
            </button>
            <button
              disabled={busy || dirty || quiz.status !== 'ready'}
              onClick={() => void play()}
            >
              Пройти опросник ↗
            </button>
            {notice && <p role="status">{notice}</p>}
          </div>
        </>
      )}
    </>
  );
}
