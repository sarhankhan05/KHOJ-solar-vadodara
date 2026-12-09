// Rupees the way people read them: Rs 8.4 lakh, Rs 1.2 crore, with Indian digit grouping.
export const rs = (v) => `₹${Math.round(v).toLocaleString('en-IN')}`;

export function rsWords(v, t) {
  const a = Math.abs(v);
  const sign = v < 0 ? '−' : '';
  if (a >= 1e7) return `${sign}₹${(a / 1e7).toFixed(1)} ${t('unit.crore')}`;
  if (a >= 1e5) return `${sign}₹${(a / 1e5).toFixed(1)} ${t('unit.lakh')}`;
  return `${sign}${rs(a)}`;
}

export const n0 = (v) => Math.round(v).toLocaleString('en-IN');
export const n1 = (v) => Number(v).toLocaleString('en-IN', { maximumFractionDigits: 1, minimumFractionDigits: 1 });

/** Time of day drives the colour of the sky in the home picture. */
export function dayPhase(date = new Date()) {
  const h = date.getHours() + date.getMinutes() / 60;
  if (h >= 5 && h < 8) return { name: 'dawn', h };
  if (h >= 8 && h < 16.5) return { name: 'day', h };
  if (h >= 16.5 && h < 19.5) return { name: 'dusk', h };
  return { name: 'night', h };
}

export function greetingKey({ name }) {
  return { dawn: 'greet.morning', day: 'greet.day', dusk: 'greet.evening', night: 'greet.night' }[name];
}
