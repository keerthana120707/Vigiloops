import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { AlertCircle, Send, Sparkles } from "lucide-react";
import api from "../api/client";

export default function SubmitIncidentPage() {
  const navigate = useNavigate();
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [affectedSystem, setAffectedSystem] = useState("core-dns");
  const [environment, setEnvironment] = useState("production");
  const [errorLogs, setErrorLogs] = useState("");
  const [autoRemediate, setAutoRemediate] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const res = await api.post("/incidents", {
        title,
        description,
        affected_system: affectedSystem,
        environment,
        error_logs: errorLogs || null,
        auto_remediate_if_safe: autoRemediate,
      });
      navigate(`/incidents/${res.data.id}`);
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to submit incident.");
    } finally {
      setSubmitting(false);
    }
  };

  const applySample = (preset) => {
    if (preset === "dns") {
      setTitle("DNS resolution timeouts across EU microservices");
      setDescription("Services calling core-dns report intermittent NXDOMAIN and >300ms lookup latency.");
      setAffectedSystem("core-dns");
      setEnvironment("staging");
      setErrorLogs("WARN dns_resolver: lookup auth.internal timed out after 340ms");
    } else if (preset === "security") {
      setTitle("Suspicious brute force login spike on SSO gateway");
      setDescription("Over 4,000 failed login attempts detected from an external IP block in 5 minutes.");
      setAffectedSystem("auth-gateway");
      setEnvironment("production");
      setErrorLogs("ALERT brute force threshold exceeded from 198.51.100.0/24");
    } else if (preset === "db") {
      setTitle("PostgreSQL connection pool exhausted in billing");
      setDescription("Database queries timing out due to idle connections holding pool slots.");
      setAffectedSystem("postgres-primary");
      setEnvironment("production");
      setErrorLogs("FATAL: remaining connection slots are reserved; deadlock detected");
    }
  };

  return (
    <div style={{ maxWidth: 820 }}>
      <div style={{ marginBottom: 20 }}>
        <h1 style={{ fontSize: "1.55rem", fontWeight: 700 }}>Report IT Incident</h1>
        <p style={{ color: "#94a3b8", fontSize: "0.9rem" }}>
          Vigiloops analyzes your complaint with Gemini AI (or transparent rule fallback), detects duplicates, assigns P1–P4 priority, and recommends a runbook.
        </p>
      </div>

      <div className="card" style={{ marginBottom: 16 }}>
        <div style={{ fontSize: "0.82rem", color: "#94a3b8", marginBottom: 10 }}>
          Quick Sample Incidents:
        </div>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
          <button type="button" className="btn btn-ghost" onClick={() => applySample("dns")}>
            DNS Latency (Safe Runbook)
          </button>
          <button type="button" className="btn btn-ghost" onClick={() => applySample("db")}>
            DB Pool Exhaustion
          </button>
          <button type="button" className="btn btn-ghost" onClick={() => applySample("security")}>
            Brute Force Attack (Sensitive / P1)
          </button>
        </div>
      </div>

      <div className="card">
        {error && (
          <div className="alert alert-error" style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <AlertCircle size={16} />
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit}>
          <div className="form-group">
            <label className="form-label">Incident Title *</label>
            <input
              className="form-control"
              placeholder="e.g. Internal DNS lookups timing out across microservices"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              minLength={4}
              required
            />
          </div>

          <div className="equal-two-col">
            <div className="form-group">
              <label className="form-label">Affected System / Service</label>
              <select
                className="form-control"
                value={affectedSystem}
                onChange={(e) => setAffectedSystem(e.target.value)}
              >
                <option value="core-dns">core-dns (Network & DNS)</option>
                <option value="auth-gateway">auth-gateway (SSO / Auth)</option>
                <option value="postgres-primary">postgres-primary (Database)</option>
                <option value="billing-api">billing-api (Application / API)</option>
                <option value="edge-proxy">edge-proxy (Infrastructure)</option>
                <option value="workstation">workstation (Hardware / Endpoint)</option>
                <option value="general">general</option>
              </select>
            </div>

            <div className="form-group">
              <label className="form-label">Environment</label>
              <select
                className="form-control"
                value={environment}
                onChange={(e) => setEnvironment(e.target.value)}
              >
                <option value="production">production</option>
                <option value="staging">staging</option>
                <option value="development">development</option>
              </select>
            </div>
          </div>

          <div className="form-group">
            <label className="form-label">Detailed Complaint / Symptoms *</label>
            <textarea
              className="form-control"
              rows={4}
              placeholder="Describe what users or services are experiencing, when it started, and blast radius..."
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              minLength={10}
              required
            />
          </div>

          <div className="form-group">
            <label className="form-label">Error Logs / Stack Trace (optional)</label>
            <textarea
              className="form-control"
              rows={3}
              placeholder="Paste relevant error messages or alerts..."
              value={errorLogs}
              onChange={(e) => setErrorLogs(e.target.value)}
            />
          </div>

          <div
            style={{
              display: "flex",
              alignItems: "flex-start",
              gap: 10,
              padding: "12px 14px",
              borderRadius: 10,
              background: "rgba(56, 189, 248, 0.06)",
              border: "1px solid rgba(56, 189, 248, 0.2)",
              marginBottom: 18,
            }}
          >
            <input
              id="auto-rem"
              type="checkbox"
              checked={autoRemediate}
              onChange={(e) => setAutoRemediate(e.target.checked)}
              style={{ marginTop: 4 }}
            />
            <label htmlFor="auto-rem" style={{ fontSize: "0.86rem", color: "#cbd5e1", cursor: "pointer" }}>
              <strong>Auto-execute safe runbook if recommended:</strong> Sensitive actions still require approval, and tickets move to <code>verifying</code> (never resolved without verification).
            </label>
          </div>

          <button type="submit" className="btn btn-primary" disabled={submitting}>
            {submitting ? <Sparkles size={16} /> : <Send size={16} />}
            {submitting ? "Running AI Triage & Deduplication..." : "Submit & Triage Incident"}
          </button>
        </form>
      </div>
    </div>
  );
}
