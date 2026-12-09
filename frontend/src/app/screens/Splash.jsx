import { useEffect, useMemo, useRef } from 'react';
import { useT } from '../i18n';
import './splash.css';

/*
  The opening slideshow (about 10 seconds, skippable):
    1. Dawn: the sun rises over the Vadodara rooftops
    2. A ray of sunlight crosses the sky and lands on a solar panel
    3. The panels power a home
    4. SolarScope
  Everything is drawn with SVG and CSS (no image files), so it stays sharp on any
  phone and adds almost nothing to the app size.
*/

export const SPLASH_MS = 10800;

// Small seeded random so the "random" details are the same on every launch.
function rng(seed) {
  let s = seed;
  return () => {
    s = (s * 16807) % 2147483647;
    return (s - 1) / 2147483646;
  };
}

const lerp = (a, b, t) => a + (b - a) * t;
const lerp2 = (p, q, t) => [lerp(p[0], q[0], t), lerp(p[1], q[1], t)];
const fmt = (n) => n.toFixed(1);
const poly = (pts) => pts.map((p) => `${fmt(p[0])},${fmt(p[1])}`).join(' ');

/* ------------------------------------------------------------------ */
/* Scene 1: dawn over the rooftops                                     */
/* ------------------------------------------------------------------ */
function SceneDawn() {
  const stars = useMemo(() => {
    const r = rng(7);
    return Array.from({ length: 46 }, () => ({
      x: r() * 390, y: r() * 330, s: 0.5 + r() * 1.2, d: r() * 3,
    }));
  }, []);

  // Skyline: [x, width, height] on a baseline, with a few water tanks and one temple.
  const near = useMemo(() => {
    const r = rng(21);
    const out = [];
    let x = -10;
    while (x < 400) {
      const w = 26 + r() * 34;
      out.push({ x, w, h: 40 + r() * 70, tank: r() > 0.55, win: r() > 0.35 });
      x += w + (r() > 0.7 ? 6 : 0);
    }
    return out;
  }, []);
  const far = useMemo(() => {
    const r = rng(5);
    const out = [];
    let x = -20;
    while (x < 410) {
      const w = 22 + r() * 40;
      out.push({ x, w, h: 24 + r() * 52 });
      x += w;
    }
    return out;
  }, []);

  const BASE = 640;

  return (
    <div className="scene sceneA">
      <svg viewBox="0 0 390 844" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
        <defs>
          <linearGradient id="skyA" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="#030816" />
            <stop offset="0.3" stopColor="#0c2352" />
            <stop offset="0.5" stopColor="#4a3a78" />
            <stop offset="0.64" stopColor="#d9694a" />
            <stop offset="0.76" stopColor="#ffb25a" />
            <stop offset="1" stopColor="#ffd78a" />
          </linearGradient>
          <radialGradient id="sunDisc">
            <stop offset="0" stopColor="#fffdf0" />
            <stop offset="0.55" stopColor="#ffe08a" />
            <stop offset="1" stopColor="#ff9b2f" />
          </radialGradient>
          <radialGradient id="sunHalo">
            <stop offset="0" stopColor="#ffd37a" stopOpacity="0.9" />
            <stop offset="0.35" stopColor="#ff9f45" stopOpacity="0.45" />
            <stop offset="1" stopColor="#ff7a2e" stopOpacity="0" />
          </radialGradient>
          <linearGradient id="rayA" x1="0" y1="1" x2="0" y2="0">
            <stop offset="0" stopColor="#fff1c8" stopOpacity="0.55" />
            <stop offset="1" stopColor="#fff1c8" stopOpacity="0" />
          </linearGradient>
          <linearGradient id="haze" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="#ffb56a" stopOpacity="0" />
            <stop offset="1" stopColor="#ffb56a" stopOpacity="0.55" />
          </linearGradient>
          <filter id="blurSoft"><feGaussianBlur stdDeviation="5" /></filter>
          <filter id="blurCloud"><feGaussianBlur stdDeviation="7" /></filter>
        </defs>

        <rect width="390" height="844" fill="url(#skyA)" />

        <g className="stars">
          {stars.map((s, i) => (
            <circle key={i} cx={s.x} cy={s.y} r={s.s} fill="#fff"
              style={{ animationDelay: `${s.d}s` }} />
          ))}
        </g>

        {/* Sun, rising behind the skyline */}
        <g className="sunRise">
          <circle cx="215" cy="560" r="230" fill="url(#sunHalo)" />
          <g className="godrays" filter="url(#blurSoft)">
            {Array.from({ length: 13 }, (_, i) => {
              const a = (i - 6) * 11 * (Math.PI / 180);
              const len = 700;
              const w = 16 + (i % 3) * 10;
              const x2 = 215 + Math.sin(a) * len;
              const y2 = 560 - Math.cos(a) * len;
              const nx = Math.cos(a) * w;
              const ny = Math.sin(a) * w;
              return (
                <polygon key={i} fill="url(#rayA)" opacity={0.5 + (i % 2) * 0.25}
                  points={`215,560 ${fmt(x2 - nx)},${fmt(y2 - ny)} ${fmt(x2 + nx)},${fmt(y2 + ny)}`}
                  style={{ mixBlendMode: 'screen' }} />
              );
            })}
          </g>
          <circle cx="215" cy="560" r="36" fill="url(#sunDisc)" />
        </g>

        {/* Clouds lit from below */}
        <g className="clouds" filter="url(#blurCloud)">
          <ellipse cx="90" cy="470" rx="90" ry="11" fill="#ff9d63" opacity="0.8" />
          <ellipse cx="120" cy="462" rx="60" ry="8" fill="#ffd9a3" opacity="0.7" />
          <ellipse cx="320" cy="430" rx="80" ry="9" fill="#f08a6a" opacity="0.7" />
          <ellipse cx="300" cy="424" rx="48" ry="6" fill="#ffd1a0" opacity="0.6" />
          <ellipse cx="200" cy="360" rx="70" ry="6" fill="#9a6fa8" opacity="0.55" />
        </g>

        {/* Far skyline, hazy */}
        <g fill="#5a3f6c" opacity="0.9">
          {far.map((b, i) => (
            <rect key={i} x={b.x} y={BASE - b.h} width={b.w + 0.5} height={b.h + 120} />
          ))}
        </g>
        <rect x="0" y={BASE - 60} width="390" height="80" fill="url(#haze)" />

        {/* Near skyline with water tanks, a temple dome and a spire */}
        <g fill="#0a1128">
          {near.map((b, i) => (
            <g key={i}>
              <rect x={b.x} y={BASE - b.h + 20} width={b.w} height={b.h + 160} />
              {b.tank && (
                <>
                  <rect x={b.x + b.w * 0.25} y={BASE - b.h + 8} width={b.w * 0.4} height="13" rx="2" />
                  <rect x={b.x + b.w * 0.38} y={BASE - b.h + 21} width="2.5" height="4" />
                </>
              )}
            </g>
          ))}
          <path d="M300 660 V560 h28 V660 Z" />
          <path d="M300 560 q14 -34 28 0 Z" />
          <path d="M313 530 l1 -26 l1 26 Z" />
          <path d="M96 660 V588 h6 V660 Z M82 660 v-40 q18 -30 36 0 v40 Z" />
        </g>
        {/* Warm window lights that go out as the sun comes up */}
        <g className="windows" fill="#ffc86a">
          {near.filter((b) => b.win).map((b, i) => (
            <rect key={i} x={b.x + b.w * 0.3} y={BASE - b.h + 36 + (i % 3) * 14} width="3.2" height="4.4" />
          ))}
        </g>

        {/* Foreground roof with panels in silhouette, rim-lit by the sun */}
        <g>
          <rect x="0" y="742" width="390" height="102" fill="#060b1b" />
          <rect x="0" y="738" width="390" height="6" fill="#0d1531" />
          {[0, 1, 2].map((i) => (
            <g key={i}>
              <polygon fill="#08122b"
                points={`${150 + i * 78},742 ${168 + i * 78},690 ${226 + i * 78},694 ${214 + i * 78},742`} />
              <polyline fill="none" stroke="#ffb35c" strokeWidth="1.6" strokeOpacity="0.85"
                points={`${168 + i * 78},690 ${226 + i * 78},694 ${214 + i * 78},742`} />
              <line x1={158 + i * 78} y1="742" x2={170 + i * 78} y2="702" stroke="#0e1a3a" strokeWidth="0.7" />
              <line x1={174 + i * 78} y1="742" x2={187 + i * 78} y2="703" stroke="#0e1a3a" strokeWidth="0.7" />
            </g>
          ))}
        </g>
      </svg>
      <div className="vignette" />
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Scene 2: sunlight falls on a real solar panel photograph             */
/* ------------------------------------------------------------------ */
// The picture lives in public/splash/solar-panel.jpg. Replace that file with any
// portrait photo of solar panels (about 900 x 1600) and the opening will use it.
const PANEL_PHOTO = `${import.meta.env.BASE_URL}splash/solar-panel.jpg`;

function ScenePanel() {
  return (
    <div className="scene sceneB" style={{ '--t0': '2.7s' }}>
      <div className="photo"><img src={PANEL_PHOTO} alt="" decoding="async" /></div>
      {/* Warm light grows from the sun, runs down the glass, then settles on the cells. */}
      <div className="skyglow" />
      <div className="shaft wide" />
      <div className="shaft core" />
      <div className="pool" />
      <div className="sweep" />
      <div className="vignette" />
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Scene 3: the panels power a home                                    */
/* ------------------------------------------------------------------ */
function ScenePower() {
  const windows = [
    [92, 520], [180, 520], [268, 520], [92, 618], [268, 618],
  ];
  const panels = [0, 1, 2].map((i) => {
    const x = 100 + i * 66;
    return [[x, 428], [x + 56, 428], [x + 62, 466], [x - 6, 466]];
  });
  const panels2 = [0, 1, 2].map((i) => {
    const x = 100 + i * 66;
    return [[x - 6, 470], [x + 62, 470], [x + 68, 508], [x - 12, 508]];
  });

  return (
    <div className="scene sceneC" style={{ '--t0': '6.1s' }}>
      <svg viewBox="0 0 390 844" preserveAspectRatio="xMidYMid slice" aria-hidden="true" className="pullback">
        <defs>
          <linearGradient id="skyC" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="#3f8fe0" />
            <stop offset="0.55" stopColor="#9fd0f5" />
            <stop offset="1" stopColor="#ffeabd" />
          </linearGradient>
          <linearGradient id="wall" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0" stopColor="#f6ecd9" />
            <stop offset="1" stopColor="#dccdb2" />
          </linearGradient>
          <linearGradient id="panelC" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0" stopColor="#3b78d8" />
            <stop offset="0.6" stopColor="#14407f" />
            <stop offset="1" stopColor="#0b2a5c" />
          </linearGradient>
          <radialGradient id="sunC">
            <stop offset="0" stopColor="#fffef2" />
            <stop offset="0.3" stopColor="#fff0b0" stopOpacity="0.95" />
            <stop offset="1" stopColor="#ffd36a" stopOpacity="0" />
          </radialGradient>
          <radialGradient id="windowGlow">
            <stop offset="0" stopColor="#fff4c4" stopOpacity="1" />
            <stop offset="1" stopColor="#ffc24a" stopOpacity="0" />
          </radialGradient>
          <path id="wire" d="M158 508 C158 530 150 540 150 566 L150 580" />
        </defs>
        <rect width="390" height="844" fill="url(#skyC)" />
        <circle cx="330" cy="90" r="190" fill="url(#sunC)" />
        <g fill="#fff" opacity="0.85" filter="url(#blurCloud)">
          <ellipse cx="80" cy="150" rx="70" ry="14" />
          <ellipse cx="120" cy="140" rx="44" ry="12" />
          <ellipse cx="290" cy="250" rx="60" ry="11" />
        </g>

        {/* Ground */}
        <rect y="700" width="390" height="144" fill="#6f9c5a" />
        <rect y="700" width="390" height="14" fill="#8fb872" />
        {/* House */}
        <rect x="56" y="420" width="278" height="290" fill="url(#wall)" />
        <rect x="48" y="410" width="294" height="16" fill="#cbb994" />
        <rect x="56" y="426" width="278" height="6" fill="#00000022" />
        <rect x="150" y="640" width="62" height="70" rx="3" fill="#7a4f33" />
        <circle cx="200" cy="676" r="2.6" fill="#f3d27a" />
        {/* Water tank */}
        <rect x="288" y="378" width="34" height="32" rx="4" fill="#223049" />
        <rect x="294" y="410" width="3" height="10" fill="#223049" />
        <rect x="313" y="410" width="3" height="10" fill="#223049" />

        {/* Panels on the roof, tilted to face the sun */}
        {[panels, panels2].flat().map((p, i) => (
          <g key={i}>
            <polygon points={poly(p)} fill="#c9d3de" />
            <polygon points={poly(p.map(([x, y], k) => [
              x + (k === 0 || k === 3 ? 3 : -3), y + (k < 2 ? 3 : -3)]))} fill="url(#panelC)" />
            <polygon className="glint" fill="#fff" opacity="0.0"
              points={poly([p[0], [p[0][0] + 20, p[0][1]], [p[3][0] + 14, p[3][1]], p[3]])}
              style={{ animationDelay: `calc(var(--t0) + ${0.5 + i * 0.22}s)` }} />
          </g>
        ))}

        {/* Windows turn warm as power arrives */}
        {windows.map(([x, y], i) => (
          <g key={i}>
            <rect x={x} y={y} width="44" height="58" rx="3" fill="#2a3b57" />
            <rect className="winOn" x={x + 3} y={y + 3} width="38" height="52" rx="2" fill="#ffd36a"
              style={{ animationDelay: `calc(var(--t0) + ${0.9 + i * 0.22}s)` }} />
            <circle className="winGlow" cx={x + 22} cy={y + 29} r="52" fill="url(#windowGlow)"
              style={{ animationDelay: `calc(var(--t0) + ${0.9 + i * 0.22}s)`, mixBlendMode: 'screen' }} />
            <line x1={x + 22} y1={y + 3} x2={x + 22} y2={y + 55} stroke="#2a3b57" strokeWidth="1.6" />
          </g>
        ))}

        {/* Power flowing from panels to the home */}
        <use href="#wire" stroke="#1c2740" strokeWidth="3" fill="none" />
        <use href="#wire" className="wireGlow" stroke="#ffd45c" strokeWidth="1.6" fill="none" />
        {[0, 1, 2, 3, 4].map((i) => (
          <circle key={i} r="3.4" fill="#fff7c9" opacity="0">
            <set attributeName="opacity" to="1" begin={`${6.6 + i * 0.32}s`} />
            <animateMotion dur="1.6s" begin={`${6.6 + i * 0.32}s`} repeatCount="indefinite"
              path="M158 508 C158 530 150 540 150 566 L150 580" />
          </circle>
        ))}
        <rect x="132" y="578" width="40" height="30" rx="3" fill="#cfd6df" stroke="#9aa6b5" />
        <circle className="meterPulse" cx="152" cy="593" r="6" fill="#2fcf7e" />

        {/* Trees */}
        <g fill="#3f7a3a">
          <circle cx="24" cy="690" r="30" />
          <circle cx="362" cy="684" r="34" />
        </g>
        <rect x="21" y="700" width="6" height="22" fill="#5b3b25" />
        <rect x="359" y="700" width="6" height="22" fill="#5b3b25" />
      </svg>
      <div className="vignette light" />
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Scene 4: SolarScope                                                  */
/* ------------------------------------------------------------------ */
function LogoMark() {
  // A solar cell (cut corners, bus bars) with a sun rising from its corner.
  return (
    <svg className="logoMark" viewBox="0 0 140 140" aria-hidden="true">
      <defs>
        <linearGradient id="lmCell" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#4d94f0" />
          <stop offset="1" stopColor="#12408a" />
        </linearGradient>
        <radialGradient id="lmSun">
          <stop offset="0" stopColor="#fffbe6" />
          <stop offset="0.6" stopColor="#ffd25a" />
          <stop offset="1" stopColor="#ff9d2e" />
        </radialGradient>
        <radialGradient id="lmGlow">
          <stop offset="0" stopColor="#ffd37a" stopOpacity="0.9" />
          <stop offset="1" stopColor="#ffd37a" stopOpacity="0" />
        </radialGradient>
      </defs>
      <circle className="lmGlow" cx="104" cy="36" r="64" fill="url(#lmGlow)" />
      <g className="lmRays" stroke="#ffd25a" strokeLinecap="round" strokeWidth="4">
        {Array.from({ length: 10 }, (_, i) => {
          const a = ((i * 36 - 90) * Math.PI) / 180;
          return (
            <line key={i} x1={104 + Math.cos(a) * 30} y1={36 + Math.sin(a) * 30}
              x2={104 + Math.cos(a) * 41} y2={36 + Math.sin(a) * 41} />
          );
        })}
      </g>
      <path className="lmCellShape" fill="url(#lmCell)" stroke="#d9e8ff" strokeWidth="2.5"
        d="M26 20 H78 L112 54 V112 Q112 120 104 120 H34 Q26 120 26 112 Z" />
      <g stroke="#dbe9ff" strokeOpacity="0.7" strokeWidth="1.8" className="lmLines">
        <line x1="50" y1="34" x2="50" y2="118" />
        <line x1="70" y1="30" x2="70" y2="118" />
        <line x1="90" y1="60" x2="90" y2="118" />
        <line x1="28" y1="64" x2="110" y2="64" strokeOpacity="0.35" />
        <line x1="28" y1="90" x2="110" y2="90" strokeOpacity="0.35" />
      </g>
      <circle className="lmSun" cx="104" cy="36" r="21" fill="url(#lmSun)" />
    </svg>
  );
}

function SceneLogo({ tagline }) {
  const letters = 'SolarScope'.split('');
  return (
    <div className="scene sceneD" style={{ '--t0': '7.9s' }}>
      <div className="logoGlow" />
      <div className="logoStack">
        <LogoMark />
        <h1 className="wordmark" aria-label="SolarScope">
          {letters.map((ch, i) => (
            <span key={i} style={{ animationDelay: `calc(var(--t0) + ${0.65 + i * 0.055}s)` }} aria-hidden="true">{ch}</span>
          ))}
        </h1>
        <p className="tagline">{tagline}</p>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
export default function Splash({ onDone }) {
  const { t } = useT();
  const done = useRef(false);
  const reduce = useMemo(
    () => window.matchMedia?.('(prefers-reduced-motion: reduce)').matches,
    [],
  );

  const finish = () => {
    if (done.current) return;
    done.current = true;
    onDone();
  };

  useEffect(() => {
    const timer = setTimeout(finish, reduce ? 1600 : SPLASH_MS);
    return () => clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (reduce) {
    return (
      <div className="splash reduced" role="presentation">
        <SceneLogo tagline={t('splash.tagline')} />
      </div>
    );
  }

  return (
    <div className="splash" role="presentation">
      <SceneDawn />
      <ScenePanel />
      <ScenePower />
      <SceneLogo tagline={t('splash.tagline')} />
      <button type="button" className="skip" onClick={finish}>{t('splash.skip')}</button>
    </div>
  );
}
