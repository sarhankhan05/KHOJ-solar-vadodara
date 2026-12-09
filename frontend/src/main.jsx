// Picks which UI to start. The SolarScope app is the default; the original dense
// tables view is kept at /?view=classic. Each view loads only its own CSS.
const root = document.getElementById('root');
const classic = new URLSearchParams(window.location.search).get('view') === 'classic';

(classic ? import('./classic/entry.jsx') : import('./app/entry.jsx')).then((m) => m.default(root));
