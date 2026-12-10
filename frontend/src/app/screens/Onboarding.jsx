import { useEffect, useRef, useState } from 'react';
import { m2ToSqft, roundTo, sqftToM2 } from '../../format';
import { GoalArt, RevenueArt, RoofArt, SizeArt, UsageArt } from '../art/RoofArt';
import BillScan from '../components/BillScan';
import { Choice, Icon, Listen, Stepper, Tip } from '../components/ui';
import { LANGUAGES, useT } from '../i18n';
import { roofLabel } from '../i18n/labels';
import { useStore } from '../store';
import './onboarding.css';

const STEPS = ['lang', 'name', 'usage', 'load', 'roof', 'surface', 'goal', 'review'];
const USAGE = [150, 300, 500, 800];
const SIZE_SQFT = [400, 800, 1200, 2000]; // the value a tap on each option fills in
// Each size option covers a range (sq ft): [from, to]; null means no upper limit.
const SIZE_RANGE_SQFT = [[0, 600], [600, 1000], [1000, 1600], [1600, null]];
const GOALS = [{ pct: 60, share: 0.6 }, { pct: 85, share: 0.85 }, { pct: 100, share: 1 }];
// "Earn from extra power": panels bigger than the bill needs, extra units sold to MGVCL.
const REVENUE_DEFAULT = 125;
const REVENUE_LEVELS = [110, 125, 150];
const nice = (n) => Math.round(n).toLocaleString('en-IN');

