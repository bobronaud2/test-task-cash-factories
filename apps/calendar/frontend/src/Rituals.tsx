import { useState } from 'react';
import type { Day, Profile } from './types';

function TarotArt({ index }: { index: number | null }) {
  const motifs = [
    <g key="sun">
      <circle cx="80" cy="90" r="24" />
      {Array.from({ length: 12 }, (_, i) => (
        <path key={i} d="M80 49v-8" transform={`rotate(${i * 30} 80 90)`} />
      ))}
    </g>,
    <g key="moon">
      <path d="M91 52c-35 5-44 66 8 75-23 23-68 1-59-35 4-17 26-35 51-40Z" />
      <circle cx="110" cy="58" r="3" />
    </g>,
    <g key="star">
      <path d="m80 45 12 30 33 3-25 22 7 32-27-17-27 17 7-32-25-22 33-3Z" />
    </g>,
    <g key="mountain">
      <path d="m28 128 38-70 20 33 15-24 34 61ZM46 96l20-10 14 8M86 91l15 11 17-3" />
    </g>,
    <g key="flower">
      {Array.from({ length: 6 }, (_, i) => (
        <ellipse
          key={i}
          cx="80"
          cy="69"
          rx="12"
          ry="24"
          transform={`rotate(${i * 60} 80 90)`}
        />
      ))}
      <circle cx="80" cy="90" r="11" />
    </g>,
    <g key="arch">
      <path d="M40 131V85a40 40 0 0 1 80 0v46M54 131V85a26 26 0 0 1 52 0v46M68 131V85a12 12 0 0 1 24 0v46M29 132h102" />
    </g>,
  ];
  const actual = index ?? 2;
  return (
    <svg
      className={`calendar-tarot-art ${index === null ? 'calendar-tarot-back' : ''}`}
      viewBox="0 0 160 185"
      aria-hidden="true"
    >
      <rect x="5" y="5" width="150" height="175" rx="11" />
      <rect x="13" y="13" width="134" height="159" rx="6" />
      <circle
        cx="80"
        cy="90"
        r="57"
        strokeDasharray={index === null ? '2 7' : `${3 + (actual % 5)} 6`}
      />
      {motifs[actual % motifs.length]}
      <path d="m29 27 3-6 3 6 6 3-6 3-3 6-3-6-6-3Zm96 124 3-6 3 6 6 3-6 3-3 6-3-6-6-3Z" />
      <text x="80" y="157" textAnchor="middle">
        {index === null
          ? 'В О З М О Ж Н О С Т Ь'
          : actual === 0
            ? '0'
            : [
                '',
                'I',
                'II',
                'III',
                'IV',
                'V',
                'VI',
                'VII',
                'VIII',
                'IX',
                'X',
                'XI',
                'XII',
                'XIII',
                'XIV',
                'XV',
                'XVI',
                'XVII',
                'XVIII',
                'XIX',
                'XX',
                'XXI',
              ][actual]}
      </text>
    </svg>
  );
}

export function Rituals({
  day,
  profile,
  busy,
  onReveal,
  onProfile,
}: {
  day: Day;
  profile: Profile;
  busy: boolean;
  onReveal: (kind: 'tarot' | 'dice') => void;
  onProfile: () => void;
}) {
  const [horoscope, setHoroscope] = useState(false);
  const pips: Record<number, number[]> = {
    1: [4],
    2: [0, 8],
    3: [0, 4, 8],
    4: [0, 2, 6, 8],
    5: [0, 2, 4, 6, 8],
    6: [0, 2, 3, 5, 6, 8],
  };
  return (
    <section
      className="calendar-rituals"
      aria-labelledby="calendar-ritual-title"
    >
      <div className="calendar-section-heading">
        <div>
          <span className="calendar-eyebrow">НЕМНОГО ВООБРАЖЕНИЯ</span>
          <h2 id="calendar-ritual-title">Маленькие ритуалы</h2>
        </div>
        <p>Только развлечение. Не прогноз и не совет.</p>
      </div>
      <div className="calendar-ritual-grid">
        <article className="calendar-panel calendar-horoscope">
          <span className="calendar-ritual-symbol" aria-hidden="true">
            ☼
          </span>
          <span className="calendar-eyebrow">НА ВЫБРАННЫЙ ДЕНЬ</span>
          <h3>{profile.zodiac ?? 'Ваш гороскоп'}</h3>
          {profile.zodiac ? (
            horoscope ? (
              <p>{day.horoscope}</p>
            ) : (
              <p>
                Короткая воображаемая история для вашего знака. Возможно, в ней
                найдётся повод для улыбки.
              </p>
            )
          ) : (
            <p>
              Укажите дату рождения, чтобы открыть развлекательный текст для
              своего знака.
            </p>
          )}
          <button
            className="calendar-text-button"
            onClick={
              profile.zodiac ? () => setHoroscope(!horoscope) : onProfile
            }
          >
            {profile.zodiac
              ? horoscope
                ? 'Свернуть историю ↑'
                : 'Открыть гороскоп ↗'
              : 'Настроить профиль ↗'}
          </button>
        </article>
        <article className="calendar-panel calendar-tarot">
          <div>
            <span className="calendar-eyebrow">КАРТА ДНЯ</span>
            <h3>{day.tarot?.name ?? 'Место для нового'}</h3>
            <p>
              {day.tarot?.text ??
                'Вытяните одну из 22 карт — как образ для размышления, а не предсказание.'}
            </p>
            <small>
              {day.tarot
                ? `${day.tarot.theme} · карта сохранена для этого дня`
                : 'Одна карта на дату. После открытия она сохранится.'}
            </small>
            <button
              className="calendar-text-button"
              disabled={busy || day.tarot !== null}
              onClick={() => onReveal('tarot')}
            >
              {day.tarot ? 'Ваша карта открыта ✓' : 'Вытянуть карту ↗'}
            </button>
          </div>
          <TarotArt index={day.tarot?.index ?? null} />
        </article>
        <article className="calendar-panel calendar-dice-panel">
          <div
            className="calendar-dice"
            aria-label={day.dice ? `Выпало ${day.dice}` : 'Кубик ещё не брошен'}
          >
            {day.dice ? (
              Array.from({ length: 9 }, (_, i) => (
                <i
                  key={i}
                  className={
                    pips[day.dice ?? 1].includes(i) ? 'calendar-pip' : ''
                  }
                />
              ))
            ) : (
              <span>?</span>
            )}
          </div>
          <span className="calendar-eyebrow">ЩЕПОТКА СЛУЧАЙНОСТИ</span>
          <h3>{day.dice ? `Выпало ${day.dice}` : 'Что выпадет?'}</h3>
          <p>
            {day.rolls
              ? `Бросков за выбранный день: ${day.rolls}. Можно попробовать ещё раз.`
              : 'Шесть граней и маленькая пауза. Бросайте столько раз, сколько хочется.'}
          </p>
          <button
            className="calendar-text-button"
            disabled={busy}
            onClick={() => onReveal('dice')}
          >
            {busy
              ? 'Бросаем…'
              : day.dice
                ? 'Бросить ещё раз ↗'
                : 'Бросить кубик ↗'}
          </button>
        </article>
      </div>
    </section>
  );
}
