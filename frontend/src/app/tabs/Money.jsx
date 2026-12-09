import { Area, AreaChart, CartesianGrid, ReferenceLine, ResponsiveContainer, XAxis, YAxis } from 'recharts';
import { n1, rs, rsWords } from '../fmt';
import { Listen } from '../components/ui';
import { useT } from '../i18n';

const short = (v, t) => {
  const a = Math.abs(v);
  if (a >= 1e7) return `${(v / 1e7).toFixed(1)}${t('unit.crore.s')}`;
  if (a >= 1e5) return `${(v / 1e5).toFixed(0)}${t('unit.lakh.s')}`;
  if (a >= 1e3) return `${(v / 1e3).toFixed(0)}k`;
  return String(Math.round(v));
};

export default function Money({ data }) {
  const { t } = useT();
  const e = data.economics;
  const years = e.cash_position.years;
  const rows = years.map((y, i) => {
    const v = e.cash_position.values[i];
    return { year: y, up: Math.max(v, 0), down: Math.min(v, 0) };
  });
  const story = e.payback_years == null ? t('money.never') : t('money.story', { y: n1(e.payback_years) });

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
              <XAxis dataKey="year" ticks={[0, 5, 10, 15, 20, 25]} tick={{ fontSize: 13, fill: '#46556f' }} tickLine={false} axisLine={false} />
              <YAxis width={50} tick={{ fontSize: 12, fill: '#46556f' }} tickFormatter={(v) => short(v, t)} tickLine={false} axisLine={false} />
              <ReferenceLine y={0} stroke="#0e2247" strokeWidth={2} />
              {e.payback_years != null && <ReferenceLine x={Math.ceil(e.payback_years)} stroke="#f08a00" strokeDasharray="5 4" strokeWidth={2} />}
              <Area type="monotone" dataKey="up" stroke="#12805a" strokeWidth={3} fill="url(#gUp)" isAnimationActive={false} />
              <Area type="monotone" dataKey="down" stroke="#e8602c" strokeWidth={3} fill="url(#gDown)" isAnimationActive={false} />
            </AreaChart>
          </ResponsiveContainer>
        </div>
        <p className="muted center" style={{ fontSize: '0.9rem' }}>{t('money.chart.x')}</p>
      </div>

      <div className="tiles">
        <div className="tile cell wide"><div className="in">
          <span className="k">{t('money.gain')}</span>
          <span className="n" style={{ color: 'var(--leaf)' }}>{rsWords(e.net_25y_gain_inr, t)}</span>
          <span className="d">{t('money.gain.d')}</span>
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
    </div>
  );
}
