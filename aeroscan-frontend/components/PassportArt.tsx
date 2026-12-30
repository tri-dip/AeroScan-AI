/** Decorative passport and transparent scanning plane. No document data. */
export default function PassportArt() {
  return (
    <svg aria-hidden="true" viewBox="0 0 440 284" className="mx-auto w-64 shrink-0 sm:w-[42%] sm:max-w-[460px]">
      <defs>
        <linearGradient id="cover" x2=".85" y2="1">
          <stop stopColor="#285481"/><stop offset="1" stopColor="#091d3b"/>
        </linearGradient>
        <pattern id="grid" width="32" height="18" patternUnits="userSpaceOnUse">
          <path d="M0 0 32 18M0 18 32 0" stroke="#65adca" strokeOpacity=".22" strokeWidth=".7"/>
        </pattern>
        <radialGradient id="fade"><stop offset=".55" stopColor="white"/><stop offset="1"/></radialGradient>
        <mask id="oval"><ellipse cx="220" cy="145" rx="220" ry="145" fill="url(#fade)"/></mask>
        <filter id="blur" x="-40%" y="-60%" width="180%" height="220%"><feGaussianBlur stdDeviation="10"/></filter>
      </defs>
      <path fill="url(#grid)" mask="url(#oval)" d="M0 0h440v284H0z"/>
      <g transform="translate(211 147) rotate(-18) skewX(13) scale(1 .84)">
        <rect x="-88" y="-86" width="190" height="228" rx="18" fill="#49809e" opacity=".26" filter="url(#blur)"/>
        <rect x="-107" y="-104" width="215" height="244" rx="18" fill="#b1ecf4" fillOpacity=".33" stroke="#6ccbd9"/>
        <rect x="-85" y="-102" width="170" height="217" rx="12" fill="#091b36"/>
        <rect x="-81" y="-109" width="165" height="219" rx="11" fill="#d2e1ec" stroke="#486987"/>
        <rect x="-84" y="-115" width="168" height="217" rx="11" fill="url(#cover)" stroke="#092441" strokeWidth="2"/>
        <path stroke="#6686a7" strokeOpacity=".6" strokeWidth="2" d="M-72-114v215"/>
        <path stroke="#0b2445" strokeWidth="2" d="M-69-114v215"/>
        <text x="6" y="-65" fill="#ffdfa2" fontWeight="600" fontSize="16" letterSpacing="2.3" textAnchor="middle">PASSPORT</text>
        <g fill="none" stroke="#ffda93" strokeWidth="2" transform="translate(6 -6)">
          <circle r="36"/><ellipse rx="17" ry="36"/><path d="M-36 0h72M0-36v72M-30-20Q0-12 30-20M-30 20Q0 12 30 20"/>
          <rect x="-13" y="62" width="26" height="17" rx="2"/><circle cy="70.5" r="4"/><path d="M-13 70h9m8 0h9"/>
        </g>
        <g transform="translate(-18 -23)" fill="none" stroke="#00bcd6" strokeWidth="4">
          <path d="M-98-82v-36h36m124 0h36v36m0 164v36H62m-124 0h-36V82"/>
          <path strokeWidth="1" fill="#24dcf5" fillOpacity=".14" d="M-98-118H98V12H-98z"/>
          <path strokeWidth="5" stroke="#11d4ea" d="M-114 12h228"/><path stroke="#ceffff" strokeWidth="1.8" d="M-114 12h228"/>
        </g>
      </g>
    </svg>
  );
}
