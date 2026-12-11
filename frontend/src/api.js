// Thin client for the Python API (backend/api). No calculations happen here.
const BASE = import.meta.env.VITE_API_URL ?? '';

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

async function request(path, options) {
  let res;
  try {
    res = await fetch(BASE + path, options);
  } catch (err) {
    if (err.name === 'AbortError') throw err;
    throw new ApiError(
      'Cannot reach the calculation server. Start it with "uvicorn api.main:app --port 8000" in the backend folder.',
      0,
    );
  }
  if (!res.ok) {
    let message = res.statusText || 'Request failed';
    try {
      const body = await res.json();
      if (typeof body.detail === 'string') message = body.detail;
      else if (Array.isArray(body.detail)) {
        message = body.detail
          .map((d) => `${(d.loc || []).slice(1).join(' ')}: ${d.msg}`)
          .join('; ');
      }
    } catch {
      /* keep the status text */
    }
    throw new ApiError(message, res.status);
  }
  return res;
}

const json = (body, signal) => ({
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(body),
  signal,
});

export const getMeta = async () => (await request('/api/meta')).json();

export const calculate = async (body, signal) =>
  (await request('/api/calculate', json(body, signal))).json();

export const downloadReport = async (body) => {
  const res = await request('/api/report', json(body));
  return res.blob();
};

// Hour-by-hour load-shifting plan (optional extra; the rest of the app never needs it).
export const loadProfile = async (body, signal) =>
  (await request('/api/load-profile', json(body, signal))).json();

export const downloadLoadProfile = async (body) => {
  const res = await request('/api/load-profile.xlsx', json(body));
  return res.blob();
};

// Load-shifting guide: what to run when, from the user's own choices.
export const getShiftCatalog = async () => (await request('/api/shift/catalog')).json();

export const shiftGuide = async (body, signal) =>
  (await request('/api/shift/guide', json(body, signal))).json();

export const downloadShiftGuide = async (body) => {
  const res = await request('/api/shift/guide.xlsx', json(body));
  return res.blob();
};

export const billStatus = async () => (await request('/api/bill/status')).json();

/**
 * Phone cameras make 5-12 MB photos; the server accepts 10 MB and reads best
 * at about 2500 px wide. Shrink big pictures first (PDFs pass through).
 */
export async function shrinkPhoto(file, maxSide = 2800, quality = 0.9) {
  if (!file.type?.startsWith('image/') || typeof createImageBitmap !== 'function') return file;
  try {
    const bmp = await createImageBitmap(file, { imageOrientation: 'from-image' });
    const scale = Math.min(1, maxSide / Math.max(bmp.width, bmp.height));
    if (scale === 1 && file.size < 4 * 1024 * 1024 && /jpe?g|png/.test(file.type)) {
      bmp.close?.();
      return file;
    }
    const canvas = document.createElement('canvas');
    canvas.width = Math.round(bmp.width * scale);
    canvas.height = Math.round(bmp.height * scale);
    canvas.getContext('2d').drawImage(bmp, 0, 0, canvas.width, canvas.height);
    bmp.close?.();
    const blob = await new Promise((resolve) => canvas.toBlob(resolve, 'image/jpeg', quality));
    return blob ? new File([blob], 'bill.jpg', { type: 'image/jpeg' }) : file;
  } catch {
    return file; // HEIC or an odd format the browser cannot draw: send as is
  }
}

export const scanBill = async ({ file, text }) => {
  const form = new FormData();
  if (file) form.append('file', await shrinkPhoto(file));
  if (text && text.trim()) form.append('text', text);
  return (await request('/api/bill/scan', { method: 'POST', body: form })).json();
};
