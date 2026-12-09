// The original dense "detailed tables" view (English). Open with /?view=classic
import '@fontsource-variable/bricolage-grotesque';
import '@fontsource-variable/public-sans';
import React from 'react';
import { createRoot } from 'react-dom/client';
import ClassicApp from './ClassicApp.jsx';
import './styles.css';

export default function start(rootEl) {
  createRoot(rootEl).render(
    <React.StrictMode>
      <ClassicApp />
    </React.StrictMode>,
  );
}
