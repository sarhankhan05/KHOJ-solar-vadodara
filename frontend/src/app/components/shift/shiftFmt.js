import { useMemo } from 'react';
import { useT } from '../../i18n';

const LOCALE = { en: 'en-IN', hi: 'hi-IN', gu: 'gu-IN' };

/** Clock times in the person's language: 10.5 -> "10:30 am". */
export function useClock() {
  const { lang } = useT();
  return useMemo(() => {
    const f = new Intl.DateTimeFormat(LOCALE[lang] || 'en-IN', { hour: 'numeric', minute: '2-digit' });
    const h = new Intl.DateTimeFormat(LOCALE[lang] || 'en-IN', { hour: 'numeric' });
    const at = (x) => {
      const m = Math.round(x * 60) % 1440;
      return new Date(2000, 0, 1, Math.floor(m / 60), m % 60);
    };
    return { time: (x) => f.format(at(x)), hour: (x) => h.format(at(x)) };
  }, [lang]);
}

export const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

export function useMonthNames() {
  const { lang } = useT();
  return useMemo(() => {
    const f = new Intl.DateTimeFormat(LOCALE[lang] || 'en-IN', { month: 'short' });
    return MONTHS.map((_, i) => f.format(new Date(2000, i, 1)));
  }, [lang]);
}

export const sgn = (v) => (v < 0 ? '−' : '');
export const rsAbs = (v) => `₹${Math.abs(Math.round(v)).toLocaleString('en-IN')}`;
export const rsSigned = (v) => `${sgn(Math.round(v))}${rsAbs(v)}`;