export default function Onboarding({ meta, onDone }) {
  const { t, lang } = useT();
  const { profile, patchProfile, settings, setSettings, finishOnboarding, setupAt } = useStore();
  const [i, setI] = useState(setupAt);
  const [scan, setScan] = useState(false);
  const [dir, setDir] = useState(1);
  const top = useRef(null);
  const step = STEPS[i];
  const sqft = settings.areaUnit === 'sqft';

  useEffect(() => { top.current?.scrollIntoView?.({ block: 'start' }); window.scrollTo(0, 0); }, [i]);

  const go = (n) => { setDir(n > i ? 1 : -1); setI(Math.max(0, Math.min(STEPS.length - 1, n))); };
  const next = () => (i === STEPS.length - 1 ? (finishOnboarding(), onDone()) : go(i + 1));
  const area = sqft ? roundTo(m2ToSqft(profile.roof_m2), 10) : roundTo(profile.roof_m2, 1);
  const setArea = (v) => patchProfile({ roof_m2: Math.round((sqft ? sqftToM2(v) : v) * 100) / 100 });
  const name = profile.name.trim();

  const copy = {
    lang: { q: t('onb.lang.q'), hint: '' },
    name: { q: t('onb.name.q'), hint: t('onb.name.hint') },
    usage: { q: t('onb.usage.q'), hint: t('onb.usage.hint') },
    load: { q: t('onb.load.q'), hint: t('onb.load.hint') },
    roof: { q: t('onb.roof.q'), hint: t('onb.roof.hint') },
    surface: { q: t('onb.surface.q'), hint: t('onb.surface.hint') },
    goal: { q: t('onb.goal.q'), hint: t('onb.goal.hint') },
    review: { q: name ? t('onb.review.qName', { name }) : t('onb.review.q'), hint: t('onb.review.hint') },
  }[step];

  const usageIdx = USAGE.indexOf(profile.monthly_kwh);
  const roofSqft = m2ToSqft(profile.roof_m2);
  const sizeIdx = SIZE_RANGE_SQFT.findIndex(([from, to]) => roofSqft >= from && (to == null || roofSqft < to));
  const unitName = sqft ? t('unit.sqft') : t('unit.m2');
  const conv = (v) => (sqft ? v : Math.round(sqftToM2(v) / 5) * 5);
  const rangeText = (k) => {
    const [from, to] = SIZE_RANGE_SQFT[k];
    if (from === 0) return t('onb.roof.range.up', { a: nice(conv(to)), u: unitName });
    if (to == null) return t('onb.roof.range.over', { a: nice(conv(from)), u: unitName });
    return t('onb.roof.range.mid', { a: nice(conv(from)), b: nice(conv(to)), u: unitName });
  };
  const revenue = !!profile.sell_surplus;

  return (
    <div className="screen onb">
      <div ref={top} />
      <header className="onb-top">
        <button type="button" className="iconbtn" onClick={() => go(i - 1)} disabled={i === 0} aria-label={t('ui.back')} style={{ opacity: i === 0 ? 0.25 : 1 }}>
          <Icon.back />
        </button>
        <div className="onb-progress" role="progressbar" aria-valuemin={1} aria-valuemax={STEPS.length} aria-valuenow={i + 1} aria-label={t('onb.progress', { n: i + 1, total: STEPS.length })}>
          <div className="track"><div className="fill" style={{ width: `${((i + 1) / STEPS.length) * 100}%` }} /></div>
          <div className="sun" style={{ left: `${((i + 1) / STEPS.length) * 100}%` }} />
        </div>
        <span className="onb-count">{i + 1}/{STEPS.length}</span>
      </header>

      <main className={`onb-main ${dir > 0 ? 'fwd' : 'back'}`} key={step}>
        <div className="stack">
          <div className="stack sm">
            <h1>{copy.q}</h1>
            {copy.hint && <p className="muted lead">{copy.hint}</p>}
            <div><Listen text={`${copy.q}. ${copy.hint}`} /></div>
          </div>

          {step === 'lang' && (
            <div className="choices">
              {LANGUAGES.map((l) => (
                <Choice key={l.code} on={settings.lang === l.code} title={l.native} sub={l.code === 'en' ? 'English' : undefined}
                  onClick={() => setSettings({ lang: l.code })} />
              ))}
            </div>
          )}

          {step === 'name' && (
            <div className="stack">
              <input className="bigtext" type="text" autoComplete="given-name" maxLength={30} value={profile.name}
                placeholder={t('onb.name.ph')} aria-label={t('onb.name.q')} onChange={(e) => patchProfile({ name: e.target.value })} />
              <p className="muted">{t('onb.name.skip')}</p>
            </div>
          )}

          {step === 'usage' && (
            <div className="stack">
              <div className="choices">
                {USAGE.map((v, k) => (
                  <Choice key={v} on={usageIdx === k} art={<UsageArt level={k + 1} />} title={t(`onb.usage.${k + 1}`)}
                    sub={t(`onb.usage.${k + 1}.sub`)} onClick={() => patchProfile({ monthly_kwh: v })} />
                ))}
              </div>
              <div className="cell"><div className="in stack">
                <strong>{t('onb.usage.exact')}</strong>
                <Stepper value={Math.round(profile.monthly_kwh)} onChange={(v) => patchProfile({ monthly_kwh: v })} min={20} max={5000} step={10}
                  unit={t('onb.usage.unit')} label={t('onb.usage.exact')} />
              </div></div>
              <button type="button" className="btn ghost block" onClick={() => setScan(true)}><Icon.camera /> {t('onb.scan')}</button>
            </div>
          )}

          {step === 'load' && (
            <div className="stack">
              <div className="cell"><div className="in stack">
                <Stepper value={profile.load_kw} onChange={(v) => patchProfile({ load_kw: v })} min={0.5} max={100} step={0.5} decimals={1} unit="kW" label={t('onb.load.q')} />
                <div className="chips" role="group" aria-label={t('onb.load.q')}>
                  {[3, 5, 7, 10, 15].map((v) => (
                    <button key={v} type="button" className={`chip ${profile.load_kw === v ? 'on' : ''}`} aria-pressed={profile.load_kw === v} onClick={() => patchProfile({ load_kw: v })}>{v} kW</button>
                  ))}
                </div>
              </div></div>
              <Tip>{t('onb.load.tip')}</Tip>
            </div>
          )}

          {step === 'roof' && (
            <div className="stack">
              <div className="chips" role="group" aria-label={t('onb.roof.unit')}>
                <button type="button" className={`chip ${sqft ? 'on' : ''}`} aria-pressed={sqft} onClick={() => setSettings({ areaUnit: 'sqft' })}>{t('unit.sqft')}</button>
                <button type="button" className={`chip ${!sqft ? 'on' : ''}`} aria-pressed={!sqft} onClick={() => setSettings({ areaUnit: 'm2' })}>{t('unit.m2')}</button>
              </div>
              <div className="choices two">
                {SIZE_SQFT.map((s, k) => (
                  <Choice key={s} on={sizeIdx === k} art={<SizeArt level={k} />} title={t(`onb.roof.${k + 1}`)}
                    sub={rangeText(k)}
                    onClick={() => patchProfile({ roof_m2: Math.round(sqftToM2(s) * 100) / 100 })} />
                ))}
              </div>
              <div className="cell"><div className="in stack">
                <strong>{t('onb.roof.exact')}</strong>
                <Stepper value={area} onChange={setArea} min={sqft ? 20 : 2} max={sqft ? 20000 : 1800} step={sqft ? 50 : 5}
                  unit={sqft ? t('unit.sqft') : t('unit.m2')} label={t('onb.roof.exact')} decimals={sqft ? 0 : 1} />
              </div></div>
              <Tip>{t('onb.roof.tip')}</Tip>
            </div>
          )}

          {step === 'surface' && (
            <div className="choices two">
              {meta.roof_types.map((r) => (
                <Choice key={r.label} on={profile.roof_type === r.label} art={<RoofArt kind={r.label} />} title={roofLabel(t, r.label)}
                  onClick={() => patchProfile({ roof_type: r.label })} />
              ))}
            </div>
          )}

          {step === 'goal' && (
            <div className="stack">
              <div className="choices">
                {GOALS.map((g) => (
                  <Choice key={g.pct} on={!revenue && profile.offset_pct === g.pct} art={<GoalArt share={g.share} />} title={t(`onb.goal.${g.pct}`)}
                    sub={t(`onb.goal.${g.pct}.sub`)} onClick={() => patchProfile({ offset_pct: g.pct, sell_surplus: false })} />
                ))}
                <Choice on={revenue} art={<RevenueArt />} title={t('onb.goal.rev')} sub={t('onb.goal.rev.sub')}
                  onClick={() => patchProfile({ offset_pct: revenue ? profile.offset_pct : REVENUE_DEFAULT, sell_surplus: true })} />
              </div>
              {revenue && (
                <div className="cell on"><div className="in stack">
                  <strong>{t('onb.goal.rev.q')}</strong>
                  <div className="chips" role="group" aria-label={t('onb.goal.rev.q')}>
                    {REVENUE_LEVELS.map((v) => (
                      <button key={v} type="button" className={`chip ${profile.offset_pct === v ? 'on' : ''}`} aria-pressed={profile.offset_pct === v}
                        onClick={() => patchProfile({ offset_pct: v, sell_surplus: true })}>{t(`onb.goal.rev.${v}`)} · {v}%</button>
                    ))}
                  </div>
                  <Tip>{t('onb.goal.rev.tip')}</Tip>
                </div></div>
              )}
            </div>
          )}

          {step === 'review' && (
            <div className="stack sm">
              {[
                ['usage', t('review.usage'), `${Math.round(profile.monthly_kwh)} ${t('onb.usage.unit')}`],
                ['load', t('review.load'), `${profile.load_kw} kW`],
                ['roof', t('review.roof'), `${area} ${sqft ? t('unit.sqft') : t('unit.m2')}`],
                ['surface', t('review.surface'), roofLabel(t, profile.roof_type)],
                ['goal', t('review.goal'), revenue ? t('review.goal.rev', { pct: profile.offset_pct }) : `${profile.offset_pct}%`],
              ].map(([s, label, value]) => (
                <div className="cell" key={s}><div className="in review-row">
                  <div><div className="muted">{label}</div><div className="review-val">{value}</div></div>
                  <button type="button" className="linkbtn" onClick={() => go(STEPS.indexOf(s))}>{t('ui.change')}</button>
                </div></div>
              ))}
            </div>
          )}
        </div>
      </main>

      <footer className="onb-foot">
        <button type="button" className="btn block" onClick={next} disabled={step === 'lang' && !settings.lang}>
          {step === 'review' ? t('onb.finish') : step === 'name' && !name ? t('ui.skip') : t('ui.next')}
        </button>
      </footer>

      {scan && (
        <BillScan
          onClose={() => setScan(false)}
          onUse={(v) => { patchProfile(v); setScan(false); }}
        />
      )}
    </div>
  );
}
