export type AppKind =
  'calendar' | 'quizzes' | 'companion' | 'animals' | 'retail';

export function Illustration({ kind }: { kind: AppKind }) {
  return (
    <svg viewBox="0 0 420 240" fill="none" aria-hidden="true" focusable="false">
      {kind === 'calendar' && (
        <>
          <circle cx="320" cy="79" r="46" fill="#d0e9ce" />
          <path
            d="M56 185c40-75 250-120 312-23"
            stroke="#b3cdb3"
            strokeDasharray="5 8"
          />
          <g transform="rotate(-8 195 125)">
            <rect
              x="100"
              y="35"
              width="188"
              height="176"
              rx="17"
              fill="#b5cbb0"
            />
            <rect
              x="94"
              y="28"
              width="188"
              height="176"
              rx="17"
              fill="#fffef9"
              stroke="#344b3b"
              strokeWidth="1.5"
            />
            <path d="M94 72h188" stroke="#344b3b" strokeWidth="1.5" />
            {[130, 244].map((x) => (
              <path
                key={x}
                d={`M${x} 16v25`}
                stroke="#344b3b"
                strokeWidth="7"
                strokeLinecap="round"
              />
            ))}
            {[0, 1, 2].map((row) =>
              [0, 1, 2, 3].map((col) => (
                <rect
                  key={`${row}-${col}`}
                  x={116 + col * 39}
                  y={91 + row * 33}
                  width="23"
                  height="22"
                  rx="6"
                  fill={row === 1 && col === 2 ? '#f5af64' : '#e8ede1'}
                />
              )),
            )}
            <path
              d="m199 133 5 5 9-12"
              stroke="#344b3b"
              strokeWidth="2.5"
              strokeLinecap="round"
            />
          </g>
          <g transform="rotate(8 310 160)">
            <rect
              x="257"
              y="130"
              width="113"
              height="54"
              rx="13"
              fill="#344b3b"
            />
            <circle cx="280" cy="157" r="10" fill="#d8f78b" />
            <path
              d="m276 157 3 3 5-6M300 152h45m-45 10h29"
              stroke="#e9f4e3"
              strokeWidth="2"
              strokeLinecap="round"
            />
          </g>
          <path d="m64 77 5-12 5 12 12 5-12 5-5 12-5-12-12-5Z" fill="#f5af64" />
        </>
      )}
      {kind === 'quizzes' && (
        <>
          <circle cx="123" cy="112" r="75" fill="#e6d9f1" />
          <g transform="rotate(-12 165 125)">
            <rect
              x="88"
              y="38"
              width="151"
              height="172"
              rx="17"
              fill="#b9a2c9"
              stroke="#55465f"
              strokeWidth="1.5"
            />
            <path
              d="M112 69h72m-72 12h45"
              stroke="#f9f3ff"
              strokeWidth="3"
              strokeLinecap="round"
            />
          </g>
          <g transform="rotate(7 239 122)">
            <rect
              x="158"
              y="27"
              width="157"
              height="177"
              rx="17"
              fill="#fffcf6"
              stroke="#55465f"
              strokeWidth="1.5"
            />
            <circle cx="236" cy="82" r="30" fill="#f0e5f7" />
            <path
              d="M227 74c0-14 23-14 21 0-1 7-11 7-11 15m0 9v1"
              stroke="#68507b"
              strokeWidth="5"
              strokeLinecap="round"
            />
            <rect
              x="176"
              y="126"
              width="121"
              height="25"
              rx="8"
              fill="#e7eed7"
            />
            <path
              d="m185 138 4 4 7-8m9 4h65"
              stroke="#4c6446"
              strokeWidth="2"
              strokeLinecap="round"
            />
            <rect
              x="176"
              y="160"
              width="121"
              height="25"
              rx="8"
              fill="#eee9e1"
            />
          </g>
          <circle
            cx="328"
            cy="70"
            r="24"
            fill="#f5d378"
            stroke="#55465f"
            strokeWidth="1.5"
          />
          <path
            d="m317 70 8 8 14-16"
            stroke="#55465f"
            strokeWidth="3"
            strokeLinecap="round"
          />
          <path
            d="m65 171 8-7m269-19 9 5m-13-112 6-7"
            stroke="#85708d"
            strokeWidth="2"
            strokeLinecap="round"
          />
        </>
      )}
      {kind === 'companion' && (
        <>
          <circle cx="209" cy="135" r="83" fill="#f2b89e" />
          <path d="M125 204c-3-88 30-135 83-135s84 47 83 135" fill="#d1765c" />
          <ellipse cx="208" cy="128" rx="58" ry="61" fill="#ffdec2" />
          <path
            d="M150 123c-9-67 84-87 112-30-27 4-49-12-54-24-11 24-30 39-58 44"
            fill="#594239"
          />
          <path
            d="M184 126v9m45-9v9"
            stroke="#594239"
            strokeWidth="5"
            strokeLinecap="round"
          />
          <path
            d="M195 154q13 13 27 0"
            stroke="#594239"
            strokeWidth="3"
            strokeLinecap="round"
          />
          <rect
            x="45"
            y="42"
            width="109"
            height="58"
            rx="19"
            fill="#fffbf3"
            stroke="#96644f"
            strokeWidth="1.5"
          />
          <path d="m122 99 7 15 7-15" fill="#fffbf3" />
          <path
            d="M65 64h70M65 77h44"
            stroke="#c59c86"
            strokeWidth="3"
            strokeLinecap="round"
          />
          <rect x="273" y="100" width="93" height="49" rx="19" fill="#6c7d61" />
          {[295, 319, 343].map((cx) => (
            <circle key={cx} cx={cx} cy="125" r="4" fill="#f3f5df" />
          ))}
          <path
            d="m307 44 5-10 5 10 10 5-10 5-5 10-5-10-10-5Z"
            fill="#d1765c"
          />
        </>
      )}
      {kind === 'animals' && (
        <>
          <circle cx="211" cy="129" r="83" fill="#e6d49c" />
          <path
            d="m138 122-5-72 56 34m38 0 57-34-5 76"
            fill="#c68c52"
            stroke="#735236"
            strokeWidth="2"
            strokeLinejoin="round"
          />
          <ellipse
            cx="208"
            cy="143"
            rx="74"
            ry="62"
            fill="#e3ae72"
            stroke="#735236"
            strokeWidth="2"
          />
          <path
            d="M173 134v8m70-8v8"
            stroke="#735236"
            strokeWidth="5"
            strokeLinecap="round"
          />
          <path
            d="m201 153 7 7 7-7"
            fill="#735236"
            stroke="#735236"
            strokeWidth="3"
            strokeLinejoin="round"
          />
          <path
            d="M208 160v9m0 0q-10 10-20 0m20 0q10 10 20 0M155 156l-30-5m30 17-28 7m135-19 30-5m-30 17 28 7"
            stroke="#735236"
            strokeWidth="2"
            strokeLinecap="round"
          />
          <rect
            x="284"
            y="43"
            width="77"
            height="50"
            rx="17"
            fill="#fffdf5"
            stroke="#9f8c56"
            strokeWidth="1.5"
          />
          {[13, 24, 35, 18, 30].map((h, i) => (
            <path
              key={i}
              d={`M${301 + i * 10} ${68 - h / 2}v${h}`}
              stroke="#80906a"
              strokeWidth="3"
              strokeLinecap="round"
            />
          ))}
          <circle cx="87" cy="115" r="19" fill="#80906a" />
          <path
            d="m80 115 5 5 9-10"
            stroke="#fffdf5"
            strokeWidth="2.5"
            strokeLinecap="round"
          />
        </>
      )}
      {kind === 'retail' && (
        <>
          <circle cx="217" cy="129" r="85" fill="#bcd6e3" />
          <rect
            x="117"
            y="88"
            width="187"
            height="113"
            rx="5"
            fill="#fffdf4"
            stroke="#46647a"
            strokeWidth="1.5"
          />
          <path
            d="m109 91 18-40h169l18 40"
            fill="#f7edda"
            stroke="#46647a"
            strokeWidth="1.5"
            strokeLinejoin="round"
          />
          {[0, 1, 2, 3, 4].map((i) => (
            <path
              key={i}
              d={`m${128 + i * 36} 51-7 40v10q15 18 29 0V91l-2-40`}
              fill="#779fb2"
            />
          ))}
          <path d="M109 91h205" stroke="#46647a" strokeWidth="1.5" />
          <rect
            x="139"
            y="127"
            width="66"
            height="52"
            rx="4"
            fill="#d9e7e6"
            stroke="#46647a"
            strokeWidth="1.5"
          />
          <path d="M172 127v52m-33-26h66" stroke="#46647a" />
          <rect
            x="229"
            y="125"
            width="51"
            height="76"
            rx="4"
            fill="#d9e7e6"
            stroke="#46647a"
            strokeWidth="1.5"
          />
          <circle cx="268" cy="166" r="2" fill="#46647a" />
          <path
            d="M94 203h232"
            stroke="#46647a"
            strokeWidth="2"
            strokeLinecap="round"
          />
          <circle
            cx="324"
            cy="162"
            r="28"
            fill="#f4ce79"
            stroke="#8f794b"
            strokeWidth="1.5"
          />
          <path
            d="M316 161h16m-16 7h12m-12 8v-28h7c12 0 12 13 0 13"
            stroke="#8f794b"
            strokeWidth="2.5"
            strokeLinecap="round"
          />
          <path d="m77 79 5-10 5 10 10 5-10 5-5 10-5-10-10-5Z" fill="#779fb2" />
        </>
      )}
    </svg>
  );
}
