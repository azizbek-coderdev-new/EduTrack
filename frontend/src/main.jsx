import React, { Component } from 'react';
import { createRoot } from 'react-dom/client';
import App from './App.jsx';
import { DebugPanel, recordDiagnostic } from './DebugPanel.jsx';
import './styles.css';
import { initializeAppearance } from './i18n.js';

initializeAppearance();

class AppErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false };
  }

  static getDerivedStateFromError() {
    return { hasError: true };
  }

  componentDidCatch(error) {
    // Keep diagnostics local; never render internal exception details to users.
    console.error('EduTrack UI render failed.', error);
    recordDiagnostic('Render', error.message);
  }

  render() {
    if (this.state.hasError) {
      return (
        <main className="error-boundary" role="alert">
          <div className="error-boundary-card">
            <strong>Bu sahifani ko‘rsatishda xatolik yuz berdi.</strong>
            <p>Ma’lumotlaringiz saqlangan bo‘lishi mumkin. Sahifani qayta yuklab ko‘ring.</p>
            <button className="button button-primary" onClick={() => window.location.reload()}>Qayta yuklash</button>
          </div>
        </main>
      );
    }
    return this.props.children;
  }
}

createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <AppErrorBoundary>
      <App />
      <DebugPanel />
    </AppErrorBoundary>
  </React.StrictMode>,
);
