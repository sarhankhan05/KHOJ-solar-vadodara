// Fails when a language is missing text, has extra text, or lost a {placeholder}.
// Also fails when the code asks for a key that English does not define.
// Run with: npm run check:i18n
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const root = fileURLToPath(new URL('../src/app/', import.meta.url));
const load = async (n) => (await import(pathToFileURL(join(root, 'i18n', `${n}.js`)).href)).default;
const [en, hi, gu] = await Promise.all([load('en'), load('hi'), load('gu')]);

const holes = (s) => (s.match(/\{\w+\}/g) || []).sort().join(',');
let bad = 0;
const fail = (m) => { bad += 1; console.error('✗', m); };

for (const [name, d] of [['hi', hi], ['gu', gu]]) {
  for (const k of Object.keys(en)) {
    if (!(k in d)) fail(`${name}: missing "${k}"`);
    else if (holes(d[k]) !== holes(en[k])) fail(`${name}: placeholders differ in "${k}" (${holes(en[k])} vs ${holes(d[k])})`);
    else if (!d[k].trim()) fail(`${name}: empty "${k}"`);
  }
  for (const k of Object.keys(d)) if (!(k in en)) fail(`${name}: extra "${k}"`);
}

// Every literal t('key') in the code must exist; dynamic keys are listed explicitly.
const files = [];
(function walk(dir) {
  for (const f of readdirSync(dir)) {
    const p = join(dir, f);
    if (statSync(p).isDirectory()) walk(p);
    else if (/\.(jsx?|mjs)$/.test(f) && !p.includes(`${join('app', 'i18n')}`)) files.push(p);
  }
})(root);
const used = new Set();
for (const f of files) {
  const src = readFileSync(f, 'utf8');
  for (const m of src.matchAll(/\bt\('([A-Za-z0-9_.]+)'/g)) used.add(m[1]);
}
for (const k of used) if (!(k in en) && !['a', 'key'].includes(k)) fail(`code uses unknown key "${k}"`);
const dynamic = {
  'nav.': ['home', 'money', 'panels', 'tips', 'me'],
  'me.size.': ['0', '1', '2'],
  'onb.usage.': ['1', '2', '3', '4', '1.sub', '2.sub', '3.sub', '4.sub'],
  'onb.roof.': ['1', '2', '3', '4'],
  'onb.goal.': ['60', '85', '100', '60.sub', '85.sub', '100.sub'],
  'tips.': ['high', 'medium', 'info'],
  'factor.': ['roof_fit', 'budget', 'shading', 'albedo_mounting', 'temperature', 'degradation', 'target_offset'],
  'shade.': ['None', 'Low', 'Moderate', 'High'],
  'roof.': ['concrete', 'terracotta', 'mosaic', 'white', 'metal'],
  'app.': ['washing_machine', 'dishwasher', 'water_heater', 'ac_precool', 'ev_charging', 'water_pump', 'ev_two_wheeler'],
  'sg.presence.': ['mostly', 'sometimes', 'rarely'],
  'sg.view.': ['plan', 'day', 'year', 'money', 'file'],
};
for (const [p, ks] of Object.entries(dynamic)) for (const k of ks) if (!(p + k in en)) fail(`missing dynamic key "${p}${k}"`);
const { ADVICE_SLUGS } = await import(pathToFileURL(join(root, 'i18n', 'tips.js')).href);
for (const slug of Object.values(ADVICE_SLUGS)) for (const s of ['t', 'b']) if (!(`advice.${slug}.${s}` in en)) fail(`missing advice.${slug}.${s}`);

if (bad) { console.error(`\n${bad} problem(s)`); process.exit(1); }
console.log(`i18n OK: ${Object.keys(en).length} strings in en/hi/gu`);
