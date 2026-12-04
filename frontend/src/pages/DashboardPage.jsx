import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Cpu,
  Flame,
  RefreshCw,
  ShieldCheck,
} from "lucide-react";
import api from "../api/client";
import { AiEngineBadge, PriorityBadge, StatusBadge } from "../components/Badges";

export default function DashboardPage() {
  const [summary, setSummary] = useState(null);
  const [incidents, setIncidents] = useState([]);
  const [services, setServices] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadData = async () => {
    setLoading(true);
    setError("");
    try {
      const [sumRes, incRes, svcRes] = await Promise.all([
        api.get("/analytics/summary"),
        api.get("/incidents"),
        api.get("/runbooks/services"),
      ]);
      setSummary(sumRes.data);
      setIncidents(incRes.data.slice(0, 6));
      setServices(svcRes.data);
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to load dashboard data.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  if (loading && !summary) {
    return <div className="card">Loading Vigiloops telemetry...</div>;
  }

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 20 }}>
        <div>
          <h1 style={{ fontSize: "1.55rem", fontWeight: 700 }}>Operations Command Center</h1>
          <p style={{ color: "#94a3b8", fontSize: "0.9rem" }}>
            Real-time incident intake, Gemini AI triage status, and verified resolution health
          </p>
        </div>
        <button className="btn btn-ghost" onClick={loadData}>
          <RefreshCw size={15} />
          Refresh
        </button>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      {summary && !summary.ai_configured && (
        <div className="alert alert-warning">
          <strong>Gemini AI Key Not Configured:</strong> Set <code>GEMINI_API_KEY</code> in{" "}
          <code>backend/.env</code> to enable live Gemini triage. Until then, Vigiloops honestly uses the deterministic rule-based fallback classifier.
        </div>
      )}

      {summary && (
        <div className="stats-grid">
          <div className="stat-card">
            <div className="stat-label">
              Total Incidents <Flame size={16} color="#38bdf8" />
            </div>
            <div className="stat-value">{summary.total_incidents}</div>
            <div className="stat-sub">
              {summary.open_incidents + summary.in_progress_incidents} active · {summary.duplicate_incidents} duplicates
            </div>
          </div>

          <div className="stat-card">
            <div className="stat-label">
              Verified & Resolved <CheckCircle2 size={16} color="#10b981" />
            </div>
            <div className="stat-value" style={{ color: "#34d399" }}>
              {summary.resolved_incidents}
            </div>
            <div className="stat-sub">
              {summary.resolution_rate_pct}% resolution rate · {summary.verifying_incidents} verifying
            </div>
          </div>

          <div className="stat-card">
            <div className="stat-label">
              Escalated / Approvals <AlertTriangle size={16} color="#ef4444" />
            </div>
            <div className="stat-value" style={{ color: "#f87171" }}>
              {summary.escalated_incidents}
            </div>
            <div className="stat-sub">
              {summary.awaiting_approval_incidents} awaiting approval · {summary.escalation_rate_pct}% escalation
            </div>
          </div>

          <div className="stat-card">
            <div className="stat-label">
              Mean Time to Resolve <Clock size={16} color="#a5b4fc" />
            </div>
            <div className="stat-value">
              {summary.avg_resolution_minutes !== null ? `${summary.avg_resolution_minutes}m` : "—"}
            </div>
            <div className="stat-sub">
              AI: {summary.gemini_triaged_count} Gemini · {summary.fallback_triaged_count} Fallback
            </div>
          </div>
        </div>
      )}

      <div className="two-col" style={{ marginBottom: 22 }}>
        <div className="card">
          <div className="card-header">
            <div className="card-title">Recent Incidents</div>
            <Link to="/incidents" style={{ fontSize: "0.84rem", color: "#38bdf8" }}>
              View all →
            </Link>
          </div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Ticket</th>
                  <th>Title</th>
                  <th>Priority</th>
                  <th>Status</th>
                  <th>Engine</th>
                </tr>
              </thead>
              <tbody>
                {incidents.map((inc) => (
                  <tr key={inc.id}>
                    <td>
                      <Link to={`/incidents/${inc.id}`} style={{ color: "#38bdf8", fontWeight: 600 }}>
                        {inc.ticket_key}
                      </Link>
                    </td>
                    <td>
                      <Link to={`/incidents/${inc.id}`} style={{ fontWeight: 500 }}>
                        {inc.title}
                      </Link>
                      <div style={{ fontSize: "0.76rem", color: "#64748b" }}>
                        {inc.category} · {inc.affected_system}
                      </div>
                    </td>
                    <td>
                      <PriorityBadge priority={inc.priority} />
                    </td>
                    <td>
                      <StatusBadge status={inc.status} />
                    </td>
                    <td>
                      <AiEngineBadge aiStatus={inc.ai_status} triageEngine={inc.triage_engine} />
                    </td>
                  </tr>
                ))}
                {incidents.length === 0 && (
                  <tr>
                    <td colSpan={5} style={{ textAlign: "center", color: "#64748b" }}>
                      No incidents recorded yet.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>

        <div className="card">
          <div className="card-header">
            <div className="card-title" style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <Cpu size={17} color="#38bdf8" />
              Managed Service Health
            </div>
            <ShieldCheck size={16} color="#10b981" />
          </div>
          <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            {services.map((svc) => (
              <div
                key={svc.id}
                style={{
                  padding: "10px 12px",
                  borderRadius: 10,
                  background: "rgba(255,255,255,0.03)",
                  border: "1px solid var(--border)",
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                }}
              >
                <div>
                  <div style={{ fontWeight: 600, fontSize: "0.88rem" }}>{svc.display_name}</div>
                  <div style={{ fontSize: "0.76rem", color: "#64748b" }}>
                    {svc.latency_ms}ms · {svc.error_rate}% err · {svc.active_connections} conns
                  </div>
                </div>
                <span
                  className={`badge ${
                    svc.status === "healthy"
                      ? "badge-resolved"
                      : svc.status === "degraded"
                      ? "badge-awaiting_approval"
                      : "badge-escalated"
                  }`}
                >
                  {svc.status}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {summary && (
        <div className="card">
          <div className="card-header">
            <div className="card-title">Live Action Audit Timeline</div>
          </div>
          <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            {summary.recent_timeline.map((ev) => (
              <div
                key={ev.id}
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  gap: 12,
                  padding: "10px 12px",
                  borderRadius: 9,
                  background: "rgba(255,255,255,0.02)",
                  borderLeft: "3px solid #38bdf8",
                }}
              >
                <div>
                  <span style={{ fontWeight: 600, color: "#38bdf8", marginRight: 8 }}>
                    {ev.ticket_key}
                  </span>
                  <span style={{ fontSize: "0.86rem" }}>{ev.message}</span>
                  <div style={{ fontSize: "0.75rem", color: "#64748b", marginTop: 2 }}>
                    Actor: {ev.actor_name} · Type: {ev.action_type}
                  </div>
                </div>
                <div style={{ fontSize: "0.75rem", color: "#64748b", whiteSpace: "nowrap" }}>
                  {new Date(ev.created_at).toLocaleString()}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
