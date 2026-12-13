import { Component, Suspense, useEffect, useRef, type ReactNode } from 'react';
import { Link, Route, Routes, useLocation } from 'react-router-dom';
import { Illustration, MissingPage } from '@portfolio/ui';
import { applications } from './catalog';

class ModuleBoundary extends Component<
  { children: ReactNode },
  { failed: boolean }
> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  render() {
    if (this.state.failed) {
      return (
        <section className="message-page" role="alert">
          <span className="eyebrow">НЕ УДАЛОСЬ ОТКРЫТЬ</span>
          <h1>Похоже, связь прервалась.</h1>
          <p>Попробуйте загрузить приложение ещё раз.</p>
          <button
            className="solid-button"
            onClick={() => window.location.reload()}
          >
            Повторить
          </button>
          <Link className="back-link" to="/">
            ← Все приложения
          </Link>
        </section>
      );
    }
    return this.props.children;
  }
}

function Home() {
  return (
    <>
      <section className="hero" aria-labelledby="hero-title">
        <div>
          <span className="eyebrow">
            <span className="tiny-star">✳</span> КОЛЛЕКЦИЯ ВЕБ-ПРИЛОЖЕНИЙ
          </span>
          <h1 id="hero-title">
            Пять идей.
            <br />
            Место для <em>каждой.</em>
          </h1>
        </div>
        <div className="hero-aside">
          <p>
            Планировать день. Узнавать новое. <br />
            Находить общий язык. Строить своё. <br />
            Выберите, с чего начать.
          </p>
          <a className="text-link" href="#applications">
            Исследовать коллекцию <span aria-hidden="true">↙</span>
          </a>
        </div>
      </section>

      <section id="applications" aria-labelledby="collection-title">
        <div className="section-heading">
          <h2 id="collection-title">Небольшие миры, разные возможности</h2>
          <span className="collection-count">КОЛЛЕКЦИЯ / 01—05</span>
        </div>
        <div className="app-grid">
          {applications.map((app) => (
            <Link
              to={`/${app.slug}/`}
              key={app.slug}
              className={`app-card theme-${app.slug}`}
              aria-label={`Открыть: ${app.title.replace('\n', ' ')}`}
            >
              <div className="card-top">
                <span className="card-number">{app.number}</span>
                <span className="status-label">
                  <span className="status-dot" />
                  {app.status === 'ready' ? 'Готово' : 'Каркас'}
                </span>
              </div>
              <div className="card-illustration">
                <Illustration kind={app.slug} />
              </div>
              <div className="card-copy">
                <span className="eyebrow card-category">{app.category}</span>
                <h3>{app.title}</h3>
                <p>{app.description}</p>
                <div className="card-bottom">
                  <div className="tags">
                    {app.tags.map((tag) => (
                      <span key={tag}>{tag}</span>
                    ))}
                  </div>
                  <span className="card-arrow" aria-hidden="true">
                    ↗
                  </span>
                </div>
              </div>
            </Link>
          ))}
        </div>
      </section>

      <section
        className="collection-note"
        id="about"
        aria-labelledby="about-title"
      >
        <div className="note-mark" aria-hidden="true">
          ✳
        </div>
        <div>
          <h2 id="about-title">Разные идеи. Общий подход.</h2>
          <p>
            Пять самостоятельных приложений в одной коллекции. Планируйте день,
            создавайте викторины, знакомьтесь с Мирой, исследуйте поведение
            животных и развивайте свой магазин.
          </p>
        </div>
        <span className="note-tag">Всё начинается с идеи</span>
      </section>
    </>
  );
}

export function App() {
  const { pathname, hash } = useLocation();
  const previousPath = useRef(pathname);
  useEffect(() => {
    const app = applications.find(
      (item) =>
        pathname === `/${item.slug}` || pathname.startsWith(`/${item.slug}/`),
    );
    document.title = app
      ? `${app.title.replace('\n', ' ')} — Пять идей`
      : 'Пять идей — коллекция приложений';
    if (hash) {
      document.getElementById(hash.slice(1))?.scrollIntoView();
    } else {
      window.scrollTo(0, 0);
      if (previousPath.current !== pathname) {
        document.getElementById('main')?.focus();
      }
    }
    previousPath.current = pathname;
  }, [pathname, hash]);

  return (
    <div className="site-shell">
      <a className="skip-link" href="#main">
        Перейти к содержимому
      </a>
      <header className="site-header">
        <Link className="brand" to="/" aria-label="Пять идей — на главную">
          <span className="brand-mark" aria-hidden="true">
            п
          </span>
          <span>
            пять идей<span className="brand-period">.</span>
          </span>
        </Link>
        <span className="header-caption">ПРОСТРАНСТВО ДЛЯ НОВОГО</span>
        <a className="about-link" href="/#about">
          О коллекции <span aria-hidden="true">↗</span>
        </a>
      </header>
      <main id="main" tabIndex={-1}>
        <ModuleBoundary key={pathname}>
          <Suspense
            fallback={
              <div className="message-page" role="status">
                Открываем приложение…
              </div>
            }
          >
            <Routes>
              <Route path="/" element={<Home />} />
              {applications.map(({ slug, component: Page }) => (
                <Route key={slug} path={`/${slug}/*`} element={<Page />} />
              ))}
              <Route path="*" element={<MissingPage />} />
            </Routes>
          </Suspense>
        </ModuleBoundary>
      </main>
      <footer className="site-footer">
        <span>
          Пять идей <span aria-hidden="true">©</span> {new Date().getFullYear()}
        </span>
        <span>
          С любопытством к деталям
          <span className="footer-dot" />
        </span>
      </footer>
    </div>
  );
}
