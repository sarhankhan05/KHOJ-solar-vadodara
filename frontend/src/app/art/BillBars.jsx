import { useState } from 'react';
import { rs } from '../fmt';

const MONTHS = ['J', 'F', 'M', 'A', 'M', 'J', 'J', 'A', 'S', 'O', 'N', 'D'];

/** Twelve months, two bars each: the bill without solar (grey) and with solar (green). */
export default function BillBars({ rows, labels }) {
  const max = Math.max(...rows.map((r) => r.bill_before_inr), 1);
  const [pick, setPick] = useState(null);
  const H = 150;
  const sel = pick == null ? null : rows[pick];
  return (
    <div className="billbars">
      <div className="bb-read" aria-live="polite">
        {sel ? (
          <><strong>{sel.month}</strong>: <span className="bb-b">{rs(sel.bill_before_inr)}</span> → <span className="bb-a">{rs(sel.bill_after_inr)}</span></>
        ) : (
          <span className="muted">{labels.tap}</span>
        )}
      </div>
      <svg viewBox="0 0 360 190" width="100%" role="img" aria-label={labels.alt}>
        <line x1="0" y1={H + 8} x2="360" y2={H + 8} stroke="#d6dfec" strokeWidth="2" />
        {rows.map((r, i) => {
          const x = 8 + i * 29.5;
          const h1 = (r.bill_before_inr / max) * H;
          const h2 = (r.bill_after_inr / max) * H;
          return (
            <g key={r.month} onClick={() => setPick(i === pick ? null : i)} style={{ cursor: 'pointer' }}>
              <rect x={x - 3} y="0" width="28" height="190" fill="transparent" />
              <rect className="bar b" x={x} y={H + 8 - h1} width="10" height={h1} rx="3" fill={i === pick ? '#7d8da8' : '#b5c0d3'} style={{ animationDelay: `${i * 40}ms` }} />
              <rect className="bar a" x={x + 11} y={H + 8 - h2} width="10" height={Math.max(h2, 2)} rx="3" fill="#12805a" style={{ animationDelay: `${i * 40 + 120}ms` }} />
              <text x={x + 10.5} y={H + 28} textAnchor="middle" fontSize="12" fontWeight={i === pick ? 800 : 600} fill="#46556f">{MONTHS[i]}</text>
            </g>
          );
        })}
      </svg>
      <div className="bb-legend">
        <span><i style={{ background: '#b5c0d3' }} />{labels.before}</span>
        <span><i style={{ background: '#12805a' }} />{labels.after}</span>
      </div>
    </div>
  );
}
