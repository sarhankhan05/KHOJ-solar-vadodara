import { useEffect, useId, useState } from 'react';

export function Field({ label, hint, error, children, htmlFor }) {
  return (
    <div className="field">
      <label className="field-label" htmlFor={htmlFor}>
        {label}
      </label>
      {children}
      {error ? (
        <p className="field-error" role="alert">{error}</p>
      ) : hint ? (
        <p className="field-hint">{hint}</p>
      ) : null}
    </div>
  );
}

/** Number input that only reports values inside [min, max]. */
export function NumberField({
  label, hint, value, onChange, min, max, step = 1, disabled = false, suffix,
}) {
  const id = useId();
  const [draft, setDraft] = useState(String(value));

  useEffect(() => {
    if (Number(draft) !== value) setDraft(String(value));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value]);

  const parsed = Number(draft);
  const valid = draft.trim() !== '' && Number.isFinite(parsed) && parsed >= min && parsed <= max;
  const range = `Enter a value from ${min.toLocaleString('en-IN')} to ${max.toLocaleString('en-IN')}.`;

  return (
    <Field label={label} hint={hint} error={valid ? null : range} htmlFor={id}>
      <div className="input-wrap">
        <input
          id={id}
          type="number"
          inputMode="decimal"
          value={draft}
          min={min}
          max={max}
          step={step}
          disabled={disabled}
          aria-invalid={!valid}
          onChange={(e) => {
            setDraft(e.target.value);
            const v = Number(e.target.value);
            if (e.target.value.trim() !== '' && Number.isFinite(v) && v >= min && v <= max) {
              onChange(v);
            }
          }}
          onBlur={() => { if (!valid) setDraft(String(value)); }}
        />
        {suffix && <span className="input-suffix">{suffix}</span>}
      </div>
    </Field>
  );
}

export function SelectField({ label, hint, value, onChange, options }) {
  const id = useId();
  return (
    <Field label={label} hint={hint} htmlFor={id}>
      <select id={id} value={value} onChange={(e) => onChange(e.target.value)}>
        {options.map((o) => (
          <option key={o.value} value={o.value}>{o.label}</option>
        ))}
      </select>
    </Field>
  );
}

export function SliderField({ label, hint, value, onChange, min, max, step, format }) {
  const id = useId();
  return (
    <Field label={label} hint={hint} htmlFor={id}>
      <div className="slider-row">
        <input
          id={id}
          type="range"
          value={value}
          min={min}
          max={max}
          step={step}
          onChange={(e) => onChange(Number(e.target.value))}
        />
        <output htmlFor={id} className="slider-value">{format(value)}</output>
      </div>
    </Field>
  );
}

export function Checkbox({ label, checked, onChange, disabled }) {
  const id = useId();
  return (
    <div className="check">
      <input id={id} type="checkbox" checked={checked} disabled={disabled}
        onChange={(e) => onChange(e.target.checked)} />
      <label htmlFor={id}>{label}</label>
    </div>
  );
}

export function Notice({ kind = 'info', label, children }) {
  const role = kind === 'error' ? 'alert' : 'status';
  const defaults = { error: 'Problem', warning: 'Heads up', info: 'Note', success: null };
  const prefix = label ?? defaults[kind];
  return (
    <div className={`notice notice-${kind}`} role={role}>
      {prefix && <strong>{prefix}. </strong>}
      {children}
    </div>
  );
}

export function Metric({ label, value, caption, tone }) {
  return (
    <div className={`metric ${tone ? `metric-${tone}` : ''}`}>
      <div className="metric-label">{label}</div>
      <div className="metric-value">{value}</div>
      {caption && <div className="metric-caption">{caption}</div>}
    </div>
  );
}

export function DataTable({ columns, rows, caption }) {
  return (
    <div className="table-scroll">
      <table>
        {caption && <caption className="sr-only">{caption}</caption>}
        <thead>
          <tr>
            {columns.map((c) => (
              <th key={c.key} scope="col" className={c.numeric ? 'num' : ''}>{c.label}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i}>
              {columns.map((c) => (
                <td key={c.key} className={c.numeric ? 'num' : ''}>{row[c.key]}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Details({ summary, children, defaultOpen = false }) {
  return (
    <details className="details" open={defaultOpen}>
      <summary>{summary}</summary>
      <div className="details-body">{children}</div>
    </details>
  );
}

export const Caption = ({ children }) => <p className="caption">{children}</p>;
