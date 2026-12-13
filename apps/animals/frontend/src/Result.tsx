import { useState } from 'react';
import {
  api,
  statusLabels,
  type Action,
  type Adaptation,
  type Candidate,
  type Knowledge,
  type Observation,
  type Source,
} from './api';

export function SourceList({ sources }: { sources: Source[] }) {
  return (
    <div className="animals-sources">
      {sources.map((s) => (
        <article key={s.id}>
          <span>
            {s.publisher} · {s.type}
          </span>
          <a href={s.url} target="_blank" rel="noreferrer">
            {s.title} ↗
          </a>
          <p>{s.summary}</p>
          <small>Проверено {s.checked_at} · пересказ, не цитата</small>
        </article>
      ))}
    </div>
  );
}
function Feedback({
  observation,
  candidate,
  busy,
  run,
  onChange,
}: {
  observation: Observation;
  candidate: Candidate;
  busy: boolean;
  run: Action;
  onChange: (observation: Observation, adaptation: Adaptation) => void;
}) {
  const previous = observation.feedback.find((f) => f.rule_id === candidate.id);
  const [value, setValue] = useState<number | null>(previous?.value ?? null);
  const [reason, setReason] = useState(previous?.reason ?? '');
  return (
    <details className="animals-feedback">
      <summary>Сопоставить с дальнейшим наблюдением</summary>
      <p className="animals-muted">
        Опишите, что произошло после сигнала. Ваш отзыв меняет только личный
        порядок гипотез, а не научные основания.
      </p>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          void run('Сохраняем обратную связь…', async () => {
            const r = await api<{
              observation: Observation;
              adaptation: Adaptation;
            }>(`/observations/${observation.id}/feedback`, 'PUT', {
              rule_id: candidate.id,
              value,
              reason,
            });
            onChange(r.observation, r.adaptation);
          });
        }}
      >
        <div
          className="animals-feedback-choices"
          role="group"
          aria-label="Соответствие наблюдению"
        >
          <button
            type="button"
            aria-pressed={value === 1}
            disabled={busy}
            onClick={() => setValue(1)}
          >
            Похоже на наблюдение
          </button>
          <button
            type="button"
            aria-pressed={value === -1}
            disabled={busy}
            onClick={() => setValue(-1)}
          >
            Не похоже
          </button>
          {previous && (
            <button
              type="button"
              aria-pressed={value === 0}
              disabled={busy}
              onClick={() => setValue(0)}
            >
              Отменить вклад
            </button>
          )}
        </div>
        <label>
          Что именно вы наблюдали
          <textarea
            minLength={10}
            maxLength={600}
            required
            value={reason}
            disabled={busy}
            onChange={(e) => setReason(e.target.value)}
            placeholder="Например: после прекращения контакта животное спокойно отошло."
          />
        </label>
        <button
          className="animals-primary"
          disabled={busy || value === null || reason.trim().length < 10}
        >
          Сохранить отзыв
        </button>
        {previous && (
          <p className="animals-muted" role="status">
            Отзыв сохранён:{' '}
            {previous.value > 0
              ? 'похоже'
              : previous.value < 0
                ? 'не похоже'
                : 'вклад отменён'}
            . Повторное сохранение заменяет его.
          </p>
        )}
      </form>
    </details>
  );
}

