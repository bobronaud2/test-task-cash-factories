export default function Portrait() {
  return (
    <svg
      viewBox="0 0 240 230"
      role="img"
      aria-label="Иллюстрация вымышленного персонажа Миры"
      className="companion-portrait"
    >
      <defs>
        <clipPath id="companion-portrait-circle">
          <circle cx="120" cy="114" r="100" />
        </clipPath>
      </defs>
      <circle cx="120" cy="114" r="100" fill="#dfd6e8" />
      <g clipPath="url(#companion-portrait-circle)">
        <path
          d="M59 123C35 62 68 22 120 25c54-5 80 46 61 108l-14 40-96 2Z"
          fill="#44383e"
        />
        <path d="M42 235c3-67 36-87 78-86 48 0 80 29 82 86" fill="#788673" />
        <path d="m102 133-2 26 20 24 22-24-5-27" fill="#d5a28c" />
        <ellipse cx="120" cy="97" rx="48" ry="56" fill="#e8b8a0" />
        <path
          d="M72 89c1-43 25-58 53-56 34 1 54 28 45 60-10-23-31-23-44-44-8 19-28 31-54 40"
          fill="#44383e"
        />
        <path
          d="m96 93 9-2m30 0 9 2"
          stroke="#493c3c"
          strokeWidth="3"
          strokeLinecap="round"
        />
        <circle cx="102" cy="101" r="2.5" fill="#44383e" />
        <circle cx="139" cy="101" r="2.5" fill="#44383e" />
        <path
          d="m119 103-3 15 7 1m-15 12c8 7 18 7 26-1"
          fill="none"
          stroke="#9f655e"
          strokeWidth="2.5"
          strokeLinecap="round"
        />
        <path
          d="m93 161 27 23-17 18-21-35m64-6-26 23 19 18 19-34"
          fill="#a6b097"
        />
        <path d="M120 185v49" stroke="#53644d" strokeWidth="2" />
        <circle cx="129" cy="214" r="2" fill="#e3dfc7" />
      </g>
      <path d="m24 48 3-10 3 10 10 3-10 3-3 10-3-10-10-3Z" fill="#9a7954" />
      <circle cx="212" cy="158" r="10" fill="#c4d39d" />
      <path d="m207 158 3 3 6-7" fill="none" stroke="#576545" strokeWidth="2" />
    </svg>
  );
}
