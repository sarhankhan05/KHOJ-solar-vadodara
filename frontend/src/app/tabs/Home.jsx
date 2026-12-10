import { greetingKey, dayPhase, n0, n1, rs, rsWords } from '../fmt';
import BillBars from '../art/BillBars';
import SunHero from '../art/SunHero';
import SunRing from '../art/SunRing';
import { Icon, Listen, Notice } from '../components/ui';
import { useT } from '../i18n';
import { useStore } from '../store';

export default function Home({ data, go }) {
  const { t } = useT();
  const { profile } = useStore();
  const { monthly, hardware, summary, sizing } = data;
  const before = monthly.avg_bill_before_inr;
  const after = monthly.avg_bill_after_inr;
  const saving = monthly.rows?.length
    ? monthly.rows.reduce((sum, r) => sum + r.savings_inr, 0) / monthly.rows.length
    : Math.max(0, before - after);
  const cut = before > 0 ? 1 - after / before : 0;
  const mod = hardware.recommended_module;
  const name = profile.name.trim();
  const amt = rs(saving);
  const greet = `${t(greetingKey(dayPhase()))}${name ? `, ${name}` : ''}`;
  const headline = t('home.save', { amt });
  const [pre, post] = headline.split(amt);

  return (
    <div className="home">
      <div className="hero-wrap">
        <div className="hero-top"><div className="brandmini">SolarScope</div></div>
        <SunHero panels={mod?.panel_count ?? 6} />
      </div>

      <div className="hero-card cell"><div className="in stack sm">
        <div className="greet">{greet}</div>
        <div className="headline">{pre}<span className="money">{amt}</span>{post}</div>
        <div><Listen text={`${greet}. ${headline}`} /></div>
      </div></div>

      <section className="section">
        <div className="card ring-row">
          <SunRing fraction={cut} size={150}>
            <div className="ring-num">{Math.round(cut * 100)}%</div>
            <div className="ring-lab">{t('home.cut')}</div>
          </SunRing>
          <div className="ba">
            <div><div className="ring-lab">{t('home.before')}</div><div className="line"><span className="v before">{rs(before)}</span></div></div>
            <div><div className="ring-lab">{t('home.after')}</div><div className="line"><span className="v after">{rs(after)}</span></div></div>
            <div className="ring-lab">{t('home.permonth')}</div>
          </div>
        </div>
      </section>

      {sizing.limiting_factor === 'roof' && (
        <section className="section"><Notice kind="warn">{t('home.roofLimit')}</Notice></section>
      )}

      <section className="section">
        <h2>{t('home.plan')}</h2>
        <div className="tiles">
          <div className="tile cell"><div className="in">
            <span className="k">{t('home.size')}</span>
            <span className="n">{n1(summary.recommended_kwp)}<small>kW</small></span>
            <span className="d">{t('home.size.d')}</span>
          </div></div>
          <div className="tile cell"><div className="in">
            <span className="k">{t('home.panels')}</span>
            <span className="n">{mod ? mod.panel_count : '–'}</span>
            <span className="d">{mod ? t('home.panels.d', { w: Math.round(mod.wattage_wp) }) : ''}</span>
          </div></div>
          <div className="tile cell"><div className="in">
            <span className="k">{t('home.payback')}</span>
            <span className="n">{summary.payback_years == null ? '–' : n1(summary.payback_years)}<small>{t('unit.years')}</small></span>
            <span className="d">{t('home.payback.d')}</span>
          </div></div>
          <div className="tile cell"><div className="in">
            <span className="k">{t('home.gain')}</span>
            <span className="n" style={{ color: 'var(--leaf)', fontSize: '1.7rem' }}>{rsWords(summary.net_25y_gain_inr, t)}</span>
            <span className="d">{t('home.gain.d')}</span>
          </div></div>
        </div>
      </section>

      <section className="section">
        <h2>{t('home.bills')}</h2>
        <div className="card">
          <BillBars rows={monthly.rows} labels={{ tap: t('home.bills.tap'), alt: t('home.bills.alt'), before: t('home.before'), after: t('home.after') }} />
        </div>
      </section>

      <section className="section" style={{ paddingBottom: '1.6rem' }}>
        <button type="button" className="btn block" onClick={() => go('money')}><Icon.coin /> {t('home.cta')}</button>
        <p className="muted center" style={{ marginTop: '0.8rem', fontSize: '0.9rem' }}>{t('home.estimate')}</p>
      </section>
    </div>
  );
}
