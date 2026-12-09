import { useEffect, useState } from 'react';
import { calculate } from './api';

/**
 * Re-runs the calculation whenever the request body changes (debounced).
 * Keeps the previous result on screen while the next one loads, so the page
 * does not flash empty while a slider is dragged.
 */
export function useCalculation(body) {
  const [state, setState] = useState({ data: null, error: null, loading: true });
  const key = JSON.stringify(body);

  useEffect(() => {
    const controller = new AbortController();
    setState((s) => ({ ...s, loading: true }));
    const timer = setTimeout(async () => {
      try {
        const data = await calculate(body, controller.signal);
        setState({ data, error: null, loading: false });
      } catch (err) {
        if (err.name === 'AbortError') return;
        setState((s) => ({ ...s, error: err.message, loading: false }));
      }
    }, 180);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);

  return state;
}
