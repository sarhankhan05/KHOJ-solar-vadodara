import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { clearSaved, loadNativeSaved, loadSaved, save } from './storage';

const StoreContext = createContext(null);
export const useStore = () => useContext(StoreContext);

const DEFAULT_SETTINGS = { lang: null, textSize: 0, areaUnit: 'sqft' };

/** Holds the person's answers (profile), settings and whether setup is finished. */
export function StoreProvider({ children }) {
  const saved = useMemo(() => loadSaved(), []);
  const [settings, setSettingsState] = useState({ ...DEFAULT_SETTINGS, ...(saved?.settings || {}) });
  const [profile, setProfile] = useState({ name: '', ...(saved?.profile || {}) });
  const [defaults, setDefaults] = useState(null);
  const [onboarded, setOnboarded] = useState(!!saved?.onboarded);
  const [setupAt, setSetupAt] = useState(0); // which question to open when editing answers

  // Native apps: pick up data from the native store if the web copy was cleared.
  useEffect(() => {
    if (saved) return;
    loadNativeSaved().then((native) => {
      if (!native) return;
      setSettingsState({ ...DEFAULT_SETTINGS, ...(native.settings || {}) });
      setProfile((p) => ({ ...p, ...(native.profile || {}) }));
      setOnboarded(!!native.onboarded);
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    save({ settings, profile, onboarded });
  }, [settings, profile, onboarded]);

  // Text size: scales every rem-based size in the app.
  useEffect(() => {
    document.documentElement.dataset.textsize = String(settings.textSize);
    document.documentElement.lang = settings.lang || 'en';
  }, [settings.textSize, settings.lang]);

  // The backend is the source of truth for default values; saved answers win over them.
  const applyDefaults = useCallback((d) => {
    setDefaults(d);
    setProfile((p) => ({ name: '', ...d, ...p }));
  }, []);

  const setSettings = useCallback((patch) => setSettingsState((s) => ({ ...s, ...patch })), []);
  const patchProfile = useCallback((patch) => setProfile((p) => ({ ...p, ...patch })), []);

  const resetAll = useCallback(() => {
    clearSaved();
    setSettingsState(DEFAULT_SETTINGS);
    setProfile({ name: '', ...(defaults || {}) });
    setSetupAt(0);
    setOnboarded(false);
  }, [defaults]);

  const value = useMemo(
    () => ({
      settings, setSettings, profile, patchProfile, onboarded,
      finishOnboarding: () => setOnboarded(true),
      setupAt,
      reopenSetup: (at = 0) => { setSetupAt(at); setOnboarded(false); },
      resetAll, defaults, applyDefaults,
    }),
    [settings, setSettings, profile, patchProfile, onboarded, setupAt, resetAll, defaults, applyDefaults],
  );
  return <StoreContext.Provider value={value}>{children}</StoreContext.Provider>;
}
