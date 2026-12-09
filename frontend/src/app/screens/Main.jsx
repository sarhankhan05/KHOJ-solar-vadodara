import { useMemo, useState } from 'react';
import { useCalculation } from '../../useCalculation';
import { Icon, Notice } from '../components/ui';
import { useT } from '../i18n';
import { useStore } from '../store';
import Home from '../tabs/Home';
import Me from '../tabs/Me';
import Money from '../tabs/Money';
import Panels from '../tabs/Panels';
import Tips from '../tabs/Tips';
import './main.css';

const TABS = [
  { id: 'home', icon: Icon.home, Comp: Home },
  { id: 'money', icon: Icon.coin, Comp: Money },
  { id: 'panels', icon: Icon.panel, Comp: Panels },
  { id: 'tips', icon: Icon.bulb, Comp: Tips },
  { id: 'me', icon: Icon.person, Comp: Me },
];

export default function Main({ meta }) {
  const { t } = useT();
  const { profile } = useStore();
  const [tab, setTab] = useState('home');

  // The API gets everything except the display name.
  const request = useMemo(() => {
    const { name, ...rest } = profile; // eslint-disable-line no-unused-vars
    return rest;
  }, [profile]);
  const { data, error, loading } = useCalculation(request);
  const Active = TABS.find((x) => x.id === tab).Comp;

  return (
    <div className="screen main">
      <div className={`updating ${loading && data ? 'on' : ''}`} aria-hidden="true" />
      <main className="main-body" key={tab}>
        {error && <div className="pad"><Notice kind="error">{t('err.calc')} {error}</Notice></div>}
        {!data && !error && (
          <div className="boot" role="status"><div className="spinner" /><p>{t('main.working')}</p></div>
        )}
        {data && <Active data={data} meta={meta} request={request} go={setTab} loading={loading} />}
        {!data && error && tab === 'me' && <Me data={null} meta={meta} request={request} go={setTab} />}
      </main>
      <nav className="bottomnav" aria-label={t('nav.label')}>
        {TABS.map(({ id, icon: I }) => (
          <button key={id} type="button" className={tab === id ? 'on' : ''} aria-current={tab === id ? 'page' : undefined}
            onClick={() => { setTab(id); window.scrollTo({ top: 0 }); }}>
            <span className="ic"><I size={26} /></span>
            <span className="lb">{t(`nav.${id}`)}</span>
          </button>
        ))}
      </nav>
    </div>
  );
}
