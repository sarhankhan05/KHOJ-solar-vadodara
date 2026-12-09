import { useEffect, useRef } from 'react';
import { useT } from '../i18n';
import { speak, stopSpeaking, useCanSpeak } from '../speech';

/* ---------- Icons (24px, stroke style, inherit colour) ---------- */
const P = { fill: 'none', stroke: 'currentColor', strokeWidth: 2.2, strokeLinecap: 'round', strokeLinejoin: 'round' };
const Svg = ({ children, size = 24, ...rest }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden="true" {...rest}>{children}</svg>
);
export const Icon = {
  home: (p) => <Svg {...p}><path {...P} d="M3 11.5 12 4l9 7.5M5.5 10v9.5h13V10" /><path {...P} d="M10 19.5v-5h4v5" /></Svg>,
  coin: (p) => <Svg {...p}><circle {...P} cx="12" cy="12" r="9" /><path {...P} d="M8.5 7.5h7M8.5 11h7M10 7.5c4 0 4 5 0 5H8.5l6 4.5" /></Svg>,
  panel: (p) => <Svg {...p}><path {...P} d="M5 5h14l2 11H3L5 5Z" /><path {...P} d="M12 5v11M4 10.5h16M8 21h8" /></Svg>,
  bulb: (p) => <Svg {...p}><path {...P} d="M9 18h6M10 21h4M12 3a6 6 0 0 0-3.5 10.9c.6.5 1 1.2 1 2.1h5c0-.9.4-1.6 1-2.1A6 6 0 0 0 12 3Z" /></Svg>,
  person: (p) => <Svg {...p}><circle {...P} cx="12" cy="8" r="4" /><path {...P} d="M4 21c1-4 4-6 8-6s7 2 8 6" /></Svg>,
  speaker: (p) => <Svg {...p}><path {...P} d="M4 9.5v5h4l5 4v-13l-5 4H4ZM16.5 9a4 4 0 0 1 0 6M19 6.5a7.5 7.5 0 0 1 0 11" /></Svg>,
  back: (p) => <Svg {...p}><path {...P} d="m15 5-7 7 7 7" /></Svg>,
  check: (p) => <Svg {...p}><path {...P} strokeWidth="3" d="m5 12.5 4.5 4.5L19 7.5" /></Svg>,
  camera: (p) => <Svg {...p}><path {...P} d="M4 8h3l1.5-2.5h7L17 8h3v11H4V8Z" /><circle {...P} cx="12" cy="13.5" r="3.5" /></Svg>,
  bolt: (p) => <Svg {...p}><path {...P} d="M13 2 5 13.5h6L10 22l8-11.5h-6L13 2Z" /></Svg>,
  info: (p) => <Svg {...p}><circle {...P} cx="12" cy="12" r="9" /><path {...P} d="M12 11v6M12 7.5v.2" /></Svg>,
  close: (p) => <Svg {...p}><path {...P} d="m6 6 12 12M18 6 6 18" /></Svg>,
  doc: (p) => <Svg {...p}><path {...P} d="M7 3h7l4 4v14H7V3ZM14 3v4h4M10 12h5M10 16h5" /></Svg>,
  leaf: (p) => <Svg {...p}><path {...P} d="M5 19c0-8 5-13 14-14 0 9-5 14-13 14M5 19c2-4 5-7 9-9" /></Svg>,
};

/* ---------- Read-aloud: only shown when this phone has a voice for the language ---------- */
export function Listen({ text }) {
  const { t, lang } = useT();
  const can = useCanSpeak(lang);
  useEffect(() => stopSpeaking, []);
  if (!can) return null;
  return (
    <button type="button" className="listen" onClick={() => speak(text, lang)} aria-label={t('ui.listen')}>
      <Icon.speaker size={22} /> <span>{t('ui.listen')}</span>
    </button>
  );
}

export function Tip({ children }) {
  return (
    <div className="tip"><Icon.bulb size={22} /><div>{children}</div></div>
  );
}

export function Notice({ kind = 'warn', children }) {
  return <div className={`notice ${kind}`} role={kind === 'error' ? 'alert' : undefined}>{children}</div>;
}

/** Cell-cornered answer card. `art` is a small illustration shown at the start. */
export function Choice({ on, title, sub, art, onClick }) {
  return (
    <button type="button" className={`choice cell ${on ? 'on' : ''}`} onClick={onClick} aria-pressed={on}>
      <span className="in">
        {art}
        <span>
          <span className="title">{title}</span>
          {sub && <span className="sub" style={{ display: 'block' }}>{sub}</span>}
        </span>
        <span className="tick" aria-hidden="true">{on && <Icon.check size={16} />}</span>
      </span>
    </button>
  );
}

/** Big +/- number control that also accepts typing. Calls onChange only with valid numbers. */
export function Stepper({ value, onChange, min, max, step = 1, unit, label, decimals = 0 }) {
  const { t } = useT();
  const ref = useRef(null);
  const clamp = (n) => Math.min(max, Math.max(min, n));
  const set = (n) => onChange(Number(clamp(n).toFixed(decimals)));
  useEffect(() => {
    if (ref.current && document.activeElement !== ref.current) ref.current.value = String(value);
  }, [value]);
  return (
    <div className="stepper">
      <button type="button" className="pm" disabled={value <= min} onClick={() => set(value - step)} aria-label={t('ui.less')}>−</button>
      <div className="val">
        <input
          ref={ref} type="text" inputMode="decimal" defaultValue={String(value)} aria-label={label}
          onChange={(e) => {
            const n = parseFloat(e.target.value.replace(',', '.'));
            if (Number.isFinite(n) && n >= min && n <= max) onChange(n);
          }}
          onBlur={(e) => { e.target.value = String(value); }}
        />
        {unit && <div className="unit">{unit}</div>}
      </div>
      <button type="button" className="pm" disabled={value >= max} onClick={() => set(value + step)} aria-label={t('ui.more')}>+</button>
    </div>
  );
}

/** A bottom sheet for secondary tasks (scan a bill, change a setting). */
export function Sheet({ title, onClose, children }) {
  const { t } = useT();
  useEffect(() => {
    const onKey = (e) => e.key === 'Escape' && onClose();
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose]);
  return (
    <div className="sheet-wrap" role="dialog" aria-modal="true" aria-label={title}>
      <button type="button" className="sheet-scrim" onClick={onClose} aria-label={t('ui.close')} />
      <div className="sheet">
        <div className="sheet-head">
          <h2>{title}</h2>
          <button type="button" className="iconbtn" onClick={onClose} aria-label={t('ui.close')}><Icon.close /></button>
        </div>
        <div className="sheet-body">{children}</div>
      </div>
    </div>
  );
}
