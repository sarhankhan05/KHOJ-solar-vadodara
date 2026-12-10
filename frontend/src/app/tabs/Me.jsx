import { useState } from 'react';
import { downloadReport } from '../../api';
import BillScan from '../components/BillScan';
import { Icon, Listen, Notice, Sheet, Stepper } from '../components/ui';
import { LANGUAGES, useT } from '../i18n';
import { useStore } from '../store';

export default function Me({ meta, request }) {
  const { t } = useT();
  const { profile, patchProfile, settings, setSettings, reopenSetup, resetAll, defaults } = useStore();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [confirm, setConfirm] = useState(false);
  const [scanOpen, setScanOpen] = useState(false);

  async function download() {
    setBusy(true);
    setError(null);
    try {
      const blob = await downloadReport(request);
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'solarscope-report.pdf';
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

  const resetAdvanced = () => defaults && patchProfile({
    technology: defaults.technology,
    capex_per_kwp: defaults.capex_per_kwp,
    export_rate: defaults.export_rate,
    psh: defaults.psh,
    pr: defaults.pr,
    area_per_kwp: defaults.area_per_kwp,
    escalation_pct: defaults.escalation_pct,
    discount_pct: defaults.discount_pct,
  });

  return (
    <div className="stack pad" style={{ paddingTop: 'calc(1rem + var(--safe-top))', paddingBottom: '2rem' }}>
      <h1>{t('me.title')}</h1>

      <div className="card stack">
        <label htmlFor="me-name"><strong>{t('me.name')}</strong></label>
        <input id="me-name" className="bigtext" type="text" maxLength={30} value={profile.name} placeholder={t('onb.name.ph')} onChange={(e) => patchProfile({ name: e.target.value })} />
      </div>

      <div className="card stack">
        <strong>{t('me.lang')}</strong>
        <div className="chips" role="group" aria-label={t('me.lang')}>
          {LANGUAGES.map((l) => (
            <button key={l.code} type="button" className={`chip ${(settings.lang || 'en') === l.code ? 'on' : ''}`} aria-pressed={(settings.lang || 'en') === l.code} onClick={() => setSettings({ lang: l.code })}>{l.native}</button>
          ))}
        </div>
        <strong>{t('me.size')}</strong>
        <div className="sizepick" role="group" aria-label={t('me.size')}>
          {[0, 1, 2].map((s) => (
            <button key={s} type="button" className={settings.textSize === s ? 'on' : ''} aria-pressed={settings.textSize === s} onClick={() => setSettings({ textSize: s })}
              aria-label={t(`me.size.${s}`)}>
              <span style={{ fontSize: `${1 + s * 0.45}rem`, fontFamily: 'var(--font-head)', fontWeight: 800 }}>Aa</span>
              <span>{t(`me.size.${s}`)}</span>
            </button>
          ))}
        </div>
        <Listen text={t('me.listenDemo')} />
      </div>

      <button type="button" className="btn ghost block" onClick={() => setScanOpen(true)}><Icon.camera /> {t('me.scan')}</button>
      <button type="button" className="btn ghost block" onClick={() => reopenSetup(7)}><Icon.person /> {t('me.edit')}</button>
      <button type="button" className="btn block" onClick={download} disabled={busy}><Icon.doc /> {busy ? t('me.building') : t('me.pdf')}</button>
      {error && <Notice kind="error">{error}</Notice>}
      <p className="muted" style={{ fontSize: '0.9rem' }}>{t('me.pdf.d')}</p>

      <details className="card more">
        <summary><strong>{t('me.adv')}</strong></summary>
        <div className="stack" style={{ marginTop: '0.9rem' }}>
          <p className="muted">{t('me.adv.d')}</p>
          <strong>{t('me.tech')}</strong>
          <div className="chips" role="group" aria-label={t('me.tech')}>
            {meta.technologies.map((x) => (
              <button key={x.key} type="button" className={`chip ${profile.technology === x.key ? 'on' : ''}`} aria-pressed={profile.technology === x.key} onClick={() => patchProfile({ technology: x.key })}>{x.label}</button>
            ))}
          </div>
          <strong>{t('me.capex')}</strong>
          <Stepper value={profile.capex_per_kwp} onChange={(v) => patchProfile({ capex_per_kwp: v })} min={20000} max={150000} step={1000} unit="₹ / kW" label={t('me.capex')} />
          <strong>{t('me.export')}</strong>
          <Stepper value={profile.export_rate} onChange={(v) => patchProfile({ export_rate: v })} min={0} max={10} step={0.25} decimals={2} unit="₹ / unit" label={t('me.export')} />
          <strong>{t('me.psh')}</strong>
          <Stepper value={profile.psh} onChange={(v) => patchProfile({ psh: v })} min={3} max={8} step={0.05} decimals={2} unit="kWh/m²" label={t('me.psh')} />
          <strong>{t('me.pr')}</strong>
          <Stepper value={profile.pr} onChange={(v) => patchProfile({ pr: v })} min={0.5} max={0.95} step={0.01} decimals={2} label={t('me.pr')} />
          <strong>{t('me.areaPerKwp')}</strong>
          <Stepper value={profile.area_per_kwp} onChange={(v) => patchProfile({ area_per_kwp: v })} min={5} max={12} step={0.5} decimals={1} unit="m²/kW" label={t('me.areaPerKwp')} />
          <strong>{t('me.escalation')}</strong>
          <Stepper value={profile.escalation_pct} onChange={(v) => patchProfile({ escalation_pct: v })} min={0} max={10} step={0.5} decimals={1} unit="%" label={t('me.escalation')} />
          <strong>{t('me.discount')}</strong>
          <Stepper value={profile.discount_pct} onChange={(v) => patchProfile({ discount_pct: v })} min={0} max={20} step={0.5} decimals={1} unit="%" label={t('me.discount')} />
          <button type="button" className="linkbtn" onClick={resetAdvanced}>{t('me.adv.reset')}</button>
        </div>
      </details>

      <div className="stack sm center">
        <a className="linkbtn" href="?view=classic">{t('me.classic')}</a>
        <button type="button" className="linkbtn" style={{ color: 'var(--danger)' }} onClick={() => setConfirm(true)}>{t('me.reset')}</button>
        <p className="muted" style={{ fontSize: '0.85rem' }}>SolarScope · {t('me.about')}</p>
      </div>

      {confirm && (
        <Sheet title={t('me.reset.q')} onClose={() => setConfirm(false)}>
          <div className="stack">
            <p>{t('me.reset.d')}</p>
            <button type="button" className="btn dark block" onClick={() => { resetAll(); setConfirm(false); }}>{t('me.reset.yes')}</button>
            <button type="button" className="btn ghost block" onClick={() => setConfirm(false)}>{t('ui.cancel')}</button>
          </div>
        </Sheet>
      )}
      {scanOpen && (
        <BillScan
          onClose={() => setScanOpen(false)}
          onUse={(v) => { patchProfile(v); setScanOpen(false); }}
        />
      )}
    </div>
  );
}
