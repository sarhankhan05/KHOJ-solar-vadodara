import { useEffect, useMemo, useState } from 'react';
import { ApiError, downloadShiftGuide, getShiftCatalog, shiftGuide } from '../../../api';
import { n0, n1, rs } from '../../fmt';
import { useT } from '../../i18n';
import { applianceLabel } from '../../i18n/labels';
import { useStore } from '../../store';
import { Icon, Notice, Tip } from '../ui';
import { BalanceChart, DayChart, MoneyBars, SunMap, SweepChart, Timeline, YearChart } from './ShiftCharts';
import { rsSigned, useClock } from './shiftFmt';
import { useShiftConfig } from './useShiftConfig';
import './shift.css';

const PRESENCE = ['mostly', 'sometimes', 'rarely'];
const SHARES = [0.25, 0.5, 0.75, 1.0];
const VIEWS = ['plan', 'day', 'year', 'money', 'file'];
const SEASONS = [{ i: 4, k: 'hp.p.5' }, { i: 6, k: 'hp.p.7' }, { i: 11, k: 'hp.p.12' }];
const PRIORITY = { 1: 'high', 2: 'medium', 3: 'info' };

function Switch({ checked, onChange, children }) {
  return (
    <label className="switch">
      <input type="checkbox" checked={checked} onChange={(e) => onChange(e.target.checked)} />
      <span className="track" aria-hidden="true" />
      <span>{children}</span>
    </label>
  );
}

function Chips({ label, options, value, onPick }) {
  return (
    <div className="chips" role="group" aria-label={label}>
      {options.map((o) => (
        <button key={o.key} type="button" className={`chip ${value === o.key ? 'on' : ''}`} aria-pressed={value === o.key} onClick={() => onPick(o.key)}>
          {o.label}
        </button>
      ))}
    </div>
  );
}

/**
 * The load-shifting guide: asks a few plain questions, then shows when to run each
 * appliance, drawn from the Python engine. Nothing here calculates; it only asks and shows.
 */
