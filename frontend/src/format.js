// Display formatting only. Indian digit grouping (8,37,237) for rupees.
const INDIAN = 'en-IN';

export const inr = (value) =>
  `Rs ${Math.round(value).toLocaleString(INDIAN)}`;

/** Compact rupees for chart axes: Rs 8.4 L, Rs 1.2 Cr. */
export const inrShort = (value) => {
  const abs = Math.abs(value);
  const sign = value < 0 ? '-' : '';
  if (abs >= 1e7) return `${sign}Rs ${(abs / 1e7).toFixed(1)} Cr`;
  if (abs >= 1e5) return `${sign}Rs ${(abs / 1e5).toFixed(1)} L`;
  if (abs >= 1e3) return `${sign}Rs ${(abs / 1e3).toFixed(0)}k`;
  return `${sign}Rs ${abs.toFixed(0)}`;
};

export const num = (value, digits = 0) =>
  Number(value).toLocaleString(INDIAN, {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });

export const pct = (fraction, digits = 0) =>
  `${(fraction * 100).toFixed(digits)}%`;

export const paybackText = (years) =>
  years === null || years === undefined ? 'never' : `${years.toFixed(1)} yr`;

// Roof area: the engine works in square metres; people often think in square feet.
const SQFT_PER_M2 = 10.7639;
export const m2ToSqft = (m2) => m2 * SQFT_PER_M2;
export const sqftToM2 = (sqft) => sqft / SQFT_PER_M2;
export const roundTo = (value, step) => Math.round(value / step) * step;
