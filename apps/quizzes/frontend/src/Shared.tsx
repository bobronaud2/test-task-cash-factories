import { useState } from 'react';
import type { Media, Source } from './api';

export function Sources({ sources }: { sources: Source[] }) {
  return (
    <div className="quizzes-sources">
      {sources.map((s, i) => (
        <div key={`${s.url}-${i}`}>
          <a href={s.url} target="_blank" rel="noreferrer">
            {s.title} ↗
          </a>
          <p>{s.excerpt}</p>
        </div>
      ))}
    </div>
  );
}

export function Picture({
  media,
  reveal = false,
}: {
  media: Media;
  reveal?: boolean;
}) {
  const [failed, setFailed] = useState(false);
  const [retry, setRetry] = useState(0);
  return (
    <figure className="quizzes-picture">
      {failed ? (
        <div className="quizzes-media-error" role="alert">
          <p>Изображение не загрузилось. Для этого вопроса оно необходимо.</p>
          <button
            type="button"
            onClick={() => {
              setFailed(false);
              setRetry(retry + 1);
            }}
          >
            Загрузить ещё раз
          </button>
        </div>
      ) : (
        <img
          key={`${media.url}-${retry}`}
          src={media.url}
          alt="Изображение к визуальному вопросу"
          onError={() => setFailed(true)}
        />
      )}
      {reveal && media.page_url && (
        <figcaption>
          <a href={media.page_url} target="_blank" rel="noreferrer">
            Оригинал ↗
          </a>{' '}
          · {media.author} ·{' '}
          <a href={media.license_url} target="_blank" rel="noreferrer">
            {media.license}
          </a>
        </figcaption>
      )}
    </figure>
  );
}

export function ErrorNotice({
  error,
  retry,
}: {
  error: string;
  retry?: () => void;
}) {
  return (
    <div className="quizzes-error" role="alert">
      <p>{error}</p>
      {retry && (
        <button type="button" onClick={retry}>
          Повторить
        </button>
      )}
    </div>
  );
}
