import { useCallback, useEffect, useState } from 'react';
import { getMeta } from '../api';
import { useT } from './i18n';
import Main from './screens/Main';
import Onboarding from './screens/Onboarding';
import Splash from './screens/Splash';
import { StoreProvider, useStore } from './store';

// ?splash=0 skips the opening animation (handy for testing and screenshots).
const SKIP_SPLASH = new URLSearchParams(window.location.search).get('splash') === '0';

function Shell() {
  const { t } = useT();
  const { onboarded, applyDefaults } = useStore();
  const [phase, setPhase] = useState(SKIP_SPLASH ? 'app' : 'splash');
  const [meta, setMeta] = useState(null);
  const [error, setError] = useState(null);

  const load = useCallback(() => {
    setError(null);
    getMeta().then((m) => { setMeta(m); applyDefaults(m.defaults); }).catch((e) => setError(e.message));
  }, [applyDefaults]);
  useEffect(load, [load]);

  if (phase === 'splash') return <Splash onDone={() => setPhase('app')} />;

  if (error) {
    return (
      <div className="screen pad" style={{ justifyContent: 'center', gap: '1rem' }}>
        <h1>{t('err.title')}</h1>
        <div className="notice error">{error}</div>
        <p className="muted">{t('err.hint')}</p>
        <button type="button" className="btn block" onClick={load}>{t('err.retry')}</button>
      </div>
    );
  }
  if (!meta) return <div className="boot" role="status"><div className="spinner" /></div>;
  return onboarded ? <Main meta={meta} /> : <Onboarding meta={meta} onDone={() => {}} />;
}

export default function App() {
  return (
    <StoreProvider>
      <Shell />
    </StoreProvider>
  );
}
