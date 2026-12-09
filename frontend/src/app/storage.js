// Saves the person's answers on the device. localStorage works everywhere and is
// instant; inside a Capacitor app the same data is also copied to the native
// Preferences store, which the operating system does not clear under storage pressure.
const KEY = 'solarscope.v1';

const isNative = () => !!window.Capacitor?.isNativePlatform?.();

export function loadSaved() {
  try {
    const raw = window.localStorage.getItem(KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export async function loadNativeSaved() {
  if (!isNative()) return null;
  try {
    const { Preferences } = await import('@capacitor/preferences');
    const { value } = await Preferences.get({ key: KEY });
    return value ? JSON.parse(value) : null;
  } catch {
    return null;
  }
}

export function save(data) {
  const raw = JSON.stringify(data);
  try {
    window.localStorage.setItem(KEY, raw);
  } catch {
    /* private mode or full storage: the app still works for this session */
  }
  if (isNative()) {
    import('@capacitor/preferences')
      .then(({ Preferences }) => Preferences.set({ key: KEY, value: raw }))
      .catch(() => {});
  }
}

export function clearSaved() {
  try {
    window.localStorage.removeItem(KEY);
  } catch {
    /* ignore */
  }
  if (isNative()) {
    import('@capacitor/preferences')
      .then(({ Preferences }) => Preferences.remove({ key: KEY }))
      .catch(() => {});
  }
}
