import { useEffect, useMemo, useState } from 'react';
import { Bar, CartesianGrid, ComposedChart, Line, ResponsiveContainer, XAxis, YAxis } from 'recharts';
import { downloadLoadProfile, loadProfile } from '../../api';
import { n1 } from '../fmt';
import { useT } from '../i18n';
import { applianceLabel } from '../i18n/labels';
import { Icon, Tip } from './ui';

// 0 = whole year; 5 = May (summer); 7 = July (monsoon); 12 = December (winter)
const PERIODS = [0, 5, 7, 12];
const LOCALE = { en: 'en-IN', hi: 'hi-IN', gu: 'gu-IN' };

/**
 * Hour-by-hour plan for the appliances picked above: when in the day to run
 * each one so it uses the panels' own power. It is an optional extra: it loads
 * on its own, and if it fails the rest of the Tips tab is untouched.
 */
export default function HourlyPlan({ request }) {
  const { t, lang } = useT();
  const [month, setMonth] = useState(0);
  const [state, setState] = useState({ data: null, error: null });
  const [busy, setBusy] = useState(false);
  const key = JSON.stringify({ ...request, month });

  const hour = useMemo(() => {
    const f = new Intl.DateTimeFormat(LOCALE[lang] || 'en-IN', { hour: 'numeric' });
    return (h) => f.format(new Date(2000, 0, 1, h));
  }, [lang]);

  useEffect(() => {
    const controller = new AbortController();
    const timer = setTimeout(async () => {
      try {
        const data = await loadProfile({ ...request, month }, controller.signal);
        setState({ data, error: null });
      } catch (err) {
        if (err.name !== 'AbortError') setState((s) => ({ ...s, error: err.message }));
      }
    }, 250);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);

  async function download() {
    setBusy(true);
    try {
      const blob = await downloadLoadProfile({ ...request, month });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'solarscope-load-shifting-plan.xlsx';
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (err) {
      setState((s) => ({ ...s, error: err.message }));
    } finally {
      setBusy(false);
    }
  }

  const { data, error } = state;
  const picked = request.appliances?.length > 0;
  const rows = data?.rows.map((r) => ({
    h: hour(r.hour),
    home: +r.demand_kwh.toFixed(3),
    moved: +r.shifted_in_kwh.toFixed(3),
    solar: +r.solar_kwh.toFixed(3),
  }));
  const s = data?.summary;

  return (
    <section className="card stack" aria-labelledby="hp-title">
      <h2 id="hp-title">{t('hp.title')}</h2>
      <p className="muted">{t('hp.d')}</p>

      <div className="stack sm">
        <strong>{t('hp.period')}</strong>
        <div className="chips" role="group" aria-label={t('hp.period')}>
          {PERIODS.map((m) => (
            <button key={m} type="button" className={`chip ${month === m ? 'on' : ''}`} aria-pressed={month === m} onClick={() => setMonth(m)}>
              {t(`hp.p.${m}`)}
            </button>
          ))}
        </div>
      </div>

      {!picked && <Tip>{t('hp.none')}</Tip>}
      {error && !data && <p className="muted"><Icon.info size={16} /> {t('hp.err')}</p>}
      {!data && !error && <p className="muted" role="status">{t('hp.loading')}</p>}

      {data && picked && (
        <>
          <div role="img" aria-label={t('hp.alt')} style={{ width: '100%', height: 230 }}>
            <ResponsiveContainer>
              <ComposedChart data={rows} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
                <CartesianGrid stroke="#e3eaf5" vertical={false} />
                <XAxis dataKey="h" interval={1} tick={{ fontSize: 11, fill: '#46556f' }} tickLine={false} axisLine={false} />
                <YAxis width={34} tick={{ fontSize: 12, fill: '#46556f' }} tickLine={false} axisLine={false} />
                <Bar dataKey="home" stackId="a" fill="#9fb4d6" isAnimationActive={false} />
                <Bar dataKey="moved" stackId="a" fill="#f08a00" isAnimationActive={false} />
                <Line type="monotone" dataKey="solar" stroke="#12805a" strokeWidth={3} dot={false} isAnimationActive={false} />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
          <div className="chips" aria-hidden="true" style={{ gap: '0.4rem 1rem', fontSize: '0.9rem', fontWeight: 700 }}>
            <span><span style={{ color: '#9fb4d6' }}>■</span> {t('hp.legend.home')}</span>
            <span><span style={{ color: '#f08a00' }}>■</span> {t('hp.legend.moved')}</span>
            <span><span style={{ color: '#12805a' }}>━</span> {t('hp.legend.solar')}</span>
          </div>

          <div className="stack sm">
            <strong>{t('hp.when')}</strong>
            {data.schedule.map((a) => (
              <div key={a.appliance_key} className="cell"><div className="in" style={{ display: 'flex', justifyContent: 'space-between', gap: '0.8rem', flexWrap: 'wrap' }}>
                <span style={{ fontWeight: 700 }}>{applianceLabel(t, a.appliance_key, a.label)}</span>
                <span style={{ color: a.window_start == null ? 'var(--muted, #46556f)' : 'var(--leaf)', fontWeight: 800 }}>
                  {a.window_start == null ? t('hp.nofit') : `${hour(a.window_start)} – ${hour(a.window_end)}`}
                </span>
              </div></div>
            ))}
          </div>

          <div className="cell on"><div className="in stack sm">
            <span>{t('hp.moved', { u: n1(s.placed_kwh_per_day) })}</span>
            {s.self_consumption_before_pct != null && (
              <span style={{ fontWeight: 800 }}>
                {t('hp.self')}: {Math.round(s.self_consumption_before_pct)}% → {Math.round(s.self_consumption_after_pct)}%
              </span>
            )}
            {s.unplaced_kwh_per_day > 0.05 && <span className="muted">{t('hp.unfit', { u: n1(s.unplaced_kwh_per_day) })}</span>}
          </div></div>

          <button type="button" className="btn ghost" onClick={download} disabled={busy}>
            {busy ? t('hp.excel.busy') : t('hp.excel')}
          </button>
          <p className="muted" style={{ fontSize: '0.9rem' }}>{t('hp.note')}</p>
        </>
      )}
    </section>
  );
}
