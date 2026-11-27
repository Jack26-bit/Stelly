import React from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import Caregiver from "./pages/Caregiver";
import Patient from "./pages/Patient";
import TestLab from "./pages/TestLab";

class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { error: null };
  }

  static getDerivedStateFromError(error) {
    return { error };
  }

  render() {
    if (this.state.error) {
      return (
        <main className="patient-main" style={{ padding: "2rem" }}>
          <section className="panel" role="alert">
            <h2>Something went wrong</h2>
            <p className="panel-intro" style={{ marginTop: "0.5rem" }}>
              {String(this.state.error.message || this.state.error)}
            </p>
            <div className="form-actions">
              <button
                type="button"
                className="button"
                onClick={() => window.location.reload()}
              >
                Reload
              </button>
            </div>
          </section>
        </main>
      );
    }
    return this.props.children;
  }
}

export default function App() {
  return (
    <ErrorBoundary>
      <Routes>
        <Route path="/" element={<Patient />} />
        <Route path="/caregiver" element={<Caregiver />} />
        <Route path="/test" element={<TestLab />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </ErrorBoundary>
  );
}
