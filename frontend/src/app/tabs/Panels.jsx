import { Icon, Listen } from '../components/ui';
import { n1 } from '../fmt';
import { useT } from '../i18n';
import { shadingLabel } from '../i18n/labels';
import { useStore } from '../store';

const SHADES = ['None', 'Low', 'Moderate', 'High'];

export default function Panels({ data, meta }) {
  const { t, lang } = useT();
  const { profile, patchProfile } = useStore();
  const mod = data.hardware.recommended_module;
  const inv = data.hardware.inverter;
  const usedPct = mod ? Math.min(100, (mod.roof_area_m2 / profile.roof_m2) * 100) : 0;
  const scores = [...data.panels.scores].sort((a, b) => b.match_pct - a.match_pct);
  const best = scores[0];
  const factor = (k) => (meta.factor_labels[k] ? t(`factor.${k}`) : k);

  return (
    <div className="stack pad" style={{ paddingTop: 'calc(1rem + var(--safe-top))' }}>
      <h1>{t('panels.title')}</h1>
      <div><Listen text={mod ? t('panels.say', { n: mod.panel_count, w: Math.round(mod.wattage_wp) }) : t('panels.title')} /></div>

      {mod && (
        <div className="cell on"><div className="in stack">
          <div className="row" style={{ alignItems: 'flex-end', gap: '1.2rem' }}>
            <div><div className="big-num" style={{ fontSize: '3.4rem' }}>{mod.panel_count}</div><div className="muted">{t('panels.count')}</div></div>
            <div><div className="big-num" style={{ fontSize: '2rem' }}>{Math.round(mod.wattage_wp)}<small style={{ fontSize: '1rem' }}> W</small></div><div className="muted">{t('panels.each')}</div></div>
          </div>
          <div className="gridfill" aria-hidden="true">
            {Array.from({ length: mod.panel_count }, (_, i) => <span key={i} style={{ animationDelay: `${i * 60}ms` }} />)}
          </div>
          <div>
            <div className="row" style={{ justifyContent: 'space-between' }}><span>{t('panels.roofUsed')}</span><strong>{Math.round(usedPct)}%</strong></div>
            <div className="meter"><div style={{ width: `${usedPct}%` }} /></div>
            <p className="muted" style={{ marginTop: '0.4rem', fontSize: '0.92rem' }}>{mod.fits_roof ? t('panels.fits') : t('panels.nofit')}</p>
          </div>
          <p className="muted">{t('panels.inverter', { kw: n1(inv.ac_kw) })}</p>
        </div></div>
      )}

      <div className="card stack">
        <h2>{t('panels.shade')}</h2>
        <p className="muted">{t('panels.shade.d')}</p>
        <div className="chips" role="group" aria-label={t('panels.shade')}>
          {SHADES.map((s) => (
            <button key={s} type="button" className={`chip ${profile.shading === s ? 'on' : ''}`} aria-pressed={profile.shading === s} onClick={() => patchProfile({ shading: s })}>
              {shadingLabel(t, s)}
            </button>
          ))}
        </div>
      </div>

      {best && (
        <div className="card stack">
          <h2>{t('panels.best')}</h2>
          <div className="row" style={{ justifyContent: 'space-between', alignItems: 'baseline' }}>
            <span className="big-num" style={{ fontSize: '1.6rem' }}>{best.option.label}</span>
            <span className="big-num" style={{ color: 'var(--leaf)', fontSize: '1.8rem' }}>{Math.round(best.match_pct)}%</span>
          </div>
          <p><Icon.check size={18} /> {t('panels.strong', { f: factor(best.strongest_factor) })}</p>
          <p className="muted">{t('panels.weak', { f: factor(best.weakest_factor) })}</p>
          <details className="more">
            <summary>{t('panels.others')}</summary>
            <div className="stack sm" style={{ marginTop: '0.6rem' }}>
              {scores.slice(1).map((s) => (
                <div key={s.option.key}>
                  <div className="row" style={{ justifyContent: 'space-between' }}><span>{s.option.label}</span><strong>{Math.round(s.match_pct)}%</strong></div>
                  <div className="meter small"><div style={{ width: `${s.match_pct}%` }} /></div>
                </div>
              ))}
            </div>
          </details>
        </div>
      )}
      {lang === 'en' && data.sizing.flags.length > 0 && data.sizing.flags.map((f, i) => <div key={i} className="notice warn">{f}</div>)}
      {lang !== 'en' && data.sizing.flags.length > 0 && <div className="notice warn">{t('panels.flags')}</div>}
    </div>
  );
}
