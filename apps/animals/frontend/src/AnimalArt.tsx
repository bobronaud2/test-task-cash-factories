import type { SpeciesId } from './api';
export default function AnimalArt({ species }: { species: SpeciesId }) {
  return (
    <svg viewBox="0 0 120 100" className="animals-art" aria-hidden="true">
      <ellipse cx="60" cy="91" rx="41" ry="5" fill="#d5ddd1" />
      {species === 'cat' ? (
        <>
          <path
            d="M29 52 24 14l29 18h15l27-18-5 41"
            fill="#dca67e"
            stroke="#896b50"
            strokeWidth="1.5"
          />
          <ellipse cx="60" cy="58" rx="34" ry="31" fill="#e9bb8f" />
          <path d="m33 37-3-13 12 10m35 0 11-11-2 15" fill="#c98d79" />
          <path
            d="m43 52 8 2m18 0 8-2"
            stroke="#65544a"
            strokeWidth="2.5"
            strokeLinecap="round"
          />
          <path d="m56 64 4 4 4-4Z" fill="#a17a6a" />
          <path
            d="M60 68v4m-9 0q5 7 9 0 5 7 10 0M26 64l19 2m-20 7 19-2m32-5 19-2m-19 7 20 2"
            stroke="#856c57"
            strokeWidth="1.3"
            fill="none"
          />
          <path
            d="m59 31-4 9m11-8-3 9"
            stroke="#bc8d6d"
            strokeWidth="3"
            strokeLinecap="round"
          />
        </>
      ) : species === 'dog' ? (
        <>
          <path
            d="M34 30C4 22 13 74 28 79l16-25m42-24c30-8 21 44 6 49L76 54"
            fill="#8d7766"
          />
          <path
            d="M28 52c0-25 16-33 32-33s32 9 32 33v13c0 18-14 27-32 27S28 82 28 65Z"
            fill="#dcc6a6"
          />
          <ellipse cx="60" cy="69" rx="22" ry="17" fill="#f1e4ca" />
          <circle cx="45" cy="51" r="3" fill="#51483e" />
          <circle cx="76" cy="51" r="3" fill="#51483e" />
          <path d="m52 64 8 8 8-8q-8-7-16 0" fill="#65564b" />
          <path
            d="M60 72v5m-11 0q6 6 11 0 6 6 11 0"
            stroke="#756354"
            strokeWidth="1.6"
            fill="none"
          />
          <path d="M57 81v7c4 5 8 1 8-4v-3" fill="#bf8e82" />
        </>
      ) : (
        <>
          <ellipse
            cx="42"
            cy="30"
            rx="10"
            ry="28"
            transform="rotate(-10 42 30)"
            fill="#b9b4a9"
          />
          <ellipse
            cx="77"
            cy="29"
            rx="10"
            ry="28"
            transform="rotate(12 77 29)"
            fill="#b9b4a9"
          />
          <path
            d="M39 10q5 13 5 29m37-30q-5 14-6 28"
            stroke="#d5b9b0"
            strokeWidth="6"
            strokeLinecap="round"
          />
          <ellipse cx="60" cy="65" rx="33" ry="28" fill="#d3cec1" />
          <ellipse cx="60" cy="76" rx="20" ry="12" fill="#e8e4da" />
          <circle cx="44" cy="60" r="3" fill="#655e55" />
          <circle cx="77" cy="60" r="3" fill="#655e55" />
          <path d="m56 72 4 4 4-4Z" fill="#b38f86" />
          <path
            d="M60 76v7m-5-1 5 2 5-2M26 71l18 3m-17 5 17-2m32-3 18-3m-18 6 17 2"
            stroke="#8e877b"
            strokeWidth="1.2"
            fill="none"
          />
        </>
      )}
    </svg>
  );
}
