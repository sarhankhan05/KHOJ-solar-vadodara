import { useCallback, useEffect, useState } from 'react';

// The guide's own answers (which appliances, their size and weekly use, who is home,
// whether a timer is used). Kept apart from the main profile so that changing them
// never re-runs the sizing calculation.
const KEY = 'solarscope.shift.v1';
const DEFAULT = { items: { washing_machine: {}, dishwasher: {} }, presence: 'sometimes', automation: false };

function read(seed) {
  try {
    const raw = window.localStorage.getItem(KEY);
    if (raw) {
      const v = JSON.parse(raw);
      if (v && typeof v.items === 'object') return { ...DEFAULT, ...v };
    }
  } catch {
    /* fall through to the defaults */
  }
  if (seed?.length) return { ...DEFAULT, items: Object.fromEntries(seed.map((k) => [k, {}])) };
  return DEFAULT;
}

export function useShiftConfig(seed) {
  const [cfg, setCfg] = useState(() => read(seed));
  useEffect(() => {
    try {
      window.localStorage.setItem(KEY, JSON.stringify(cfg));
    } catch {
      /* private mode: works for this session */
    }
  }, [cfg]);
  const patch = useCallback((p) => setCfg((c) => ({ ...c, ...p })), []);
  const toggle = useCallback(
    (key) =>
      setCfg((c) => {
        const items = { ...c.items };
        if (key in items) delete items[key];
        else items[key] = {};
        return { ...c, items };
      }),
    [],
  );
  const setItem = useCallback(
    (key, p) => setCfg((c) => ({ ...c, items: { ...c.items, [key]: { ...(c.items[key] || {}), ...p } } })),
    [],
  );
  return { cfg, patch, toggle, setItem };
}
