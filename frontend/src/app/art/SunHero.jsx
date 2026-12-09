import { useMemo } from 'react';
import { dayPhase } from '../fmt';

const SKY = {
  dawn: ['#ff9a5a', '#ffd9a0', '#ffe9c4'],
  day: ['#2f86e6', '#7cc0f5', '#d4ecff'],
  dusk: ['#3b2a73', '#e2677a', '#ffc27a'],
  night: ['#060e27', '#12275e', '#25427f'],
};

/**
 * The home picture: a house with the person's own number of panels, under a sky
 * that matches the time of day. The sun travels along its real daily arc and sends
 * a ray onto the roof. At night the panels rest and the windows glow.
 */
export default function SunHero({ panels = 6 }) {
  const phase = useMemo(() => dayPhase(), []);
  const [c0, c1, c2] = SKY[phase.name];
  const night = phase.name === 'night';
  const t = Math.min(1, Math.max(0, (phase.h - 6) / 13));
  const sx = 46 + 298 * t;
  const sy = 124 - 82 * Math.sin(Math.PI * t);
  const sunColor = phase.name === 'day' ? '#fff3b0' : '#ffd08a';
  const n = Math.max(1, Math.min(8, panels));
  const rows = n > 4 ? 2 : 1;
  const cols = Math.ceil(n / rows);
  const stars = useMemo(() => Array.from({ length: 26 }, (_, i) => [(i * 97) % 390, 6 + ((i * 53) % 110), 0.6 + ((i * 7) % 5) * 0.25]), []);

  return (
    <svg className="sunhero" viewBox="0 0 390 250" preserveAspectRatio="xMidYMax slice" role="img"
      aria-label={`${n} solar panels on a house, ${night ? 'at night' : 'in the sun'}`}>
      <defs>
        <linearGradient id="hsky" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor={c0} /><stop offset="0.6" stopColor={c1} /><stop offset="1" stopColor={c2} />
        </linearGradient>
        <radialGradient id="hsun"><stop offset="0" stopColor="#fff" /><stop offset="0.35" stopColor={sunColor} /><stop offset="1" stopColor="#ffb81c" stopOpacity="0" /></radialGradient>
        <linearGradient id="hpanel" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#4d94f0" /><stop offset="0.6" stopColor="#1b4f9e" /><stop offset="1" stopColor="#0f2f66" /></linearGradient>
        <linearGradient id="hbeam" gradientUnits="userSpaceOnUse" x1={sx} y1={sy} x2="195" y2="140">
          <stop offset="0" stopColor="#fff6d0" stopOpacity="0.1" /><stop offset="1" stopColor="#fff6d0" stopOpacity="0.85" />
        </linearGradient>
        <filter id="hblur"><feGaussianBlur stdDeviation="6" /></filter>
      </defs>
      <rect width="390" height="250" fill="url(#hsky)" />
      {night && stars.map(([x, y, r], i) => <circle key={i} cx={x} cy={y} r={r} fill="#fff" className="hstar" style={{ animationDelay: `${(i % 6) * 0.5}s` }} />)}

      {night ? (
        <g transform="translate(300 52)">
          <circle r="22" fill="#f4f1de" />
          <circle cx="9" cy="-4" r="20" fill="#12275e" />
        </g>
      ) : (
        <g>
          <circle cx={sx} cy={sy} r="74" fill="url(#hsun)" opacity="0.8" />
          <g className="hrays" style={{ transformOrigin: `${sx}px ${sy}px` }} stroke={phase.name === 'day' ? '#fff3b0' : '#ffe0a8'} strokeWidth="3" strokeLinecap="round" opacity="0.8">
            {Array.from({ length: 16 }, (_, i) => {
              const a = (i / 16) * Math.PI * 2;
              return <line key={i} x1={sx + Math.cos(a) * 30} y1={sy + Math.sin(a) * 30} x2={sx + Math.cos(a) * (i % 2 ? 40 : 48)} y2={sy + Math.sin(a) * (i % 2 ? 40 : 48)} />;
            })}
          </g>
          <circle cx={sx} cy={sy} r="22" fill="#fffbe6" />
          <polygon points={`${sx - 5},${sy} ${sx + 5},${sy} 205,142 185,142`} fill="url(#hbeam)" filter="url(#hblur)" className="hbeam" style={{ mixBlendMode: 'screen' }} />
        </g>
      )}

      {/* Far hills and ground */}
      <path d="M0 214c50-26 90-30 140-12s100 16 130-4 80-14 120 8v44H0Z" fill={night ? '#0b1a44' : phase.name === 'dusk' ? '#6a4a7d' : '#8fc6a2'} />
      <path d="M0 226c60-12 110-8 170 0s140 8 220-4v28H0Z" fill={night ? '#08122e' : phase.name === 'dusk' ? '#4a3560' : '#5fa57a'} />

      {/* House */}
      <g>
        <rect x="116" y="150" width="158" height="78" fill={night ? '#1d2c52' : '#f6ecd9'} />
        <rect x="108" y="144" width="174" height="10" fill={night ? '#15213f' : '#cbb994'} />
        <rect x="178" y="188" width="34" height="40" rx="3" fill={night ? '#3a2b30' : '#7a4f33'} />
        {[[130, 168], [236, 168]].map(([x, y], i) => (
          <g key={i}>
            <rect x={x} y={y} width="26" height="30" rx="2" fill="#26355a" />
            <rect x={x + 2} y={y + 2} width="22" height="26" rx="1.5" fill={night ? '#ffd36a' : '#bfdcf5'} />
            <path d={`M${x + 13} ${y + 2}v26M${x + 2} ${y + 15}h22`} stroke="#26355a" strokeWidth="1.4" />
          </g>
        ))}
        {/* Water tank */}
        <rect x="248" y="124" width="22" height="20" rx="3" fill={night ? '#0f1a38' : '#223049'} />
        {/* Panels: this is the person's own count */}
        {Array.from({ length: n }, (_, k) => {
          const r = Math.floor(k / cols);
          const c = k % cols;
          const rowCount = r === rows - 1 ? n - r * cols : cols;
          const w = 36;
          const x0 = 195 - (rowCount * w) / 2 + c * w;
          const yb = 144 - r * 20;
          return (
            <g key={k} className="hpanelg" style={{ animationDelay: `${0.4 + k * 0.09}s` }}>
              <polygon points={`${x0},${yb} ${x0 + w - 3},${yb} ${x0 + w + 1},${yb - 17} ${x0 + 4},${yb - 17}`} fill="#c9d3de" />
              <polygon points={`${x0 + 2.5},${yb - 1.5} ${x0 + w - 5},${yb - 1.5} ${x0 + w - 1.5},${yb - 15.5} ${x0 + 5.5},${yb - 15.5}`} fill="url(#hpanel)" />
              {!night && <polygon className="hglint" points={`${x0 + 5},${yb - 2} ${x0 + 12},${yb - 2} ${x0 + 14},${yb - 15} ${x0 + 7},${yb - 15}`} fill="#fff" style={{ animationDelay: `${k * 0.25}s` }} />}
            </g>
          );
        })}
      </g>
    </svg>
  );
}
