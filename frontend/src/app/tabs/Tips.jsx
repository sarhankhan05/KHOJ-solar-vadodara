import HourlyPlan from '../components/HourlyPlan';
import { Icon, Listen, Tip } from '../components/ui';
import { n1, rs } from '../fmt';
import { useT } from '../i18n';
import { applianceLabel } from '../i18n/labels';
import { adviceText } from '../i18n/tips';
import { useStore } from '../store';

const GROUPS = ['high', 'medium', 'info'];

export default function Tips({ data, meta, request }) {
  const { t, lang } = useT();
  const { profile, patchProfile } = useStore();
  const shift = data.load_shift;
  const picked = profile.appliances;
  const toggle = (k) => patchProfile({ appliances: picked.includes(k) ? picked.filter((x) => x !== k) : [...picked, k] });

  return (
    <div className="stack pad" style={{ paddingTop: 'calc(1rem + var(--safe-top))' }}>
      <h1>{t('tips.title')}</h1>
      <div><Listen text={t('tips.title')} /></div>

      {GROUPS.map((g) => {
        const items = data.advice.filter((a) => a.priority === g);
        if (!items.length) return null;
        return (
          <section key={g} className="stack sm">
            <h2 className={`tipgroup ${g}`}>{t(`tips.${g}`)}</h2>
            {items.map((a) => {
              const x = adviceText(t, lang, a);
              return (
                <div key={a.title} className={`cell ${g === 'high' ? 'on' : ''}`}><div className="in stack sm">
                  <strong className="advtitle">{x.title}</strong>
                  <p>{x.body}</p>
                  {x.original && <details className="more"><summary>{t('tips.english')}</summary><p className="muted" lang="en">{x.original}</p></details>}
                </div></div>
              );
            })}
          </section>
        );
      })}

      <section className="card stack">
        <h2>{t('shift.title')}</h2>
        <p className="muted">{t('shift.d')}</p>
        <div className="chips" role="group" aria-label={t('shift.title')}>
          {meta.appliances.map((a) => (
            <button key={a.key} type="button" className={`chip ${picked.includes(a.key) ? 'on' : ''}`} aria-pressed={picked.includes(a.key)} onClick={() => toggle(a.key)}>
              {applianceLabel(t, a.key, a.label)}
            </button>
          ))}
        </div>
        <label className="switch">
          <input type="checkbox" checked={profile.smart_meter} onChange={(e) => patchProfile({ smart_meter: e.target.checked })} />
          <span className="track" aria-hidden="true" />
          <span>{t('shift.smart')}</span>
        </label>
        <div className="stack sm">
          <strong>{t('shift.share')} ({Math.round((profile.shift_share ?? 0.5) * 100)}%)</strong>
          <div className="chips" role="group" aria-label={t('shift.share')}>
            {[0.25, 0.5, 0.75, 1.0].map((v) => (
              <button
                key={v}
                type="button"
                className={`chip ${Math.abs((profile.shift_share ?? 0.5) - v) < 0.01 ? 'on' : ''}`}
                aria-pressed={Math.abs((profile.shift_share ?? 0.5) - v) < 0.01}
                onClick={() => patchProfile({ shift_share: v })}
              >
                {Math.round(v * 100)}%
              </button>
            ))}
          </div>
        </div>
        {picked.length === 0 ? (
          <Tip>{t('shift.none')}</Tip>
        ) : (
          <div className="cell on"><div className="in stack sm">
            <span className="muted">{t('shift.value')}</span>
            <span className="big-num" style={{ fontSize: '2.2rem', color: 'var(--leaf)' }}>{rs(shift.annual_value_inr)}<small style={{ fontSize: '1rem' }}> {t('unit.peryear')}</small></span>
            {shift.bill_reduction_pct != null && (
              <span style={{ fontWeight: 700, fontSize: '0.95rem' }}>{t('shift.billCut', { p: n1(shift.bill_reduction_pct) })}</span>
            )}
            <span className="muted">{t('shift.units', { u: n1(shift.shiftable_kwh_per_day) })}</span>
          </div></div>
        )}
        {lang === 'en' && shift.notes.map((n, i) => <p key={i} className="muted" style={{ fontSize: '0.92rem' }}><Icon.info size={16} /> {n}</p>)}
        {lang !== 'en' && shift.notes.length > 0 && (
          <details className="more">
            <summary>{t('shift.notesTitle')} ({t('tips.english')})</summary>
            <div className="stack sm" style={{ marginTop: '0.4rem' }}>
              {shift.notes.map((n, i) => <p key={i} className="muted" lang="en" style={{ fontSize: '0.9rem' }}><Icon.info size={16} /> {n}</p>)}
            </div>
          </details>
        )}
      </section>

      {request && <HourlyPlan request={request} />}
    </div>
  );
}
