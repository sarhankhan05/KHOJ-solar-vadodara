import { Area, AreaChart, CartesianGrid, Line, LineChart, ReferenceDot, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { n0, n1, rs, rsWords } from '../fmt';
import { Listen } from '../components/ui';
import { useT } from '../i18n';
import { useStore } from '../store';

const short = (v, t) => {
  const a = Math.abs(v);
  if (a >= 1e7) return `${(v / 1e7).toFixed(1)}${t('unit.crore.s')}`;
  if (a >= 1e5) return `${(v / 1e5).toFixed(0)}${t('unit.lakh.s')}`;
  if (a >= 1e3) return `${(v / 1e3).toFixed(0)}k`;
  return String(Math.round(v));
};

function buildCashSeries(years, values) {
  const rows = [];
  for (let i = 0; i < years.length; i += 1) {
    const y = years[i];
    const v = values[i];
    if (i > 0) {
      const py = years[i - 1];
      const pv = values[i - 1];
      if ((pv < 0 && v > 0) || (pv > 0 && v < 0)) {
        const y0 = py + (-pv / (v - pv)) * (y - py);
        rows.push({ year: y0, up: 0, down: 0 });
      }
    }
    rows.push({ year: y, up: Math.max(v, 0), down: Math.min(v, 0) });
  }
  return rows;
}

export default function Money({ data }) {
  const { t } = useT();
  const { profile, patchProfile } = useStore();
  const e = data.economics;
  const f = data.forecast;
  const off = data.offset;
  const years = e.cash_position.years;
  const rows = buildCashSeries(years, e.cash_position.values);
  const story = e.payback_years == null ? t('money.never') : t('money.story', { y: n1(e.payback_years) });

  const forecastRows = (f?.years || []).map((year, idx) => ({
    year,
    opt: Math.round(f.optimistic[idx]),
    base: Math.round(f.base[idx]),
    cons: Math.round(f.conservative[idx]),
    war: Math.round(f.warranty_floor[idx]),
  }));

  const offsetRows = (off?.scenarios || []).map((s) => ({
    offset: Math.round(s.offset * 100),
    npv: Math.round(s.npv_inr),
  }));
  const bestPct = off?.best ? Math.round(off.best.offset * 100) : null;
  const bestRow = offsetRows.find((r) => r.offset === bestPct);

  return (
    <div className="stack pad" style={{ paddingTop: 'calc(1rem + var(--safe-top))' }}>
      <h1>{t('money.title')}</h1>
      <div><Listen text={`${t('money.title')}. ${story}`} /></div>

      <div className="cell"><div className="in stack sm">
        <span className="muted">{t('money.pay')}</span>
        <span className="big-num" style={{ fontSize: '2.6rem' }}>{rs(e.net_capex_inr)}</span>
        {e.subsidy_inr > 0 && <span className="muted">{t('money.subsidy', { amt: rs(e.subsidy_inr) })}</span>}
      </div></div>

      <div className="cell on"><div className="in stack sm">
        <span className="muted">{t('money.back')}</span>
        <span className="big-num" style={{ fontSize: '2.6rem', color: 'var(--leaf)' }}>
          {e.payback_years == null ? '–' : n1(e.payback_years)} <small style={{ fontSize: '1.2rem' }}>{t('unit.years')}</small>
        </span>
        <span>{story}</span>
      </div></div>

      <div className="card">
        <h2 style={{ marginBottom: '0.3rem' }}>{t('money.chart')}</h2>
        <p className="muted" style={{ marginBottom: '0.6rem' }}>{t('money.chart.d')}</p>
        <div role="img" aria-label={t('money.chart.alt')} style={{ width: '100%', height: 250 }}>
          <ResponsiveContainer>
            <AreaChart data={rows} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
              <defs>
                <linearGradient id="gUp" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#12805a" stopOpacity="0.85" /><stop offset="1" stopColor="#9fe0c4" stopOpacity="0.35" /></linearGradient>
                <linearGradient id="gDown" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stopColor="#ff7a45" stopOpacity="0.9" /><stop offset="1" stopColor="#ffd25a" stopOpacity="0.4" /></linearGradient>
              </defs>
              <CartesianGrid stroke="#e3eaf5" vertical={false} />
              <XAxis dataKey="year" type="number" domain={[0, 25]} ticks={[0, 5, 10, 15, 20, 25]} tick={{ fontSize: 13, fill: '#46556f' }} tickLine={false} axisLine={false} />
              <YAxis width={50} tick={{ fontSize: 12, fill: '#46556f' }} tickFormatter={(v) => short(v, t)} tickLine={false} axisLine={false} />
              <ReferenceLine y={0} stroke="#0e2247" strokeWidth={2} />
              {e.payback_years != null && <ReferenceLine x={e.payback_years} stroke="#f08a00" strokeDasharray="5 4" strokeWidth={2} />}
              <Area type="monotone" dataKey="up" stroke="#12805a" strokeWidth={3} fill="url(#gUp)" isAnimationActive={false} />
              <Area type="monotone" dataKey="down" stroke="#e8602c" strokeWidth={3} fill="url(#gDown)" isAnimationActive={false} />
            </AreaChart>
          </ResponsiveContainer>
        </div>
        <p className="muted center" style={{ fontSize: '0.9rem' }}>{t('money.chart.x')}</p>
      </div>

      <div className="tiles">
        <div className="tile cell"><div className="in">
          <span className="k">{t('money.gain')}</span>
          <span className="n" style={{ color: 'var(--leaf)', fontSize: '1.65rem' }}>{rsWords(e.net_25y_gain_inr, t)}</span>
          <span className="d">{t('money.gain.d')}</span>
        </div></div>
        <div className="tile cell"><div className="in">
          <span className="k">{t('money.npv')}</span>
          <span className="n" style={{ fontSize: '1.65rem' }}>{rsWords(e.npv_inr, t)}</span>
          <span className="d">{t('money.npv.d')}</span>
        </div></div>
        <div className="tile cell"><div className="in">
          <span className="k">{t('money.return')}</span>
          <span className="n">{e.irr == null ? '–' : Math.round(e.irr * 100)}<small>%</small></span>
          <span className="d">{t('money.return.d')}</span>
        </div></div>
        <div className="tile cell"><div className="in">
          <span className="k">{t('money.unit')}</span>
          <span className="n">₹{n1(e.lcoe_inr_per_kwh)}</span>
          <span className="d">{t('money.unit.d')}</span>
        </div></div>
      </div>

      {data.revenue?.enabled && (
        <div className="card stack sm">
          <h2>{t('money.rev.title')}</h2>
          <p className="muted">{t('money.rev.d')}</p>
          {data.revenue.export_kwh_year1 > 1 ? (
            <>
              <div className="tiles">
                <div className="tile cell"><div className="in">
                  <span className="k">{t('money.rev.units')}</span>
                  <span className="n">{n0(data.revenue.export_kwh_year1)}</span>
                  <span className="d">kWh</span>
                </div></div>
                <div className="tile cell"><div className="in">
                  <span className="k">{t('money.rev.income')}</span>
                  <span className="n" style={{ color: 'var(--leaf)' }}>{rs(data.revenue.export_income_year1_inr)}</span>
                  <span className="d">@ ₹{data.revenue.export_rate_inr.toFixed(2)}/kWh</span>
                </div></div>
              </div>
              <p>{t('money.rev.share', { pct: Math.round(data.revenue.share_of_savings * 100) })}</p>
            </>
          ) : (
            <p>{t('money.rev.none')}</p>
          )}
        </div>
      )}

      {offsetRows.length > 0 && (
        <div className="card stack sm">
          <h2>{t('money.offset')}</h2>
          <p className="muted">{t('money.offset.d')}</p>
          <div style={{ width: '100%', height: 200 }}>
            <ResponsiveContainer>
              <LineChart data={offsetRows} margin={{ top: 10, right: 12, left: 0, bottom: 0 }}>
                <CartesianGrid stroke="#e3eaf5" vertical={false} />
                <XAxis dataKey="offset" tickFormatter={(v) => `${v}%`} tick={{ fontSize: 12, fill: '#46556f' }} tickLine={false} axisLine={false} />
                <YAxis width={50} tickFormatter={(v) => short(v, t)} tick={{ fontSize: 12, fill: '#46556f' }} tickLine={false} axisLine={false} />
                <Tooltip formatter={(v) => rs(v)} labelFormatter={(v) => `${v}%`} />
                <ReferenceLine x={profile.offset_pct} stroke="#0e2247" strokeDasharray="4 4" />
                <Line type="monotone" dataKey="npv" stroke="#12805a" strokeWidth={3} dot={{ r: 3 }} isAnimationActive={false} />
                {bestRow && <ReferenceDot x={bestRow.offset} y={bestRow.npv} r={6} fill="#f08a00" stroke="#fff" strokeWidth={2} />}
              </LineChart>
            </ResponsiveContainer>
          </div>
          {off?.best && (
            <div className="row" style={{ justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem' }}>
              <span style={{ fontWeight: 700, fontSize: '0.95rem' }}>
                {t('money.offset.best', {
                  pct: bestPct,
                  kw: n1(off.best.system_kwp),
                  y: off.best.payback_years == null ? '–' : n1(off.best.payback_years),
                })}
              </span>
              {profile.offset_pct !== bestPct && (
                <button type="button" className="chip on" onClick={() => patchProfile({ offset_pct: bestPct })}>
                  {t('money.offset.apply', { pct: bestPct })}
                </button>
              )}
            </div>
          )}
        </div>
      )}

      {forecastRows.length > 0 && (
        <div className="card stack sm">
          <h2>{t('money.forecast')}</h2>
          <p className="muted">{t('money.forecast.d', { kwh: n0(f.first_year_energy_kwh) })}</p>
          <div style={{ width: '100%', height: 220 }}>
            <ResponsiveContainer>
              <LineChart data={forecastRows} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
                <CartesianGrid stroke="#e3eaf5" vertical={false} />
                <XAxis dataKey="year" ticks={[1, 5, 10, 15, 20, 25]} tick={{ fontSize: 12, fill: '#46556f' }} tickLine={false} axisLine={false} />
                <YAxis width={48} domain={['auto', 'auto']} tickFormatter={(v) => short(v, t)} tick={{ fontSize: 12, fill: '#46556f' }} tickLine={false} axisLine={false} />
                <Tooltip formatter={(v) => `${n0(v)} kWh`} labelFormatter={(y) => `${t('money.col.year')} ${y}`} />
                <Line type="monotone" dataKey="opt" name={t('money.forecast.opt')} stroke="#15803d" strokeWidth={2} dot={false} strokeDasharray="5 3" isAnimationActive={false} />
                <Line type="monotone" dataKey="base" name={t('money.forecast.base')} stroke="#0891b2" strokeWidth={3} dot={false} isAnimationActive={false} />
                <Line type="monotone" dataKey="cons" name={t('money.forecast.cons')} stroke="#b45309" strokeWidth={2} dot={false} strokeDasharray="2 3" isAnimationActive={false} />
                <Line type="monotone" dataKey="war" name={t('money.forecast.war')} stroke="#0e2247" strokeWidth={1.5} dot={false} strokeDasharray="8 4" isAnimationActive={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
          <div className="bb-legend" style={{ fontSize: '0.85rem' }}>
            <span><i style={{ background: '#15803d' }} />{t('money.forecast.opt')}</span>
            <span><i style={{ background: '#0891b2' }} />{t('money.forecast.base')}</span>
            <span><i style={{ background: '#b45309' }} />{t('money.forecast.cons')}</span>
            <span><i style={{ background: '#0e2247' }} />{t('money.forecast.war')}</span>
          </div>
        </div>
      )}

      {e.rows?.length > 0 && (
        <details className="card more">
          <summary><strong>{t('money.yearly')}</strong></summary>
          <div style={{ overflowX: 'auto', marginTop: '0.6rem' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.88rem' }}>
              <thead>
                <tr style={{ borderBottom: '2px solid var(--line)', textAlign: 'right' }}>
                  <th style={{ textAlign: 'left', padding: '6px 4px' }}>{t('money.col.year')}</th>
                  <th style={{ padding: '6px 4px' }}>{t('money.col.gen')}</th>
                  <th style={{ padding: '6px 4px' }}>{t('money.col.sav')}</th>
                  <th style={{ padding: '6px 4px' }}>{t('money.col.cum')}</th>
                </tr>
              </thead>
              <tbody>
                {e.rows.map((r) => (
                  <tr key={r.year} style={{ borderBottom: '1px solid var(--line)', textAlign: 'right' }}>
                    <td style={{ textAlign: 'left', padding: '5px 4px' }}>{r.year}</td>
                    <td style={{ padding: '5px 4px' }}>{n0(r.generation_kwh)}</td>
                    <td style={{ padding: '5px 4px' }}>{rs(r.savings_inr)}</td>
                    <td style={{ padding: '5px 4px', color: r.cumulative_inr - e.net_capex_inr >= 0 ? 'var(--leaf)' : 'inherit', fontWeight: 600 }}>
                      {rs(r.cumulative_inr - e.net_capex_inr)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      )}
    </div>
  );
}
