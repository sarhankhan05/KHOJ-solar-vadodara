import {
  CartesianGrid, Legend, Line, LineChart, ReferenceDot, ReferenceLine,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts';
import { inr, inrShort, num } from '../../format';

// Series are told apart by line style as well as colour.
const C = {
  ink: '#164E63',
  base: '#0891B2',
  optimistic: '#15803D',
  conservative: '#B45309',
  sun: '#F59E0B',
  grid: '#D5EDF2',
};

const axisProps = {
  tick: { fill: '#3E6B7C', fontSize: 12 },
  tickLine: false,
  axisLine: { stroke: '#B8DCE6' },
};

function Frame({ children, height = 300, label }) {
  return (
    <div className="chart" role="img" aria-label={label} style={{ height }}>
      <ResponsiveContainer width="100%" height="100%">{children}</ResponsiveContainer>
    </div>
  );
}

export function YieldChart({ forecast }) {
  const rows = forecast.years.map((year, i) => ({
    year,
    Optimistic: forecast.optimistic[i],
    Base: forecast.base[i],
    Conservative: forecast.conservative[i],
    'Warranty floor': forecast.warranty_floor[i],
  }));
  return (
    <Frame label="Yearly electricity generation over 25 years in three scenarios, with the warranty minimum">
      <LineChart data={rows} margin={{ top: 8, right: 12, bottom: 8, left: 4 }}>
        <CartesianGrid stroke={C.grid} vertical={false} />
        <XAxis dataKey="year" {...axisProps} label={{ value: 'Year', position: 'insideBottom', offset: -2, fill: '#3E6B7C', fontSize: 12 }} />
        <YAxis {...axisProps} width={64} tickFormatter={(v) => num(v)} domain={['auto', 'auto']}
          label={{ value: 'kWh per year', angle: -90, position: 'insideLeft', fill: '#3E6B7C', fontSize: 12 }} />
        <Tooltip formatter={(v) => `${num(v)} kWh`} labelFormatter={(y) => `Year ${y}`} />
        <Legend verticalAlign="top" height={32} />
        <Line isAnimationActive={false} type="monotone" dataKey="Optimistic" stroke={C.optimistic} strokeWidth={2} dot={false} strokeDasharray="6 3" />
        <Line isAnimationActive={false} type="monotone" dataKey="Base" stroke={C.base} strokeWidth={3} dot={false} />
        <Line isAnimationActive={false} type="monotone" dataKey="Conservative" stroke={C.conservative} strokeWidth={2} dot={false} strokeDasharray="2 3" />
        <Line isAnimationActive={false} type="monotone" dataKey="Warranty floor" stroke={C.ink} strokeWidth={1.5} dot={false} strokeDasharray="10 4" />
      </LineChart>
    </Frame>
  );
}

export function CashChart({ cash, payback }) {
  const rows = cash.years.map((year, i) => ({ year, 'Net cash position': cash.values[i] }));
  return (
    <Frame label="Your net cash position over 25 years. It crosses zero at the payback year.">
      <LineChart data={rows} margin={{ top: 8, right: 12, bottom: 8, left: 4 }}>
        <CartesianGrid stroke={C.grid} vertical={false} />
        <XAxis dataKey="year" {...axisProps} label={{ value: 'Year', position: 'insideBottom', offset: -2, fill: '#3E6B7C', fontSize: 12 }} />
        <YAxis {...axisProps} width={76} tickFormatter={inrShort} />
        <Tooltip formatter={(v) => inr(v)} labelFormatter={(y) => `Year ${y}`} />
        <ReferenceLine y={0} stroke={C.ink} strokeDasharray="4 4" />
        {payback != null && (
          <ReferenceLine x={Math.round(payback)} stroke={C.sun} strokeDasharray="2 3"
            label={{ value: `Payback ${payback.toFixed(1)} yr`, fill: '#92400E', fontSize: 12, position: 'insideTopRight' }} />
        )}
        <Line isAnimationActive={false} type="monotone" dataKey="Net cash position" stroke={C.base} strokeWidth={3} dot={false} />
      </LineChart>
    </Frame>
  );
}

export function OffsetChart({ scenarios, best, current }) {
  const rows = scenarios.map((s) => ({
    offset: Math.round(s.offset * 100),
    'Net present value': s.npv_inr,
  }));
  const bestPct = best ? Math.round(best.offset * 100) : null;
  const bestRow = rows.find((r) => r.offset === bestPct);
  return (
    <Frame height={260} label="25-year net present value at each target offset from 50% to 100%">
      <LineChart data={rows} margin={{ top: 12, right: 16, bottom: 8, left: 4 }}>
        <CartesianGrid stroke={C.grid} vertical={false} />
        <XAxis dataKey="offset" {...axisProps} tickFormatter={(v) => `${v}%`}
          label={{ value: 'Target offset', position: 'insideBottom', offset: -2, fill: '#3E6B7C', fontSize: 12 }} />
        <YAxis {...axisProps} width={76} tickFormatter={inrShort} />
        <Tooltip formatter={(v) => inr(v)} labelFormatter={(v) => `${v}% offset`} />
        <ReferenceLine x={current} stroke={C.ink} strokeDasharray="4 4"
          label={{ value: 'Your choice', fill: C.ink, fontSize: 12, position: 'insideBottomLeft' }} />
        <Line isAnimationActive={false} type="monotone" dataKey="Net present value" stroke={C.base} strokeWidth={3} dot={{ r: 3 }} />
        {bestRow && <ReferenceDot x={bestRow.offset} y={bestRow['Net present value']} r={7} fill={C.sun} stroke="#fff" strokeWidth={2} />}
      </LineChart>
    </Frame>
  );
}
