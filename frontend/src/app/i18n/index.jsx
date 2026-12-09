import { useCallback } from 'react';
import { useStore } from '../store';
import en from './en';
import gu from './gu';
import hi from './hi';

export const LANGUAGES = [
  { code: 'en', native: 'English' },
  { code: 'hi', native: 'हिन्दी' },
  { code: 'gu', native: 'ગુજરાતી' },
];

const DICTS = { en, hi, gu };

/** t('key', { name: 'Asha' }) fills {name}. Falls back to English, then to the key. */
export function useT() {
  const { settings } = useStore();
  const lang = settings.lang || 'en';
  const t = useCallback(
    (key, vars) => {
      let text = DICTS[lang][key] ?? en[key] ?? key;
      if (vars) {
        for (const [k, v] of Object.entries(vars)) text = text.replaceAll(`{${k}}`, v);
      }
      return text;
    },
    [lang],
  );
  return { t, lang };
}