export default function ShiftGuide({ request }) {
  const { t, lang } = useT();
  const clock = useClock();
  const { profile, patchProfile } = useStore();
  const { cfg, patch, toggle, setItem } = useShiftConfig(profile.appliances);
  const [catalog, setCatalog] = useState(null);
  const [state, setState] = useState({ data: null, error: null, loading: true });
  const [view, setView] = useState('plan');
  const [season, setSeason] = useState(4);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let live = true;
    getShiftCatalog().then((c) => live && setCatalog(c)).catch(() => {});
    return () => { live = false; };
  }, []);

  const body = useMemo(() => ({
    ...request,
    shift_items: Object.entries(cfg.items).map(([key, v]) => ({ key, ...(v.size ? { size: v.size } : {}), ...(v.uses ? { uses_per_week: v.uses } : {}) })),
    presence: cfg.presence,
    automation: cfg.automation,
  }), [request, cfg]);
  const key = JSON.stringify(body);

  useEffect(() => {
    const ctl = new AbortController();
    setState((s) => ({ ...s, loading: true }));
    const timer = setTimeout(async () => {
      try {
        const data = await shiftGuide(body, ctl.signal);
        setState({ data, error: null, loading: false });
      } catch (err) {
        if (err.name !== 'AbortError') setState((s) => ({ ...s, error: err instanceof ApiError ? err.message : String(err), loading: false }));
      }
    }, 300);
    return () => { clearTimeout(timer); ctl.abort(); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);

  async function download() {
    setBusy(true);
    try {
      const blob = await downloadShiftGuide(body);
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'solarscope-load-shifting-guide.xlsx';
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

  const share = profile.shift_share ?? 0.5;
  const { data, error } = state;
  const picked = Object.keys(cfg.items);

  return (
    <section className="stack sg" aria-labelledby="sg-title">
      <div className="stack sm">
        <h2 id="sg-title">{t('sg.title')}</h2>
        <p className="muted">{t('sg.intro')}</p>
      </div>

      {/* ---------- questions ---------- */}
      <div className="card stack">
        <h3>{t('sg.q.routine')}</h3>
        <div className="stack sm">
          <strong>{t('sg.q.home')}</strong>
          <Chips label={t('sg.q.home')} value={cfg.presence} onPick={(k) => patch({ presence: k })} options={PRESENCE.map((k) => ({ key: k, label: t(`sg.presence.${k}`) }))} />
        </div>
        <Switch checked={cfg.automation} onChange={(v) => patch({ automation: v })}>{t('sg.q.timer')}</Switch>
        <Switch checked={!!profile.smart_meter} onChange={(v) => patchProfile({ smart_meter: v })}>{t('shift.smart')}</Switch>
        <div className="stack sm">
          <strong>{t('shift.share')} ({Math.round(share * 100)}%)</strong>
          <div className="chips" role="group" aria-label={t('shift.share')}>
            {SHARES.map((v) => (
              <button key={v} type="button" className={`chip ${Math.abs(share - v) < 0.01 ? 'on' : ''}`} aria-pressed={Math.abs(share - v) < 0.01} onClick={() => patchProfile({ shift_share: v })}>
                {Math.round(v * 100)}%
              </button>
            ))}
          </div>
        </div>
      </div>

      <div className="card stack">
        <h3>{t('sg.q.what')}</h3>
        {catalog ? (
          <>
            <div className="chips" role="group" aria-label={t('sg.q.what')}>
              {catalog.appliances.map((a) => (
                <button key={a.key} type="button" className={`chip ${picked.includes(a.key) ? 'on' : ''}`} aria-pressed={picked.includes(a.key)} onClick={() => toggle(a.key)}>
                  {applianceLabel(t, a.key, a.label)}
                </button>
              ))}
            </div>
            {catalog.appliances.filter((a) => picked.includes(a.key)).map((a) => {
              const mine = cfg.items[a.key] || {};
              const size = mine.size || a.default_size;
              const uses = mine.uses ?? a.default_uses_per_week;
              return (
                <div key={a.key} className="cell"><div className="in stack sm">
                  <strong>{applianceLabel(t, a.key, a.label)}</strong>
                  <div className="chips" role="group" aria-label={t('sg.size')}>
                    {a.sizes.map((s) => (
                      <button key={s.key} type="button" className={`chip small ${size === s.key ? 'on' : ''}`} aria-pressed={size === s.key} onClick={() => setItem(a.key, { size: s.key })}>
                        {s.label}
                      </button>
                    ))}
                  </div>
                  <div className="sg-step" role="group" aria-label={t('sg.uses')}>
                    <span>{t('sg.uses')}</span>
                    <span className="ctl">
                      <button type="button" aria-label={t('sg.less')} disabled={uses <= 1} onClick={() => setItem(a.key, { uses: uses - 1 })}>−</button>
                      <output>{uses}</output>
                      <button type="button" aria-label={t('sg.more')} disabled={uses >= 21} onClick={() => setItem(a.key, { uses: uses + 1 })}>+</button>
                    </span>
                  </div>
                </div></div>
              );
            })}
          </>
        ) : (
          <p className="muted" role="status">{t('hp.loading')}</p>
        )}
      </div>

      {/* ---------- results ---------- */}
      {picked.length === 0 && <Tip>{t('sg.none')}</Tip>}
      {error && <Notice kind="error">{t('sg.err')} {error}</Notice>}
      {!data && !error && <p className="muted" role="status">{t('sg.loading')}</p>}

      {data && picked.length > 0 && (
        <div className={`stack ${state.loading ? 'sg-busy' : ''}`}>
          <Headline data={data} />

          <div className="chips sg-tabs" role="tablist" aria-label={t('sg.title')}>
            {VIEWS.map((v) => (
              <button key={v} type="button" role="tab" className={`chip ${view === v ? 'on' : ''}`} aria-selected={view === v} onClick={() => setView(v)}>
                {t(`sg.view.${v}`)}
              </button>
            ))}
          </div>

          {view === 'plan' && <PlanView data={data} clock={clock} lang={lang} />}

          {view === 'day' && (
            <div className="card stack">
              <h3>{t('sg.day.title')}</h3>
              <p className="muted">{t('sg.day.d')}</p>
              <div className="chips" role="group" aria-label={t('hp.period')}>
                {SEASONS.map((s) => (
                  <button key={s.i} type="button" className={`chip ${season === s.i ? 'on' : ''}`} aria-pressed={season === s.i} onClick={() => setSeason(s.i)}>{t(s.k)}</button>
                ))}
              </div>
              <DayChart day={data.typical_days[season]} />
              <h3>{t('sg.map.title')}</h3>
              <p className="muted">{t('sg.map.d')}</p>
              <SunMap spare={data.spare_solar} />
            </div>
          )}

          {view === 'year' && (
            <div className="card stack">
              <h3>{t('sg.year.title')}</h3>
              <p className="muted">{t('sg.year.d')}</p>
              <YearChart months={data.months} />
              <h3>{t('sg.bal.title')}</h3>
              <BalanceChart months={data.months} />
              <p className="muted">{t('sg.monsoon')}</p>
            </div>
          )}

          {view === 'money' && <MoneyView data={data} />}

          {view === 'file' && (
            <div className="card stack">
              <h3>{t('sg.file.title')}</h3>
              <p className="muted">{t('sg.file.d')}</p>
              <button type="button" className="btn ghost" onClick={download} disabled={busy}>{busy ? t('hp.excel.busy') : t('hp.excel')}</button>
            </div>
          )}

          <p className="muted sg-note"><Icon.info size={16} /> {t('hp.note')}</p>
        </div>
      )}
    </section>
  );
}

function Headline({ data }) {
  const { t } = useT();
  const s = data.summary;
  const same = s.self_consumption_before_pct != null && Math.round(s.self_consumption_before_pct) === Math.round(s.self_consumption_after_pct);
  return (
    <div className="cell on"><div className="in stack sm">
      {s.self_consumption_before_pct == null ? (
        <span>{t('sg.h.nosun')}</span>
      ) : (
        <>
          <span className="muted">{t('hp.self')}</span>
          <span className="big-num" style={{ fontSize: '2.2rem', color: 'var(--leaf)' }}>
            {Math.round(s.self_consumption_before_pct)}% → {Math.round(s.self_consumption_after_pct)}%
          </span>
          {same && <span className="muted">{t('sg.h.same')}</span>}
        </>
      )}
      <span>{t('hp.moved', { u: n1(s.moved_kwh_day) })}</span>
      <div className="sg-two">
        <div><span className="muted">{t('sg.m.today')}</span><strong>{rsSigned(s.value_net_metering_inr)}<small> {t('unit.peryear')}</small></strong></div>
        <div><span className="muted">{t('sg.m.billing')}</span><strong>{rsSigned(s.value_net_billing_inr)}<small> {t('unit.peryear')}</small></strong></div>
      </div>
      <span className="muted">{t('sg.h.why')}</span>
    </div></div>
  );
}

function PlanView({ data, clock, lang }) {
  const { t } = useT();
  const apps = data.appliances;
  const worthless = new Set(apps.filter((a) => a.start_hour == null || a.moved_kwh_year < 1).map((a) => a.key));
  const may = data.typical_days[4].solar;
  const groups = [1, 2, 3].map((p) => data.recommendations.filter((r) => r.priority === p));
  return (
    <div className="stack">
      <div className="card stack">
        <h3>{t('sg.tl.title')}</h3>
        <p className="muted">{t('sg.tl.d')}</p>
        <Timeline appliances={apps} solarYear={may} noRun={worthless} />
        <div className="sg-key" aria-hidden="true">
          <span><i style={{ background: '#7d93b8' }} /> {t('sg.tl.usual')}</span>
          <span><i style={{ background: '#f08a00' }} /> {t('sg.tl.best')}</span>
          <span><i style={{ background: '#12805a', opacity: 0.4 }} /> {t('sg.tl.sun')}</span>
        </div>
      </div>

      {groups.map((items, i) => items.length > 0 && (
        <section key={i} className="stack sm">
          <h3 className={`tipgroup ${PRIORITY[i + 1]}`}>{t(`tips.${PRIORITY[i + 1]}`)}</h3>
          {items.map((r, j) => (
            <div key={`${r.code}${r.appliance}${j}`} className={`cell ${i === 0 ? 'on' : ''}`}><div className="in">
              <p lang="en">{r.text}</p>
            </div></div>
          ))}
        </section>
      ))}
      {lang !== 'en' && <p className="muted sg-note">{t('sg.english')}</p>}

      {apps.length > 0 && (
        <div className="card stack">
          <h3>{t('sg.cards.title')}</h3>
          {apps.map((a) => (
            <div key={a.key} className="cell"><div className="in stack sm">
              <div className="sg-head">
                <strong>{applianceLabel(t, a.key, a.label)}</strong>
                <span className="sg-time">{worthless.has(a.key) ? t('sg.keep') : `${clock.time(a.start_hour)} – ${clock.time(a.end_hour)}`}</span>
              </div>
              {!worthless.has(a.key) && (
                <>
                  <div className="sg-facts">
                    <span>{t('sg.f.cover', { p: Math.round(a.coverage_pct) })}</span>
                    <span>{t('sg.f.moved', { u: n0(a.moved_kwh_year) })}</span>
                    {a.stretch > 1 && <span>{t('sg.f.slow', { kw: n1(a.run_power_kw) })}</span>}
                    <span>{t('sg.f.avail', { p: Math.round(a.availability * 100) })}</span>
                  </div>
                  <p className="muted" lang="en">{a.tip}</p>
                  {a.caution && <p className="muted" lang="en"><Icon.info size={16} /> {a.caution}</p>}
                </>
              )}
            </div></div>
          ))}
        </div>
      )}

      {data.suggestions.length > 0 && (
        <div className="card stack sm">
          <h3>{t('sg.add.title')}</h3>
          <p className="muted">{t('sg.add.d')}</p>
          {data.suggestions.map((s) => (
            <div key={s.key} className="sg-head"><span>{applianceLabel(t, s.key, s.label)}</span><span className="muted">{t('sg.f.cover', { p: Math.round(s.coverage_pct) })}</span></div>
          ))}
        </div>
      )}
    </div>
  );
}

function MoneyView({ data }) {
  const { t } = useT();
  return (
    <div className="stack">
      <div className="card stack">
        <h3>{t('sg.money.title')}</h3>
        <p>{t('sg.money.rule')}</p>
        <MoneyBars appliances={data.appliances} />
        <p className="muted">{t('sg.money.neg')}</p>
        {data.simple_estimate_inr != null && <p className="muted">{t('sg.money.old', { v: rs(data.simple_estimate_inr) })}</p>}
      </div>
      <div className="card stack">
        <h3>{t('sg.sweep.title')}</h3>
        <p className="muted">{t('sg.sweep.d')}</p>
        <SweepChart rows={data.sensitivity} />
      </div>
      <details className="more">
        <summary>{t('sg.src.title')}</summary>
        <div className="stack sm" style={{ marginTop: '0.5rem' }}>
          {data.assumptions.map((a, i) => <p key={i} className="muted" lang="en" style={{ fontSize: '0.92rem' }}>{a}</p>)}
          {data.sources.map((s) => (
            <p key={s.url} style={{ fontSize: '0.9rem' }}><a href={s.url} target="_blank" rel="noopener noreferrer">{s.title}</a></p>
          ))}
        </div>
      </details>
    </div>
  );
}
