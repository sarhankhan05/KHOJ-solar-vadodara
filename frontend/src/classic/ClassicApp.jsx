import { useCallback, useEffect, useMemo, useState } from 'react';
import { getMeta } from '../api';
import { useCalculation } from '../useCalculation';
import Answers from './components/Answers';
import MoneyTab from './components/MoneyTab';
import PanelTab from './components/PanelTab';
import ReportTab from './components/ReportTab';
import ShiftTab from './components/ShiftTab';
import Sidebar from './components/Sidebar';
import SizeTab from './components/SizeTab';
import Tabs from './components/Tabs';
import { Notice } from './components/ui';

const TABS = [
  { id: 'size', label: 'System size' },
  { id: 'money', label: 'Money & payback' },
  { id: 'panel', label: 'Panel choice' },
  { id: 'shift', label: 'Load shifting' },
  { id: 'report', label: 'Report' },
];

export default function App() {
  const [meta, setMeta] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    getMeta().then(setMeta).catch((err) => setError(err.message));
  }, []);

  return (
    <div className="page">
      <header className="masthead">
        <h1>Vadodara Solar Sizer</h1>
        <p className="lede">
          Find the right rooftop solar size for your home, what it will cost, and when it pays
          back.
        </p>
        <p className="caption">
          For residential MGVCL customers in Vadodara. Estimates only. Every number is explained
          and can be adjusted.
        </p>
        <ol className="steps">
          <li><strong>Describe your home</strong> Enter your monthly units, roof area and load.</li>
          <li><strong>Get your size</strong> See the exact kWp for your use, not a 3.3 kW default.</li>
          <li><strong>Check the money</strong> Payback, 25-year savings and how long panels last.</li>
        </ol>
      </header>

      {error && <Notice kind="error">{error}</Notice>}
      {!meta && !error && <p className="caption" role="status">Loading…</p>}
      {meta && <Sizer meta={meta} />}

      <footer className="disclaimer">
        Estimates only, not financial advice. A grid-tied inverter does not provide backup during
        outages unless a battery is installed.
      </footer>
    </div>
  );
}

function Sizer({ meta }) {
  const [form, setForm] = useState(meta.defaults);
  const [bill, setBill] = useState(null);
  const [tab, setTab] = useState('size');

  const set = useCallback((patch) => setForm((f) => ({ ...f, ...patch })), []);

  // A confirmed bill overrides the two fields it supplies, as in the original app.
  const request = useMemo(
    () => ({
      ...form,
      monthly_kwh: bill ? bill.monthly_kwh : form.monthly_kwh,
      load_kw: bill ? bill.load_kw : form.load_kw,
    }),
    [form, bill],
  );

  const { data, error, loading } = useCalculation(request);

  return (
    <div className="layout">
      <Sidebar
        meta={meta}
        form={form}
        set={set}
        bill={bill}
        onUseBill={setBill}
        onClearBill={() => setBill(null)}
      />

      <main className="main" aria-busy={loading}>
        <div className={`progress ${loading ? 'on' : ''}`} aria-hidden="true" />
        {error && (
          <Notice kind="error">
            {data ? `Showing the last good result. ${error}` : error}
          </Notice>
        )}
        {data && (
          <>
            <Answers data={data} />
            <Tabs tabs={TABS} active={tab} onChange={setTab}>
              {tab === 'size' && <SizeTab data={data} />}
              {tab === 'money' && <MoneyTab data={data} />}
              {tab === 'panel' && (
                <PanelTab
                  data={data}
                  meta={meta}
                  shading={form.shading}
                  onShading={(v) => set({ shading: v })}
                />
              )}
              {tab === 'shift' && <ShiftTab data={data} meta={meta} form={form} set={set} />}
              {tab === 'report' && <ReportTab data={data} request={request} />}
            </Tabs>
          </>
        )}
        {!data && !error && <p className="caption" role="status">Calculating…</p>}
      </main>
    </div>
  );
}
