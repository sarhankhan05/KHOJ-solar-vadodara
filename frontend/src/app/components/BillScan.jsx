import { useEffect, useRef, useState } from 'react';
import { billStatus, scanBill } from '../../api';
import { useT } from '../i18n';
import { Icon, Notice, Sheet, Stepper } from './ui';

/**
 * Take a photo of the light bill, read it, and ask the person to confirm.
 * Nothing reaches the plan until they tap "Yes, use these".
 */
export default function BillScan({ onUse, onClose }) {
  const { t } = useT();
  const fileRef = useRef(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [result, setResult] = useState(null);
  const [units, setUnits] = useState(0);
  const [months, setMonths] = useState(1);
  const [loadKw, setLoadKw] = useState(null);
  const [pasted, setPasted] = useState('');
  const [status, setStatus] = useState(null); // null = unknown yet

  // Is Tesseract installed where the backend runs? Tell the person early, not after a failed scan.
  useEffect(() => {
    let alive = true;
    billStatus().then((s) => alive && setStatus(s)).catch(() => alive && setStatus(null));
    return () => { alive = false; };
  }, []);

  async function runScan(payload) {
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      const r = await scanBill(payload);
      setResult(r);
      setUnits(Math.round(r.bill.units_consumed_kwh ?? 0));
      const parsed = r.bill.billing_period_months || 1;
      setMonths([1, 2].includes(parsed) ? parsed : 1);
      setLoadKw(r.bill.sanctioned_load_kw ?? null);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function pick(e) {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    await runScan({ file });
  }

  const loadFound = result?.bill.sanctioned_load_kw != null;
  const canUse = result && units > 0 && loadKw != null && loadKw > 0;
  const notReady = status && status.ready === false;

  return (
    <Sheet title={t('scan.title')} onClose={onClose}>
      <div className="stack">
        {notReady ? (
          <>
            <Notice kind="warn"><strong>{t('scan.setupTitle')}</strong><br />{t('scan.setupHelp')}</Notice>
            {status.hint && <p className="muted" style={{ fontSize: '0.9rem', wordBreak: 'break-word' }}><code>{status.hint}</code></p>}
            <button type="button" className="btn ghost block" onClick={onClose}>{t('scan.typeMyself')}</button>
          </>
        ) : (
          <>
            <p className="muted">{t('scan.help')}</p>
            <p className="muted" style={{ fontSize: '0.92rem' }}>{t('scan.tips')}</p>
          </>
        )}
        <input ref={fileRef} type="file" accept="image/*,.pdf" hidden onChange={pick} />
        <button type="button" className="btn block" onClick={() => fileRef.current?.click()} disabled={busy}>
          <Icon.doc /> {busy ? t('scan.reading') : result ? t('scan.again') : t('scan.photo')}
        </button>
        <details className="more">
          <summary>{t('scan.orPaste')}</summary>
          <div className="stack sm" style={{ marginTop: '0.5rem' }}>
            <textarea
              rows={4}
              value={pasted}
              placeholder={t('scan.pastePh')}
              onChange={(e) => setPasted(e.target.value)}
              style={{ width: '100%', padding: '0.6rem', borderRadius: 12, border: '2px solid var(--line)', font: 'inherit' }}
            />
            <button
              type="button"
              className="btn ghost block"
              disabled={busy || !pasted.trim()}
              onClick={() => runScan({ text: pasted })}
            >
              {t('scan.readText')}
            </button>
          </div>
        </details>
        {busy && <div className="row" style={{ justifyContent: 'center' }}><div className="spinner" /></div>}
        {error && <Notice kind="error">{t('scan.failed')} {error}</Notice>}

        {result && (
          <div className="stack">
            <h3>{t('scan.found')}</h3>
            <Stepper value={units} onChange={setUnits} min={0} max={100000} step={10} unit={t('scan.units', { m: months })} label={t('scan.units', { m: months })} />
            <div className="chips" role="group" aria-label={t('scan.period')}>
              {[1, 2].map((m) => (
                <button key={m} type="button" className={`chip ${months === m ? 'on' : ''}`} aria-pressed={months === m} onClick={() => setMonths(m)}>
                  {t('scan.months', { m })}
                </button>
              ))}
            </div>
            {loadFound ? (
              <p><strong>{t('scan.load')}:</strong> {result.bill.sanctioned_load_kw} kW</p>
            ) : (
              <>
                <Notice kind="warn">{t('scan.loadAskHelp')}</Notice>
                <Stepper value={loadKw ?? 3} onChange={setLoadKw} min={0.5} max={25} step={0.5} decimals={1} unit="kW" label={t('scan.loadAsk')} />
              </>
            )}
            {result.reads > 1 && <p className="muted" style={{ fontSize: '0.9rem' }}>{t('scan.checked', { n: result.reads })}</p>}
            {result.source === 'pdf-scan' && <p className="muted" style={{ fontSize: '0.9rem' }}>{t('scan.pdfScan')}</p>}
            {result.issues.map((issue, i) => (
              <Notice key={i} kind={issue.severity === 'error' ? 'error' : 'warn'}>{issue.message}</Notice>
            ))}
            <button
              type="button" className="btn block" disabled={!canUse}
              onClick={() => onUse({ monthly_kwh: Math.round((units / months) * 10) / 10, load_kw: loadKw ?? result.bill.sanctioned_load_kw })}
            >
              <Icon.check /> {t('scan.use')}
            </button>
            <p className="muted" style={{ fontSize: '0.9rem' }}>{t('scan.private')}</p>
          </div>
        )}
      </div>
    </Sheet>
  );
}
