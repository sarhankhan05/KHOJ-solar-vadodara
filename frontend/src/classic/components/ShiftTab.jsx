import { inr } from '../../format';
import { Caption, Checkbox, Metric, SliderField } from './ui';

export default function ShiftTab({ data, meta, form, set }) {
  const r = data.load_shift;

  function toggle(key, on) {
    const next = on
      ? [...form.appliances, key]
      : form.appliances.filter((k) => k !== key);
    // Keep the engine's appliance order stable.
    const order = meta.appliances.map((a) => a.key);
    set({ appliances: order.filter((k) => next.includes(k)) });
  }

  return (
    <div className="tab-body">
      <h3>Use more of your own solar</h3>
      <Caption>
        Run heavy appliances while the sun is up. Under monthly net metering this mainly helps
        when you would otherwise export units, or with a smart-meter time-of-use discount.
      </Caption>

      <fieldset className="fieldset">
        <legend>Appliances you can shift</legend>
        {meta.appliances.map((a) => (
          <Checkbox
            key={a.key}
            label={a.label}
            checked={form.appliances.includes(a.key)}
            onChange={(on) => toggle(a.key, on)}
          />
        ))}
      </fieldset>

      <div className="inline-field">
        <SliderField
          label="Share moved into solar hours"
          value={form.shift_share}
          onChange={(v) => set({ shift_share: Math.round(v * 10) / 10 })}
          min={0} max={1} step={0.1}
          format={(v) => v.toFixed(1)}
        />
      </div>
      <Checkbox
        label="Smart meter (time-of-use discount 11:00–17:00)"
        checked={form.smart_meter}
        onChange={(v) => set({ smart_meter: v })}
      />

      <div className="metric-row three">
        <Metric label="Shiftable energy" value={`${r.shiftable_kwh_per_day.toFixed(2)} kWh/day`} />
        <Metric label="Value per year" value={inr(r.annual_value_inr)} />
        <Metric
          label="Bill reduction"
          value={r.bill_reduction_pct != null ? `${r.bill_reduction_pct.toFixed(2)}%` : 'n/a'}
        />
      </div>
      {r.notes.map((note, i) => <Caption key={i}>{note}</Caption>)}
    </div>
  );
}
