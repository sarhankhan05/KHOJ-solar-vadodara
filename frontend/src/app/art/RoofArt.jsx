// Small drawings of each roof surface, so people can pick by looking, not reading.
const slab = 'M6 20 30 8l24 12v26L30 56 6 46Z';

export function RoofArt({ kind, size = 64 }) {
  const id = `r${kind.replace(/\W/g, '')}`;
  return (
    <svg width={size} height={size} viewBox="0 0 60 64" aria-hidden="true" style={{ flex: 'none' }}>
      <defs>
        <clipPath id={id}><path d={slab} /></clipPath>
      </defs>
      <ellipse cx="30" cy="58" rx="24" ry="4" fill="#0e224718" />
      {kind === 'Bare concrete' && (
        <g clipPath={`url(#${id})`}>
          <rect width="60" height="64" fill="#a9b0ba" />
          <path d="M6 20 30 8l24 12-24 12Z" fill="#c3c9d1" />
          {[[14, 24], [24, 30], [38, 26], [44, 34], [20, 40], [32, 44], [46, 42], [12, 34]].map(([x, y], i) => <circle key={i} cx={x} cy={y} r="1.2" fill="#7b838f" />)}
          <path d="M22 28l5 3-2 5 6 3" fill="none" stroke="#7b838f" strokeWidth="1.2" />
        </g>
      )}
      {kind === 'Terracotta tiles' && (
        <g clipPath={`url(#${id})`}>
          <rect width="60" height="64" fill="#b8532f" />
          {Array.from({ length: 8 }, (_, r) => Array.from({ length: 7 }, (_, c) => (
            <path key={`${r}${c}`} d={`M${c * 9 - (r % 2) * 4.5} ${12 + r * 6} h9 v4 a4.5 4.5 0 0 1 -9 0Z`} fill={(r + c) % 2 ? '#d9693f' : '#e07a4a'} stroke="#8e3a1d" strokeWidth="0.6" />
          )))}
        </g>
      )}
      {kind === 'China mosaic' && (
        <g clipPath={`url(#${id})`}>
          <rect width="60" height="64" fill="#e9f1f5" />
          {Array.from({ length: 12 }, (_, r) => Array.from({ length: 10 }, (_, c) => (
            <rect key={`${r}${c}`} x={c * 6} y={8 + r * 5} width="5.2" height="4.2" fill={['#fff', '#cfe3ea', '#9fc4d1', '#f2e6c4'][(r * 3 + c * 7) % 4]} />
          )))}
        </g>
      )}
      {kind === 'White cool roof' && (
        <g clipPath={`url(#${id})`}>
          <rect width="60" height="64" fill="#f4f6f8" />
          <path d="M6 20 30 8l24 12-24 12Z" fill="#fff" />
          <path d="M30 8l24 12v26L30 56Z" fill="#e3e8ee" />
          <circle cx="42" cy="16" r="6" fill="#ffd25a" opacity="0.9" />
        </g>
      )}
      {kind === 'Metal sheet' && (
        <g clipPath={`url(#${id})`}>
          <rect width="60" height="64" fill="#8f9aa8" />
          {Array.from({ length: 16 }, (_, i) => <path key={i} d={`M${i * 4 - 6} 0 L${i * 4 + 14} 64`} stroke={i % 2 ? '#d5dce4' : '#6f7a88'} strokeWidth="2" />)}
        </g>
      )}
      {kind === 'Others' && (
        <g clipPath={`url(#${id})`}>
          <rect width="60" height="64" fill="#b9ad98" />
          <path d="M6 20 30 8l24 12-24 12Z" fill="#cbc1ae" />
          {[[13, 26], [20, 33], [27, 25], [34, 30], [41, 24], [47, 31], [24, 41], [37, 40], [44, 38], [16, 38]].map(([x, y], i) => (
            <circle key={i} cx={x} cy={y} r={i % 3 === 0 ? 2.2 : 1.4} fill={i % 2 ? '#8b8068' : '#a39983'} />
          ))}
          <path d="M8 44 24 38l14 6 16-8" fill="none" stroke="#7e7460" strokeWidth="1.2" strokeDasharray="3 3" />
          <text x="30" y="30" textAnchor="middle" fontSize="15" fontWeight="800" fill="#0e2247" opacity="0.55">?</text>
        </g>
      )}
      <path d={slab} fill="none" stroke="#0e2247" strokeWidth="2" strokeLinejoin="round" />
      <path d="M6 20 30 32l24-12M30 32v24" fill="none" stroke="#0e2247" strokeWidth="1.4" strokeLinejoin="round" />
    </svg>
  );
}

