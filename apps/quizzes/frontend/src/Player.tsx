import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { api, errorText, type Attempt } from './api';
import { ErrorNotice, Picture, Sources } from './Shared';

export default function Player() {
  const { attemptId } = useParams();
  const [attempt, setAttempt] = useState<Attempt | null>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [reload, setReload] = useState(0);
  useEffect(() => {
    let active = true;
    setAttempt(null);
    setError('');
    api<Attempt>(`/attempts/${attemptId}`)
      .then((a) => {
        if (active) setAttempt(a);
      })
      .catch((e) => {
        if (active) setError(errorText(e));
      });
    return () => {
      active = false;
    };
  }, [attemptId, reload]);
  async function answer(questionId: string, option: number) {
    if (!attempt) return;
    const previous = attempt;
    setAttempt({
      ...attempt,
      answers: { ...attempt.answers, [questionId]: option },
    });
    setBusy(true);
    setError('');
    try {
      setAttempt(
        await api<Attempt>(`/attempts/${attemptId}/answer`, 'PUT', {
          question_id: questionId,
          option,
        }),
      );
    } catch (e) {
      setAttempt(previous);
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }
  async function finish() {
    setBusy(true);
    setError('');
    try {
      setAttempt(await api<Attempt>(`/attempts/${attemptId}/finish`, 'POST'));
      window.scrollTo({ top: 0 });
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }
  const count = attempt ? Object.keys(attempt.answers).length : 0;
  return (
    <>
      <Link className="quizzes-back" to="/quizzes/">
        ← В мастерскую · ответы сохраняются
      </Link>
      {error && (
        <ErrorNotice
          error={error}
          retry={!attempt ? () => setReload(reload + 1) : undefined}
        />
      )}
      {!attempt ? (
        !error && <p role="status">Восстанавливаем прохождение…</p>
      ) : (
        <div className="quizzes-player">
          <span className="quizzes-kicker">
            {attempt.completed ? 'РЕЗУЛЬТАТ' : 'ВАШ ВЫХОД'} · РЕДАКЦИЯ{' '}
            {attempt.revision}
          </span>
          <h2>{attempt.title}</h2>
          {attempt.completed ? (
            <div className="quizzes-result">
              <strong>
                {attempt.score}
                <small> / 5</small>
              </strong>
              <div>
                <h3>
                  {attempt.score === 5
                    ? 'Отличная пятёрка!'
                    : 'Любопытство уже победило.'}
                </h3>
                <p>Один верный ответ — один балл. Ни штрафов, ни спешки.</p>
                <Link to="/quizzes/">Создать следующий выпуск ↗</Link>
              </div>
            </div>
          ) : (
            <div className="quizzes-progress">
              <span>
                {count} из 5 ответов сохранено {busy && '· сохраняем…'}
              </span>
              <progress max={5} value={count} />
            </div>
          )}
          {attempt.questions.map((q, index) => {
            const selected = attempt.answers[q.id];
            const correct =
              attempt.completed && q.options[selected] === q.answer;
            return (
              <article className="quizzes-panel quizzes-question" key={q.id}>
                <span className="quizzes-kicker">
                  ВОПРОС {index + 1} / 05 ·{' '}
                  {q.kind === 'image' ? 'ПО КАРТИНКЕ' : 'ВЫБОР ОТВЕТА'}
                </span>
                <fieldset disabled={busy || attempt.completed}>
                  <legend>{q.prompt}</legend>
                  {q.media && (
                    <Picture media={q.media} reveal={attempt.completed} />
                  )}
                  {q.options.map((option, j) => (
                    <label
                      className={`quizzes-play-option ${selected === j ? 'quizzes-selected' : ''} ${attempt.completed && option === q.answer ? 'quizzes-correct' : ''}`}
                      key={j}
                    >
                      <input
                        type="radio"
                        name={`answer-${q.id}`}
                        checked={selected === j}
                        onChange={() => void answer(q.id, j)}
                      />
                      <span>{option}</span>
                      {attempt.completed && option === q.answer && (
                        <span aria-label="Правильный ответ">✓</span>
                      )}
                    </label>
                  ))}
                </fieldset>
                {attempt.completed && (
                  <div className="quizzes-explanation">
                    <strong>{correct ? 'Верно' : 'Теперь вы знаете'}</strong>
                    <p>{q.explanation}</p>
                    <Sources sources={q.sources ?? []} />
                  </div>
                )}
              </article>
            );
          })}
          {!attempt.completed && (
            <button
              className="quizzes-primary"
              disabled={busy || count !== 5}
              onClick={() => void finish()}
            >
              {busy ? 'Сохраняем…' : 'Узнать результат →'}
            </button>
          )}
        </div>
      )}
    </>
  );
}
