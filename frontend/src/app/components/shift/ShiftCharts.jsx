import { Area, Bar, BarChart, CartesianGrid, ComposedChart, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { useT } from '../../i18n';
import { applianceLabel } from '../../i18n/labels';
import { n1 } from '../../fmt';
import { rsAbs, rsSigned, useClock, useMonthNames } from './shiftFmt';

const C = { solar: '#12805a', before: '#7d93b8', after: '#f08a00', grid: '#e3eaf5', text: '#46556f', night: '#0e2247' };
const axis = { tick: { fontSize: 11, fill: C.text }, tickLine: false, axisLine: false };

/* Typical day: solar, the home before the plan and after it, per hour. */
export function DayChart({ day }) {
  const { t } = useT();
  const clock = useClock();
  const rows = day.solar.map((s, h) => ({
    h, hl: clock.hour(h), solar: +s.toFixed(3), before: +day.demand_before[h].toFixed(3), after: +day.demand_after[h].toFixed(3),
  }));
  return (
    <div role="img" aria-label={t('sg.day.alt')} style={{ width: '100%', height: 250 }}>
      <ResponsiveContainer>
        <ComposedChart data={rows} margin={{ top: 8, right: 8, left: -6, bottom: 0 }}>
          <CartesianGrid stroke={C.grid} vertical={false} />
          <XAxis dataKey="hl" interval={2} {...axis} />
          <YAxis width={34} {...axis} />
          <Tooltip formatter={(v) => `${n1(v)} ${t('sg.unit.kwh')}`} labelStyle={{ fontWeight: 700 }} />
          <Area type="monotone" dataKey="solar" name={t('sg.l.solar')} stroke={C.solar} strokeWidth={3} fill={C.solar} fillOpacity={0.18} isAnimationActive={false} />
          <Line type="monotone" dataKey="before" name={t('sg.l.before')} stroke={C.before} strokeWidth={2.5} strokeDasharray="6 4" dot={false} isAnimationActive={false} />
          <Line type="monotone" dataKey="after" name={t('sg.l.after')} stroke={C.after} strokeWidth={3} dot={false} isAnimationActive={false} />
          <Legend wrapperStyle={{ fontSize: 13, fontWeight: 700 }} />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}

/* Month x hour map of unused solar. */
export function SunMap({ spare }) {
  const { t } = useT();
  const clock = useClock();
  const months = useMonthNames();
  const H0 = 6, H1 = 19; // the sun is up between these hours all year
  const cols = H1 - H0;
  const max = Math.max(0.01, ...spare.flatMap((r) => r.slice(H0, H1)));
  const W = 340, left = 34, top = 8, cw = (W - left - 4) / cols, rh = 17, H = top + 12 * rh + 22;
  const shade = (v) => {
    const k = Math.min(1, v / max);
    const mix = (a, b) => Math.round(a + (b - a) * k);
    return `rgb(${mix(255, 18)},${mix(255, 128)},${mix(255, 90)})`;
  };
  return (
    <div>
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label={t('sg.map.alt')} style={{ display: 'block' }}>
        {spare.map((row, m) => (
          <g key={m}>
            <text x={left - 5} y={top + m * rh + rh * 0.72} textAnchor="end" fontSize="10" fill={C.text}>{months[m]}</text>
            {row.slice(H0, H1).map((v, i) => (
              <rect key={i} x={left + i * cw} y={top + m * rh} width={cw - 1} height={rh - 1} rx="2" fill={shade(v)}>
                <title>{`${months[m]}, ${clock.hour(H0 + i)}: ${n1(v)} ${t('sg.unit.kwh')}`}</title>
              </rect>
            ))}
          </g>
        ))}
        {[6, 9, 12, 15, 18].map((h) => (
          <text key={h} x={left + (h - H0) * cw} y={top + 12 * rh + 14} fontSize="10" fill={C.text} textAnchor="start">{clock.hour(h)}</text>
        ))}
      </svg>
      <div className="sg-scale" aria-hidden="true"><span>{t('sg.map.low')}</span><i /><span>{t('sg.map.high')}</span></div>
    </div>
  );
}

/* Each appliance on a 24-hour strip: grey = usual time, orange = suggested time. */
export function Timeline({ appliances, solarYear, noRun }) {
  const { t } = useT();
  const clock = useClock();
  const H0 = 5, H1 = 23, cols = H1 - H0;
  const W = 340, left = 4, cw = (W - left - 4) / cols, rowH = 50, top = 18, H = top + appliances.length * rowH + 4;
  const solarMax = Math.max(0.001, ...solarYear);
  const x = (h) => left + (h - H0) * cw;
  return (
    <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label={t('sg.tl.alt')} style={{ display: 'block' }}>
      {solarYear.slice(H0, H1).map((v, i) => (
        <rect key={i} x={left + i * cw} y={top - 2} width={cw} height={appliances.length * rowH + 2} fill={C.solar} opacity={(v / solarMax) * 0.16} />
      ))}
      {[6, 9, 12, 15, 18, 21].map((h) => (
        <g key={h}>
          <line x1={x(h)} x2={x(h)} y1={top - 2} y2={H - 4} stroke={C.grid} />
          <text x={x(h) + 2} y={11} fontSize="10" fill={C.text}>{clock.hour(h)}</text>
        </g>
      ))}
      {appliances.map((a, r) => {
        const y = top + r * rowH;
        const used = !noRun.has(a.key) && a.start_hour != null;
        return (
          <g key={a.key}>
            <text x={left + 2} y={y + 12} fontSize="11" fontWeight="700" fill={C.night}>{applianceLabel(t, a.key, a.label)}</text>
            {a.habitual_hours.slice(H0, H1).map((p, i) => (
              p >= 0.04 ? <rect key={i} x={left + i * cw + 1} y={y + 18} width={cw - 2} height={10} rx="2" fill={C.before} opacity={Math.min(1, 0.25 + p * 2.2)} /> : null
            ))}
            {used && (
              <g>
                <rect x={x(a.start_hour)} y={y + 16} width={Math.max(6, (a.end_hour - a.start_hour) * cw)} height={14} rx="4" fill={C.after} />
                <text x={x(a.start_hour)} y={y + 41} fontSize="10" fontWeight="800" fill="#9a5600">{`${clock.time(a.start_hour)} – ${clock.time(a.end_hour)}`}</text>
              </g>
            )}
            <line x1={left} x2={W - 4} y1={y + rowH - 3} y2={y + rowH - 3} stroke={C.grid} />
          </g>
        );
      })}
    </svg>
  );
}

/* The twelve months: share of solar used at home, before and after. */
export function YearChart({ months }) {
  const { t } = useT();
  const names = useMonthNames();
  const rows = months.map((m, i) => ({
    m: names[i],
    before: m.self_consumption_before_pct == null ? null : Math.round(m.self_consumption_before_pct),
    after: m.self_consumption_after_pct == null ? null : Math.round(m.self_consumption_after_pct),
  }));
  return (
    <div role="img" aria-label={t('sg.year.alt')} style={{ width: '100%', height: 230 }}>
      <ResponsiveContainer>
        <BarChart data={rows} margin={{ top: 8, right: 6, left: 0, bottom: 0 }}>
          <CartesianGrid stroke={C.grid} vertical={false} />
          <XAxis dataKey="m" interval={0} tick={{ fontSize: 10, fill: C.text }} tickLine={false} axisLine={false} />
          <YAxis width={42} unit="%" domain={[0, 100]} {...axis} />
          <Tooltip formatter={(v) => `${v}%`} />
          <Bar dataKey="before" name={t('sg.l.before')} fill={C.before} isAnimationActive={false} radius={[3, 3, 0, 0]} />
          <Bar dataKey="after" name={t('sg.l.after')} fill={C.after} isAnimationActive={false} radius={[3, 3, 0, 0]} />
          <Legend wrapperStyle={{ fontSize: 13, fontWeight: 700 }} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

/* Solar made against what the home uses, month by month. */
export function BalanceChart({ months }) {
  const { t } = useT();
  const names = useMonthNames();
  const rows = months.map((m, i) => ({ m: names[i], solar: +m.solar_kwh_day.toFixed(1), use: +m.demand_kwh_day.toFixed(1) }));
  return (
    <div role="img" aria-label={t('sg.bal.alt')} style={{ width: '100%', height: 210 }}>
      <ResponsiveContainer>
        <LineChart data={rows} margin={{ top: 8, right: 6, left: -10, bottom: 0 }}>
          <CartesianGrid stroke={C.grid} vertical={false} />
          <XAxis dataKey="m" interval={0} tick={{ fontSize: 10, fill: C.text }} tickLine={false} axisLine={false} />
          <YAxis width={34} {...axis} />
          <Tooltip formatter={(v) => `${v} ${t('sg.unit.kwhday')}`} />
          <Line type="monotone" dataKey="solar" name={t('sg.l.solar')} stroke={C.solar} strokeWidth={3} dot={false} isAnimationActive={false} />
          <Line type="monotone" dataKey="use" name={t('sg.l.use')} stroke={C.before} strokeWidth={2.5} strokeDasharray="6 4" dot={false} isAnimationActive={false} />
          <Legend wrapperStyle={{ fontSize: 13, fontWeight: 700 }} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

/* Money by appliance: what it is worth on today's bill and under net billing. */
export function MoneyBars({ appliances }) {
  const { t } = useT();
  const max = Math.max(1, ...appliances.flatMap((a) => [Math.abs(a.value_net_metering_inr), Math.abs(a.value_net_billing_inr)]));
  const bar = (v, kind) => (
    <div className="sg-bar">
      <span className="lbl">{kind === 'today' ? t('sg.m.today') : t('sg.m.billing')}</span>
      <span className="track"><i className={`${kind} ${v < 0 ? 'neg' : ''}`} style={{ width: `${Math.max(2, (Math.abs(v) / max) * 100)}%` }} /></span>
      <span className="val">{rsSigned(v)}</span>
    </div>
  );
  return (
    <div className="stack sm">
      {appliances.map((a) => (
        <div key={a.key} className="sg-money">
          <strong>{applianceLabel(t, a.key, a.label)}</strong>
          {bar(a.value_net_metering_inr, 'today')}
          {bar(a.value_net_billing_inr, 'billing')}
        </div>
      ))}
    </div>
  );
}

/* What changes if the person moves more or less. */
export function SweepChart({ rows }) {
  const { t } = useT();
  const data = rows.map((r) => ({ x: `${r.share_pct}%`, self: r.self_consumption_pct == null ? null : +r.self_consumption_pct.toFixed(1), money: Math.round(r.value_net_billing_inr) }));
  return (
    <div role="img" aria-label={t('sg.sweep.alt')} style={{ width: '100%', height: 220 }}>
      <ResponsiveContainer>
        <ComposedChart data={data} margin={{ top: 8, right: 4, left: 0, bottom: 0 }}>
          <CartesianGrid stroke={C.grid} vertical={false} />
          <XAxis dataKey="x" {...axis} />
          <YAxis yAxisId="l" width={42} unit="%" {...axis} />
          <YAxis yAxisId="r" orientation="right" width={44} tickFormatter={(v) => rsAbs(v)} {...axis} />
          <Tooltip formatter={(v, n) => (n === t('sg.l.billing') ? rsAbs(v) : `${v}%`)} />
          <Bar yAxisId="r" dataKey="money" name={t('sg.l.billing')} fill={C.after} opacity={0.45} isAnimationActive={false} radius={[3, 3, 0, 0]} />
          <Line yAxisId="l" type="monotone" dataKey="self" name={t('sg.l.selfuse')} stroke={C.solar} strokeWidth={3} dot={{ r: 4 }} isAnimationActive={false} />
          <Legend wrapperStyle={{ fontSize: 13, fontWeight: 700 }} />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}
