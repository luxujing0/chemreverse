/** A decorative contour drawing for the dashboard. It has no scale or case data. */
export function StudyIllustration() {
  return (
    <svg viewBox="0 0 470 274" fill="none" aria-hidden className="cr-study-art" preserveAspectRatio="xMidYMid meet">
      <defs>
        <pattern id="study-grid" width="19" height="19" patternUnits="userSpaceOnUse">
          <circle cx="2" cy="2" r=".9" fill="currentColor" opacity=".23" />
        </pattern>
        <linearGradient id="study-wave" x1="0%" y1="0%" x2="100%" y2="0%">
          <stop stopColor="currentColor" stopOpacity="0" />
          <stop offset=".34" stopColor="currentColor" />
          <stop offset=".68" stopColor="currentColor" />
          <stop offset="1" stopColor="#8295ee" stopOpacity=".18" />
        </linearGradient>
        <path id="study-curve" d="M-25 0 H64 C91 0 94 -2 96 -20 C98 -46 99 -46 101 -25
          Q103 -12 105 -29 C108 -70 110 -70 112 -28 Q114 -10 116 -23
          C118 -42 119 -42 121 -21 S127 -2 145 -1 C165 0 167 -7 171 -56
          C175 -117 176 -116 179 -87 Q182 -55 185 -100 C189 -179 191 -183 195 -110
          C199 -5 202 -3 223 -2 Q237 -2 241 -24 C246 -87 248 -88 252 -44
          Q254 -32 257 -65 C261 -139 264 -139 268 -60 Q271 -26 274 -49
          C277 -83 279 -83 282 -34 Q285 -2 300 -2 C320 -2 320 -2 324 -21
          C327 -39 328 -40 331 -19 Q334 -8 336 -20 C339 -39 340 -37 343 -21
          C346 -2 349 0 368 0 H496" />
      </defs>
      <rect x="70" y="5" width="400" height="259" fill="url(#study-grid)" />
      <g stroke="url(#study-wave)" strokeWidth="1.15" strokeLinejoin="round">
        {Array.from({ length: 24 }, (_, i) => (
          <use key={i} href="#study-curve" opacity={0.16 + 0.031 * i}
            transform={`translate(${121 - 4.7 * i} ${145 + i * 4}) scale(1 ${0.56 + i * 0.026})`} />
        ))}
      </g>
      <g stroke="currentColor" strokeWidth="1" opacity=".6">
        <path d="M145 72h10m-5-5v10m226-26h10m-5-5v10m-15 191h10m-5-5v10" />
      </g>
    </svg>
  );
}
