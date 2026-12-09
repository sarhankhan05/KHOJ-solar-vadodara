import { inr, num, paybackText, pct } from '../../format';
import { CashChart, OffsetChart } from './Charts';
import { Caption, DataTable, Details, Metric, Notice } from './ui';

export default function MoneyTab({ data }) {
  const { economics: eco, inputs, offset } = data;
  const best = offset.best;

  return (
    <div className="tab-body">
      <h3>What it costs and what it saves</h3>
      <div className="metric-row four">
        <Metric label="You pay after subsidy" value={inr(eco.net_capex_inr)}
          caption={`Subsidy: ${inr(eco.subsidy_inr)}`} />
        <Metric label="Payback" value={paybackText(eco.payback_years)}
          caption="Years to earn back the cost" />
        <Metric label="25-year NPV" value={inr(eco.npv_inr)}
          caption={`At ${inputs.discount_pct.toFixed(0)}% discount rate`} />
        <Metric label="25-year net gain" value={inr(eco.net_25y_gain_inr)}
          caption="Undiscounted, after all costs" />
      </div>

      <h3>Your cash position over time</h3>
      <Caption>
        Below zero you are still recovering the cost; above zero you are ahead. It crosses zero
        at the payback year.
      </Caption>
      <CashChart cash={eco.cash_position} payback={eco.payback_years} />

      <h3>How much should you offset?</h3>
      <Caption>
        More panels is not always better money: this re-runs the whole 25-year model at each
        target offset, including the 3 kWp subsidy cap and surplus at Rs 2.25.
      </Caption>
      <OffsetChart
        scenarios={offset.scenarios}
        best={best}
        current={Math.round(inputs.offset * 100)}
      />
      {best && (
        <Notice kind="success" label="Best value">
          About {pct(best.offset)} offset: {best.system_kwp.toFixed(1)} kWp, NPV{' '}
          {inr(best.npv_inr)}, payback{' '}
          {best.payback_years != null ? `${best.payback_years.toFixed(1)} years` : 'never'}.
        </Notice>
      )}

      <Details summary="Advanced financial measures">
        <DataTable
          caption="Advanced financial measures"
          columns={[
            { key: 'measure', label: 'Measure' },
            { key: 'value', label: 'Value', numeric: true },
            { key: 'meaning', label: 'Plain meaning' },
          ]}
          rows={[
            {
              measure: 'IRR',
              value: eco.irr != null ? pct(eco.irr, 1) : 'n/a',
              meaning: 'Yearly return on the money invested',
            },
            {
              measure: 'LCOE',
              value: `Rs ${eco.lcoe_inr_per_kwh.toFixed(2)}/kWh`,
              meaning: 'Your average cost per solar unit over 25 years',
            },
            {
              measure: 'Total savings',
              value: inr(eco.total_savings_inr),
              meaning: 'Bill savings + export income before costs',
            },
            {
              measure: 'Net cost',
              value: inr(eco.net_capex_inr),
              meaning: 'Installed cost minus subsidy',
            },
          ]}
        />
      </Details>

      <Details summary="Assumptions behind the money">
        <ul className="plain-list">
          <li><strong>Tariff:</strong> GERC FY2026-27 urban residential slabs (Rs 3.05 / 3.50 /
            4.15 / 5.20) plus FPPPA and 15% duty. Fixed charges remain after solar.</li>
          <li><strong>Surplus export:</strong> Rs {inputs.export_rate.toFixed(2)}/kWh (only for
            units above monthly use).</li>
          <li><strong>Subsidy:</strong> PM Surya Ghar, capped at Rs 78,000 (3 kWp).</li>
          <li><strong>Cost:</strong> Rs {num(inputs.capex_per_kwp)}/kWp installed; O&amp;M Rs 4,000/yr
            from year 6; inverter Rs 25,000 in year 12.</li>
          <li><strong>Escalation / discount:</strong> {inputs.escalation_pct.toFixed(0)}% tariff
            increase per year, {inputs.discount_pct.toFixed(0)}% discount rate.</li>
          <li>All formulas and sources: <code>docs/FORMULAS.md</code>.</li>
        </ul>
      </Details>
    </div>
  );
}