export default function Result({
  observation,
  kb,
  busy,
  run,
  epoch,
  onChange,
}: {
  observation: Observation;
  kb: Knowledge;
  busy: boolean;
  run: Action;
  epoch: number;
  onChange: (observation: Observation, adaptation: Adaptation) => void;
}) {
  const r = observation.result;
  const species = kb.species.find((s) => s.id === r.species)!;
  const labels = Object.fromEntries(
    [...species.signals, ...kb.contexts].map((s) => [s.id, s.label]),
  );
  const top = r.candidates.find((c) => c.supported);
  return (
    <section className="animals-result" aria-labelledby="animals-result-title">
      <div className="animals-result-heading">
        <span className="animals-kicker">ВОЗМОЖНАЯ ТРАКТОВКА</span>
        <span className="animals-pill">{r.species_label}</span>
      </div>
      <h2 id="animals-result-title">
        {r.status === 'insufficient'
          ? 'Сначала — ещё немного наблюдений'
          : top?.title}
      </h2>
      <p className="animals-result-status">{statusLabels[r.status]}</p>
      {r.status !== 'insufficient' && top && (
        <div className="animals-leading">
          <p>{top.meaning}</p>
          <div className="animals-score">
            <strong>
              {top.score}
              <small>/85</small>
            </strong>
            <div>
              <b>Согласованность признаков</b>
              <span>Индекс прототипа, не вероятность</span>
            </div>
          </div>
          <meter
            min={0}
            max={85}
            value={top.score}
            aria-label="Индекс согласованности признаков"
          />
        </div>
      )}
      {r.reasons.length > 0 && (
        <ul className="animals-reasons">
          {r.reasons.map((reason) => (
            <li key={reason}>{reason}</li>
          ))}
        </ul>
      )}
      <details className="animals-input-details">
        <summary>Какие данные использованы</summary>
        <dl>
          <dt>Признаки</dt>
          <dd>
            {r.input.signals.map((id) => labels[id]).join(' · ') ||
              'Не отмечены'}
          </dd>
          <dt>Контекст</dt>
          <dd>
            {r.input.contexts.map((id) => labels[id]).join(' · ') ||
              'Не указан'}
          </dd>
          <dt>Описание</dt>
          <dd>
            {r.input.note || 'Не добавлено'}
            <small>
              Текст хранится как заметка; автоматического распознавания в этой
              версии нет.
            </small>
          </dd>
        </dl>
        <p className="animals-muted">
          База {r.knowledge_version} ·{' '}
          {new Date(observation.created_at).toLocaleString('ru-RU')} · период
          адаптации {observation.epoch}
        </p>
      </details>
      <p className="animals-confidence-note">{r.confidence_note}</p>
      <h3>
        {r.status === 'insufficient'
          ? 'Справка о правилах этого вида'
          : 'Гипотезы и альтернативы'}
      </h3>
      {r.candidates.map((c, index) => (
        <article
          key={c.id}
          className={`animals-candidate ${index === 0 && r.status !== 'insufficient' ? 'animals-candidate-first' : ''}`}
        >
          <div className="animals-candidate-heading">
            <span className="animals-kicker">
              {!c.supported
                ? 'НЕТ НАБЛЮДАЕМЫХ ОСНОВАНИЙ'
                : index === 0
                  ? 'ПЕРВАЯ В СПИСКЕ'
                  : 'АЛЬТЕРНАТИВА'}
            </span>
            <b>{c.score}/85</b>
          </div>
          <h4>{c.title}</h4>
          <p>{c.meaning}</p>
          {!c.supported && (
            <p className="animals-muted">
              Это справочная возможность: отмеченные признаки её не
              поддерживают.
            </p>
          )}
          <div className="animals-match-tags">
            {c.matches.map((m) => (
              <span key={m.id}>
                {m.label} <b>+{m.weight}</b>
              </span>
            ))}
          </div>
          <p className="animals-limitation">{c.limitation}</p>
          <details>
            <summary>Почему получился такой результат</summary>
            <p className="animals-muted">{c.scope}</p>
            <dl className="animals-calculation">
              <dt>Сумма весов признаков</dt>
              <dd>{c.calculation.signal_sum}</dd>
              <dt>Поддерживающие контексты</dt>
              <dd>
                {c.context_matches.map((s) => s.label).join(', ') || 'Нет'} (
                {c.calculation.context_count} в расчёте)
              </dd>
              <dt>Противоречащие признаки</dt>
              <dd>
                {c.against_matches.map((s) => s.label).join(', ') || 'Нет'}
              </dd>
              <dt>Индекс после ограничений</dt>
              <dd>
                {c.score} (предел {c.calculation.cap})
              </dd>
              <dt>Личная поправка к порядку</dt>
              <dd>
                {c.bonus > 0 ? '+' : ''}
                {c.bonus}
              </dd>
            </dl>
            <p className="animals-muted">
              {c.calculation.formula}. Без совпавших признаков индекс равен
              нулю. При одном совпадении предел 45, при противоречивой позе —
              35. Поправка ±6 влияет на порядок, индекс не повышает.
            </p>
            {c.adaptation_evidence?.length > 0 && (
              <div className="animals-adaptation-proof">
                <h4>Отзывы, учтённые в этом расчёте</h4>
                <ul>
                  {c.adaptation_evidence.map((e) => (
                    <li key={e.observation_id}>
                      <small>
                        Наблюдение {e.observation_id.slice(0, 8)} ·{' '}
                        {e.value > 0 ? '+' : ''}
                        {e.value}
                      </small>
                      <p>{e.reason}</p>
                    </li>
                  ))}
                </ul>
                <p className="animals-muted">
                  Это снимок обоснований на момент расчёта. Последующие правки
                  отзывов его не меняют.
                </p>
              </div>
            )}
            <SourceList sources={c.sources} />
          </details>
          {c.supported && r.status !== 'insufficient' && (
            <Feedback
              key={`${observation.id}-${c.id}-${epoch}`}
              observation={observation}
              candidate={c}
              busy={busy}
              run={run}
              onChange={onChange}
            />
          )}
        </article>
      ))}
      <p className="animals-footnote">{r.next_steps}</p>
    </section>
  );
}
