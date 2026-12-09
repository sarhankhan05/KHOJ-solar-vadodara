import { num, pct } from '../../format';
import { YieldChart } from './Charts';
import { Caption, DataTable, Details, Metric, Notice } from './ui';

const LIFE_FACTORS = [
  ['Heat', 'Ages cells and plastics faster', 'May tops ~41 °C; panels run 25–35 °C hotter'],
  ['Dust', 'Blocks light; can create hot spots', '~0.37%/day soiling in the dry season'],
  ['Monsoon humidity', 'Corrosion and delamination', '80%+ humidity in July–August'],
  ['Shading', 'Hot spots and mismatch losses', 'Check trees and nearby buildings'],
  ['Panel quality', 'LID/PID resistance differs', 'N-type (TOPCon/HJT) ages slower'],
  ['Installation', 'Micro-cracks, poor ventilation', 'Choose a certified installer'],
  ['Inverter', 'Electronics wear out first', 'Budget one replacement'],
  ['Maintenance', 'Cleaning and inspections', 'Clean more often Nov–May'],
];

export default function SizeTab({ data }) {
  const { sizing, inputs, hardware, forecast } = data;
  const preset = forecast.preset;
  const best = hardware.recommended_module;
  const inv = hardware.inverter;
  const flags = sizing.flags;

  return (
    <div className="tab-body">
      <h3>What size do you need?</h3>
      <Caption>
        We compare what your bill needs with what your roof can hold. The smaller of the two
        is the recommendation.
      </Caption>
      <DataTable
        caption="Size comparison"
        columns={[
          { key: 'measure', label: 'Measure' },
          { key: 'value', label: 'Value', numeric: true },
          { key: 'meaning', label: 'Plain meaning' },
        ]}
        rows={[
          {
            measure: 'Your yearly electricity use',
            value: `${num(inputs.annual_consumption_kwh)} kWh`,
            meaning: 'About 12 months of your bill',
          },
          {
            measure: 'Size to cover your target',
            value: `${sizing.demand_kwp.toFixed(1)} kWp`,
            meaning: `To supply ${pct(inputs.offset)} of your yearly use`,
          },
          {
            measure: 'Your roof can hold',
            value: sizing.roof_kwp != null ? `${sizing.roof_kwp.toFixed(1)} kWp` : 'not given',
            meaning: `At ${inputs.area_per_kwp.toFixed(1)} m² per kWp`,
          },
          {
            measure: 'Recommended',
            value: `${sizing.final_kwp.toFixed(1)} kWp`,
            meaning: sizing.limiting_factor === 'demand'
              ? 'Limited by your use, not your roof'
              : 'Limited by your roof area',
          },
        ]}
      />

      {flags.includes('roof_limited') && (
        <Notice kind="warning">
          Your roof is the limit. The recommended size is smaller than your consumption needs.
          Consider higher-efficiency panels or a larger shadow-free area.
        </Notice>
      )}
      {flags.includes('above_sanctioned_load') && (
        <Notice kind="warning">
          This is above your sanctioned load. MGVCL may ask you to increase it before approving
          the connection.
        </Notice>
      )}
      {flags.includes('above_subsidy_cap') && (
        <Notice kind="info">
          Above 3 kWp the PM Surya Ghar subsidy stops. Extra kW still pay back in about 4–5
          years if your home uses the units, but much slower if they are exported at Rs 2.25.
        </Notice>
      )}

      <h3>Hardware to ask for</h3>
      {best && (
        <p>
          <strong>{best.panel_count} panels of {best.wattage_wp.toFixed(0)} Wp</strong> ={' '}
          {best.dc_kwp.toFixed(2)} kWp, using about {best.roof_area_m2.toFixed(1)} m² of roof.
        </p>
      )}
      <DataTable
        caption="Panel options"
        columns={[
          { key: 'size', label: 'Panel size', numeric: true },
          { key: 'count', label: 'Panels', numeric: true },
          { key: 'actual', label: 'Actual size', numeric: true },
          { key: 'roof', label: 'Roof used', numeric: true },
          { key: 'fits', label: 'Fits your roof' },
        ]}
        rows={hardware.modules.map((m) => ({
          size: `${m.wattage_wp.toFixed(0)} Wp`,
          count: m.panel_count,
          actual: `${m.dc_kwp.toFixed(2)} kWp`,
          roof: `${m.roof_area_m2.toFixed(1)} m²`,
          fits: m.fits_roof ? 'Yes' : 'No',
        }))}
      />
      <div className="metric-row two">
        <Metric
          label="Inverter size"
          value={`${inv.ac_kw.toFixed(1)} kW`}
          caption={`DC/AC ratio ${inv.dc_ac_ratio.toFixed(2)} (normal 1.1–1.3)`}
        />
        <Metric
          label="Panels"
          value={best ? `${best.panel_count}` : 'n/a'}
          caption="Fewest panels that still fit your roof"
        />
      </div>
      <Caption>
        Panel count = required kWp ÷ panel Wp, rounded up. A higher-Wp panel means fewer panels
        and less roof space. Match the inverter phase (1-phase or 3-phase) to your MGVCL
        connection.
      </Caption>

      <h3>How much will it make each year?</h3>
      <Caption>
        Panels lose a little output every year. The band shows the optimistic, base and
        conservative cases; the dashed dark line is the warranty minimum.
      </Caption>
      <YieldChart forecast={forecast} />

      <h3>How long will the panels work?</h3>
      <div className="life">
        <div>
          <strong>25 years: warranty</strong>
          <Caption>
            The maker guarantees at least {pct(preset.warranty_retention_at_25)} output in year 25.
          </Caption>
        </div>
        <div>
          <strong>25–30+ years: expected</strong>
          <Caption>Panels keep producing after the warranty, just a little less each year.</Caption>
        </div>
        <div>
          <strong>10–15 years: inverter</strong>
          <Caption>The inverter usually fails first. We include one replacement in year 12.</Caption>
        </div>
      </div>
      <Caption>
        Assumption: {pct(preset.first_year_loss)} loss in year one, then{' '}
        {pct(preset.annual_degradation, 2)}/yr (range 0.45–0.90%). Hot Indian roofs often run
        0.6–0.9%/yr, which is why the conservative case exists.
      </Caption>

      <Details summary="What affects how long a panel actually lasts?">
        <DataTable
          caption="Factors that shorten panel life"
          columns={[
            { key: 'factor', label: 'Factor' },
            { key: 'effect', label: 'Effect' },
            { key: 'where', label: 'In Vadodara' },
          ]}
          rows={LIFE_FACTORS.map(([factor, effect, where]) => ({ factor, effect, where }))}
        />
        <Caption>
          These factors are why we show a range instead of one number. The warranty is a
          guarantee, not a prediction.
        </Caption>
      </Details>
    </div>
  );
}
