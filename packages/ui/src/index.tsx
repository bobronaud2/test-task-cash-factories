import { Link } from 'react-router-dom';
export { Illustration } from './Illustration';

import { Illustration, type AppKind } from './Illustration';

interface PlaceholderProps {
  kind: AppKind;
  title: string;
  tagline: string;
  description: string;
  features: string[];
}

export function Placeholder({
  kind,
  title,
  tagline,
  description,
  features,
}: PlaceholderProps) {
  return (
    <section className={`placeholder theme-${kind}`}>
      <Link className="back-link" to="/">
        ← Все приложения
      </Link>
      <div className="placeholder-layout">
        <div>
          <span className="eyebrow">{title}</span>
          <h1>{tagline}</h1>
          <p className="placeholder-description">{description}</p>
          <div className="stage-note">
            <span className="status-dot" />
            <div>
              <strong>Здесь начинается новая история</strong>
              <p>
                Пока это каркас. Само приложение появится на следующем этапе.
              </p>
            </div>
          </div>
          <h2 className="small-heading">Что будет внутри</h2>
          <ul className="feature-list">
            {features.map((feature, index) => (
              <li key={feature}>
                <span>0{index + 1}</span>
                {feature}
              </li>
            ))}
          </ul>
        </div>
        <div className="placeholder-art">
          <Illustration kind={kind} />
        </div>
      </div>
    </section>
  );
}

export function MissingPage() {
  return (
    <section className="message-page">
      <span className="eyebrow">СТРАНИЦА 404</span>
      <h1>Эта идея пока не найдена.</h1>
      <p>В коллекции есть ещё пять направлений для исследования.</p>
      <Link className="solid-button" to="/">
        Открыть коллекцию ↗
      </Link>
    </section>
  );
}
