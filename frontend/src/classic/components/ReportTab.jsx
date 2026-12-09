import { useState } from 'react';
import { downloadReport } from '../../api';
import { num, pct } from '../../format';
import { Caption, DataTable, Details, Notice } from './ui';

const GROUPS = [
  ['high', 'Do first'],
  ['medium', 'Worth doing'],
  ['info', 'Good to know'],
];

export default function ReportTab({ data, request }) {
  const { advice, economics: eco, inputs, forecast } = data;
  const preset = forecast.preset;
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  async function download() {
    setBusy(true);
    setError(null);
    try {
      const blob = await downloadReport(request);
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'vadodara-solar-report.pdf';
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="tab-body">
      <h3>Before you install</h3>
      {GROUPS.map(([priority, heading]) => {
        const group = advice.filter((item) => item.priority === priority);
        if (!group.length) return null;
        return (
          <div key={priority} className="advice-group">
            <h4>{heading}</h4>
            <ul className="plain-list">
              {group.map((item) => (
                <li key={item.title}><strong>{item.title}</strong>: {item.detail}</li>
              ))}
            </ul>
          </div>
        );
      })}

      <h3>Download your report</h3>
      <Caption>
        A two-page PDF with your inputs, recommended size, 25-year chart, economics and sources.
      </Caption>
      <button type="button" className="btn" onClick={download} disabled={busy}>
        {busy ? 'Building report…' : 'Download PDF report'}
      </button>
      {error && <Notice kind="error">{error}</Notice>}

      <Details summary="Year-by-year numbers">
        <DataTable
          caption="Year-by-year cash flow"
          columns={[
            { key: 'year', label: 'Year', numeric: true },
            { key: 'gen', label: 'Generation (kWh)', numeric: true },
            { key: 'sav', label: 'Savings (Rs)', numeric: true },
            { key: 'om', label: 'O&M (Rs)', numeric: true },
            { key: 'inv', label: 'Inverter (Rs)', numeric: true },
            { key: 'cf', label: 'Cash flow (Rs)', numeric: true },
            { key: 'cum', label: 'Cumulative (Rs)', numeric: true },
          ]}
          rows={eco.rows.map((row) => ({
            year: row.year,
            gen: num(row.generation_kwh),
            sav: num(row.savings_inr),
            om: num(row.om_inr),
            inv: num(row.inverter_inr),
            cf: num(row.cash_flow_inr),
            cum: num(row.cumulative_inr),
          }))}
        />
      </Details>

      <Details summary="Where the numbers come from">
        <ul className="plain-list">
          <li>Solar resource: <strong>{inputs.psh.toFixed(2)} kWh/m²/day</strong> horizontal GHI
            (NASA POWER 2001–2025; annual average {inputs.annual_average_psh.toFixed(2)}). Tilt
            gain is inside the PR.</li>
          <li>Performance ratio: <strong>{inputs.pr.toFixed(2)}</strong>, calibrated from the
            Phase 1 survey (<code>backend/config/calibration.json</code>; admissible 0.65–0.85).</li>
          <li>Tariff: GERC FY2026-27 urban residential slabs plus FPPPA and 15% duty.</li>
          <li>Degradation: {preset.label}, first year {pct(preset.first_year_loss)}, base{' '}
            {pct(preset.annual_degradation, 2)}/yr (Rahman et al. 2023, Energies 16, 3706).</li>
          <li>All formulas are registered with their sources in <code>docs/FORMULAS.md</code>.</li>
        </ul>
      </Details>
    </div>
  );
}
