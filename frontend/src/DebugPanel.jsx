import { useEffect, useState } from 'react';

const entries = [];
export function recordDiagnostic(kind, message, requestId = '') {
  if (!import.meta.env.DEV) return;
  entries.push({ time: new Date().toISOString(), kind, message: String(message).slice(0, 300), requestId });
  if (entries.length > 30) entries.shift();
  window.dispatchEvent(new Event('edutrack-diagnostic'));
}
export function DebugPanel() {
  const [open, setOpen] = useState(false);
  const [, refresh] = useState(0);
  useEffect(() => {
    if (!import.meta.env.DEV) return;
    const update = () => refresh(v => v + 1);
    const onError = e => recordDiagnostic('UI', e.message || 'Runtime error');
    const onRejection = e => recordDiagnostic('Promise', e.reason?.message || 'Unhandled rejection');
    window.addEventListener('edutrack-diagnostic', update);
    window.addEventListener('error', onError);
    window.addEventListener('unhandledrejection', onRejection);
    return () => {
      window.removeEventListener('edutrack-diagnostic', update);
      window.removeEventListener('error', onError);
      window.removeEventListener('unhandledrejection', onRejection);
    };
  }, []);
  if (!import.meta.env.DEV) return null;
  return <div className="debug-panel"><button type="button" onClick={() => setOpen(!open)}>Debug ({entries.length})</button>
    {open && <section aria-label="Development diagnostics">{entries.length ? [...entries].reverse().map((e, i) =>
      <p key={i}><strong>{e.kind}</strong> {e.time}<br/>{e.message} {e.requestId}</p>) : <p>No diagnostics recorded.</p>}
      <button type="button" onClick={() => { entries.length = 0; refresh(v => v + 1); }}>Clear</button>
    </section>}
  </div>;
}
