import { useId, useState } from 'react';
import { scanBill } from '../../api';
import { pct } from '../../format';
import { Caption, Checkbox, DataTable, Details, Notice, NumberField, SelectField } from './ui';

/**
 * Optional MGVCL bill scan with a mandatory confirmation step: scanned values
 * never reach the sizing engine until the person ticks the check box.
 */
export default function BillScan({ onUse }) {
  const fileId = useId();
  const textId = useId();
  const [file, setFile] = useState(null);
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [result, setResult] = useState(null);
  const [units, setUnits] = useState(0);
  const [months, setMonths] = useState('1');
  const [checked, setChecked] = useState(false);
  const [useError, setUseError] = useState(null);

  const canScan = (file || text.trim()) && !busy;

  async function scan() {
    setBusy(true);
    setError(null);
    setResult(null);
    setChecked(false);
    setUseError(null);
    try {
      const r = await scanBill({ file, text });
      setResult(r);
      setUnits(r.bill.units_consumed_kwh ?? 0);
      const parsed = r.bill.billing_period_months || 1;
      setMonths(String([1, 2].includes(parsed) ? parsed : 1));
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  function use() {
    if (result.bill.sanctioned_load_kw == null || units <= 0) {
      setUseError('Sanctioned load and positive units are required.');
      return;
    }
    setUseError(null);
    onUse({
      monthly_kwh: units / Number(months),
      load_kw: result.bill.sanctioned_load_kw,
      month: result.bill.billing_month,
    });
  }

  return (
    <Details summary="Have an MGVCL bill? Scan it (optional)">
      <div className="field">
        <label className="field-label" htmlFor={fileId}>MGVCL bill (PDF or photo)</label>
        <input
          id={fileId}
          type="file"
          accept=".pdf,.png,.jpg,.jpeg"
          onChange={(e) => setFile(e.target.files?.[0] ?? null)}
        />
      </div>
      <div className="field">
        <label className="field-label" htmlFor={textId}>…or paste bill text</label>
        <textarea id={textId} rows={3} value={text} onChange={(e) => setText(e.target.value)} />
      </div>
      <button type="button" className="btn btn-secondary" disabled={!canScan} onClick={scan}>
        {busy ? 'Scanning…' : 'Scan bill'}
      </button>
      <Caption>Bills are read on your computer and are never stored.</Caption>

      {error && <Notice kind="error">{error}</Notice>}

      {result && (
        <div className="scan-result">
          <Caption>
            Overall confidence {pct(result.overall_confidence)} ({result.confidence_band})
          </Caption>
          <DataTable
            caption="Fields read from the bill"
            columns={[
              { key: 'label', label: 'Field' },
              { key: 'value', label: 'Value' },
              { key: 'conf', label: 'Conf.', numeric: true },
            ]}
            rows={result.fields.map((f) => ({
              label: f.label, value: f.value, conf: pct(f.confidence),
            }))}
          />
          {result.issues.map((issue, i) => (
            <Notice key={i} kind={issue.severity === 'error' ? 'error' : 'warning'}>
              {issue.field}: {issue.message}
            </Notice>
          ))}

          <NumberField
            label="Units on this bill (kWh)"
            value={units}
            onChange={setUnits}
            min={0}
            max={100000}
            step={1}
          />
          <SelectField
            label="Billing period covered"
            value={months}
            onChange={setMonths}
            options={[
              { value: '1', label: '1 month(s)' },
              { value: '2', label: '2 month(s)' },
            ]}
          />
          <Checkbox
            label="I checked these values against the bill"
            checked={checked}
            onChange={setChecked}
          />
          <button type="button" className="btn" disabled={!checked} onClick={use}>
            Use bill values
          </button>
          {useError && <Notice kind="error">{useError}</Notice>}
        </div>
      )}
    </Details>
  );
}
