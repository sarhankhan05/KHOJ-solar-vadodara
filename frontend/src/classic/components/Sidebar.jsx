import BillScan from './BillScan';
import { Caption, Details, Notice, NumberField, SelectField, SliderField } from './ui';

export default function Sidebar({ meta, form, set, bill, onUseBill, onClearBill }) {
  const techOptions = meta.technologies.map((t) => ({ value: t.key, label: t.label }));
  const roofOptions = meta.roof_types.map((r) => ({ value: r.label, label: r.label }));

  return (
    <aside className="sidebar" aria-label="Your home">
      <h2>Your home</h2>
      <Caption>Start with your monthly bill. Every other field has a sensible default.</Caption>

      <BillScan onUse={onUseBill} />

      {bill && (
        <div className="bill-confirmed">
          <Notice kind="success">
            Using confirmed bill: {bill.monthly_kwh.toFixed(0)} kWh/month,{' '}
            {bill.load_kw.toFixed(1)} kW sanctioned load.
          </Notice>
          <button type="button" className="btn btn-secondary" onClick={onClearBill}>
            Clear bill values
          </button>
        </div>
      )}

      <NumberField
        label="Average monthly electricity use (kWh)"
        hint="This is the “units” on your MGVCL bill. 1 unit = 1 kWh."
        value={bill ? bill.monthly_kwh : form.monthly_kwh}
        onChange={(v) => set({ monthly_kwh: v })}
        min={1} max={10000} step={10} disabled={!!bill}
      />
      <NumberField
        label="Sanctioned load (kW)"
        hint="Printed on your bill. It sets fixed charges, not a hard limit on solar."
        value={bill ? bill.load_kw : form.load_kw}
        onChange={(v) => set({ load_kw: v })}
        min={0.5} max={25} step={0.5} disabled={!!bill}
      />
      <NumberField
        label="Shadow-free roof area (m²)"
        hint="The part of the roof that gets sun most of the day. 1 kWp needs about 7 m²."
        value={form.roof_m2}
        onChange={(v) => set({ roof_m2: v })}
        min={1} max={2000} step={1}
      />
      <SelectField
        label="Roof surface"
        hint="Used only for the bifacial panel score. Darker roofs reflect less light."
        value={form.roof_type}
        onChange={(v) => set({ roof_type: v })}
        options={roofOptions}
      />
      <SliderField
        label="How much of your yearly use should solar cover?"
        hint="100% can create surplus that is paid only Rs 2.25/unit. 80–90% is usually best value."
        value={form.offset_pct}
        onChange={(v) => set({ offset_pct: v })}
        min={50} max={100} step={5}
        format={(v) => `${v}%`}
      />
      <SelectField
        label="Panel technology"
        hint="Mono PERC is cheapest. TOPCon and HJT age slower. Bifacial needs a bright, open roof."
        value={form.technology}
        onChange={(v) => set({ technology: v })}
        options={techOptions}
      />

      <Details summary="Advanced settings (optional)">
        <NumberField
          label="Solar resource, PSH (kWh/m²/day)"
          hint="Peak sun hours for Vadodara (NASA POWER). Leave it unless you have measured data."
          value={form.psh} onChange={(v) => set({ psh: v })} min={3} max={8} step={0.05}
        />
        <NumberField
          label="Performance ratio"
          hint="Share of sunlight that becomes usable electricity. Calibrated from 23 field sites."
          value={form.pr} onChange={(v) => set({ pr: v })} min={0.5} max={0.95} step={0.01}
        />
        <NumberField
          label="Roof area per kWp (m²)"
          hint="Modern modules need 6.5–7.5 m² per kWp including spacing."
          value={form.area_per_kwp} onChange={(v) => set({ area_per_kwp: v })}
          min={5} max={12} step={0.5}
        />
        <NumberField
          label="Installed cost (Rs/kWp)"
          hint="Typical Vadodara quotes are Rs 50,000–75,000/kWp for homes."
          value={form.capex_per_kwp} onChange={(v) => set({ capex_per_kwp: v })}
          min={20000} max={150000} step={1000}
        />
        <NumberField
          label="Surplus export rate (Rs/kWh)"
          hint="What the DISCOM pays for extra units after monthly netting."
          value={form.export_rate} onChange={(v) => set({ export_rate: v })}
          min={0} max={10} step={0.25}
        />
        <NumberField
          label="Tariff increase (%/yr)"
          value={form.escalation_pct} onChange={(v) => set({ escalation_pct: v })}
          min={0} max={10} step={0.5}
        />
        <NumberField
          label="Discount rate (%)"
          value={form.discount_pct} onChange={(v) => set({ discount_pct: v })}
          min={0} max={20} step={0.5}
        />
      </Details>
    </aside>
  );
}
