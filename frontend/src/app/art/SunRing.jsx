/** A sun made of 36 rays. The share of rays that are lit is how much of the bill goes away. */
export default function SunRing({ fraction, size = 168, children }) {
  const lit = Math.round(Math.max(0, Math.min(1, fraction)) * 36);
  const c = size / 2;
  return (
    <div className="sunring" style={{ width: size, height: size }}>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} aria-hidden="true">
        <defs>
          <radialGradient id="ringcore"><stop offset="0" stopColor="#fffdf0" /><stop offset="1" stopColor="#fff1c4" /></radialGradient>
        </defs>
        {Array.from({ length: 36 }, (_, i) => {
          const a = (i / 36) * Math.PI * 2 - Math.PI / 2;
          const r1 = size * 0.37;
          const r2 = size * (i % 3 === 0 ? 0.49 : 0.45);
          const on = i < lit;
          return (
            <line key={i} x1={c + Math.cos(a) * r1} y1={c + Math.sin(a) * r1} x2={c + Math.cos(a) * r2} y2={c + Math.sin(a) * r2}
              stroke={on ? '#f08a00' : '#d6dfec'} strokeWidth={size * 0.028} strokeLinecap="round" className={on ? 'ringray on' : 'ringray'}
              style={{ animationDelay: `${i * 22}ms` }} />
          );
        })}
        <circle cx={c} cy={c} r={size * 0.335} fill="url(#ringcore)" stroke="#ffd25a" strokeWidth="3" />
      </svg>
      <div className="sunring-in">{children}</div>
    </div>
  );
}
