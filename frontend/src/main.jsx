import React, { Component } from 'react';
import { createRoot } from 'react-dom/client';
import App from './App.jsx';
import './styles.css';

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
    </AppErrorBoundary>
  </React.StrictMode>,
);