/** Bolt icons showing how big a power use is (1-4 bolts). */
export function UsageArt({ level }) {
  return (
    <svg width="64" height="40" viewBox="0 0 64 40" aria-hidden="true" style={{ flex: 'none' }}>
      {[0, 1, 2, 3].map((i) => (
        <path key={i} transform={`translate(${i * 15} 0)`} d="M9 2 2 21h6l-2 17L15 16H9Z" fill={i < level ? '#ffb81c' : '#d6dfec'} stroke={i < level ? '#f08a00' : '#c0cbdc'} strokeWidth="1.2" strokeLinejoin="round" />
      ))}
    </svg>
  );
}

/** Roof size drawing: a roof outline that grows with the size, with a person for scale. */
export function SizeArt({ level }) {
  const w = [26, 36, 46, 56][level];
  return (
    <svg width="64" height="54" viewBox="0 0 64 54" aria-hidden="true" style={{ flex: 'none' }}>
      <path d={`M${32 - w / 2} 36 ${32} ${36 - w * 0.32}L${32 + w / 2} 36 ${32} ${36 + w * 0.32}Z`} fill="#c9d3e3" stroke="#0e2247" strokeWidth="2" strokeLinejoin="round" />
      <path d={`M${32 - w / 2} 36v6L32 ${42 + w * 0.32}l${w / 2} -${w * 0.32}v-6`} fill="#9fb0cb" stroke="#0e2247" strokeWidth="2" strokeLinejoin="round" />
      <circle cx="56" cy="39" r="2.6" fill="#0e2247" /><path d="M56 42v7" stroke="#0e2247" strokeWidth="2.4" strokeLinecap="round" />
    </svg>
  );
}

/** Goal drawing: a bill with a fill level. */
export function GoalArt({ share }) {
  return (
    <svg width="64" height="56" viewBox="0 0 64 56" aria-hidden="true" style={{ flex: 'none' }}>
      <rect x="12" y="4" width="40" height="48" rx="6" fill="#fff" stroke="#0e2247" strokeWidth="2.2" />
      <clipPath id={`g${share}`}><rect x="14" y="6" width="36" height="44" rx="4" /></clipPath>
      <rect x="14" y={50 - 44 * share} width="36" height={44 * share} fill="#12805a" opacity="0.85" clipPath={`url(#g${share})`} />
      <path d="M20 14h24M20 22h16" stroke="#0e2247" strokeWidth="2" strokeLinecap="round" opacity="0.6" />
    </svg>
  );
}

/** Goal drawing for "earn from extra power": a bill that is already empty, plus coins coming in. */
export function RevenueArt() {
  return (
    <svg width="64" height="56" viewBox="0 0 64 56" aria-hidden="true" style={{ flex: 'none' }}>
      <rect x="6" y="4" width="36" height="48" rx="6" fill="#fff" stroke="#0e2247" strokeWidth="2.2" />
      <rect x="8" y="6" width="32" height="44" rx="4" fill="#12805a" opacity="0.85" />
      <path d="M14 14h20M14 22h12" stroke="#fff" strokeWidth="2" strokeLinecap="round" opacity="0.8" />
      <circle cx="47" cy="38" r="11" fill="#ffd25a" stroke="#f08a00" strokeWidth="2.2" />
      <text x="47" y="43" textAnchor="middle" fontSize="14" fontWeight="800" fill="#7a4a00">₹</text>
      <path d="M47 12v10M42 17l5-5 5 5" fill="none" stroke="#f08a00" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}
