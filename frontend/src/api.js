import { recordDiagnostic } from './DebugPanel.jsx';

let csrfToken = null;

async function refreshCsrf() {
  const response = await fetch('/api/v1/auth/csrf/', { credentials: 'same-origin' });
  if (!response.ok) throw new Error('CSRF tokenini olish muvaffaqiyatsiz tugadi.');
  const payload = await response.json();
  csrfToken = payload?.data?.csrf || null;
  if (!csrfToken) throw new Error('Server CSRF tokenini qaytarmadi.');
  return csrfToken;
}

export async function api(path, options = {}) {
  const method = (options.method || 'GET').toUpperCase();
  const headers = new Headers(options.headers || {});
  headers.set('Accept', 'application/json');

  let body = options.body;
  if (body && !(body instanceof FormData) && typeof body !== 'string') {
    headers.set('Content-Type', 'application/json');
    body = JSON.stringify(body);
  }

  if (!['GET', 'HEAD', 'OPTIONS'].includes(method)) {
    if (!csrfToken) await refreshCsrf();
    if (csrfToken) headers.set('X-CSRFToken', csrfToken);
  }

  let response = await fetch(path, {
    ...options,
    method,
    headers,
    body,
    credentials: 'same-origin',
  }).catch(error => {
    recordDiagnostic('Network', error.message || 'Request failed');
    throw error;
  });

  const responseType = response.headers.get('Content-Type') || '';
  const csrfRejected = response.status === 403 && !responseType.toLowerCase().includes('application/json');
  if (csrfRejected && !['GET', 'HEAD', 'OPTIONS'].includes(method)) {
    // Retry only Django's non-JSON CSRF rejection page, not normal JSON 403
    // permission errors. This avoids an unnecessary second write request.
    await refreshCsrf();
    headers.set('X-CSRFToken', csrfToken);
    response = await fetch(path, { ...options, method, headers, body, credentials: 'same-origin' });
  }

  const payload = await response.json().catch(() => ({ ok: false, message: 'Serverdan noto‘g‘ri javob olindi.' }));
  if (!response.ok || payload.ok === false) {
    const error = new Error(payload.message || `So‘rov bajarilmadi (${response.status}).`);
    error.status = response.status;
    error.details = payload.errors || null;
    error.requestId = response.headers.get('X-Request-ID') || null;
    recordDiagnostic('API ' + response.status, error.message, error.requestId || '');
    throw error;
  }
  // Django rotates the CSRF token after successful authentication.
  if (method === 'POST' && (path.endsWith('/auth/login/') || path.endsWith('/auth/register/'))) {
    await refreshCsrf();
  }
  return payload.data;
}

export async function initializeSession() {
  await refreshCsrf();
  return api('/api/v1/auth/me/');
}

export async function downloadReport(kind) {
  const response = await fetch(`/api/v1/reports/export/?kind=${encodeURIComponent(kind)}`, {
    method: 'GET',
    credentials: 'same-origin',
    headers: { Accept: 'text/csv' },
  });
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    const error = new Error(payload.message || 'Hisobotni yuklab bo‘lmadi.');
    error.status = response.status;
    error.requestId = response.headers.get('X-Request-ID') || null;
    throw error;
  }
  const blob = await response.blob();
  const disposition = response.headers.get('Content-Disposition') || '';
  const match = disposition.match(/filename="?([^";]+)"?/i);
  return {
    blob,
    filename: match?.[1] || `edutrack-${kind}.csv`,
  };
}

export async function downloadPdfReport(kind) {
  const response = await fetch(`/api/v1/reports/pdf/?kind=${encodeURIComponent(kind)}`, {
    method: 'GET', credentials: 'same-origin', headers: { Accept: 'application/pdf' },
  });
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    const error = new Error(payload.message || 'PDF hisobotni yuklab bo‘lmadi.');
    error.status = response.status;
    error.requestId = response.headers.get('X-Request-ID') || null;
    throw error;
  }
  const blob = await response.blob();
  const disposition = response.headers.get('Content-Disposition') || '';
  const match = disposition.match(/filename="?([^";]+)"?/i);
  return { blob, filename: match?.[1] || `edutrack-${kind}.pdf` };
}
