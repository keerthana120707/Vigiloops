import React, { useEffect, useState } from "react";
import { Download } from "lucide-react";
import api from "../api/client";

export default function AnalyticsPage() {
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .get("/analytics/summary")
      .then((res) => setSummary(res.data))
      .finally(() => setLoading(false));
  }, []);

  const downloadReport = async (format) => {
    const res = await api.get(`/analytics/export?format=${format}`, { responseType: "blob" });
    const url = window.URL.createObjectURL(new Blob([res.data]));
    const link = document.createElement("a");
    link.href = url;
    link.setAttribute("download", `vigiloops_incident_report.${format}`);
    document.body.appendChild(link);
    link.click();
    link.remove();
  };

  if (loading || !summary) {
    return <div className="card">Loading analytics...</div>;
  }

  const total = Math.max(1, summary.total_incidents);
  const priorityColors = {
    P1: "#ef4444",
    P2: "#f97316",
    P3: "#f59e0b",
    P4: "#64748b",
  };

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 20 }}>
        <div>
          <h1 style={{ fontSize: "1.55rem", fontWeight: 700 }}>Reports & Analytics</h1>
          <p style={{ color: "#94a3b8", fontSize: "0.9rem" }}>
            Incident breakdown by priority, category, AI triage coverage, and downloadable audit reports
          </p>
        </div>
        <div style={{ display: "flex", gap: 10 }}>
          <button className="btn btn-ghost" onClick={() => downloadReport("csv")}>
            <Download size={15} />
            Export CSV
          </button>
          <button className="btn btn-primary" onClick={() => downloadReport("json")}>
            <Download size={15} />
            Export JSON
          </button>
        </div>
      </div>

      <div className="equal-two-col" style={{ marginBottom: 20 }}>
        <div className="card">
          <div className="card-header">
            <div className="card-title">Incidents by Priority (P1–P4)</div>
          </div>
          {Object.entries(summary.by_priority).map(([prio, count]) => (
            <div key={prio} className="bar-row">
              <div className="bar-meta">
                <span>{prio}</span>
                <span>
                  {count} ({Math.round((count / total) * 100)}%)
                </span>
              </div>
              <div className="bar-track">
                <div
                  className="bar-fill"
                  style={{
                    width: `${(count / total) * 100}%`,
                    background: priorityColors[prio] || "#38bdf8",
                  }}
                />
              </div>
            </div>
          ))}
        </div>

        <div className="card">
          <div className="card-header">
            <div className="card-title">Incidents by Category</div>
          </div>
          {Object.entries(summary.by_category).map(([cat, count]) => (
            <div key={cat} className="bar-row">
              <div className="bar-meta">
                <span>{cat}</span>
                <span>{count}</span>
              </div>
              <div className="bar-track">
                <div
                  className="bar-fill"
                  style={{
                    width: `${(count / total) * 100}%`,
                    background: "linear-gradient(90deg, #38bdf8, #6366f1)",
                  }}
                />
              </div>
            </div>
          ))}
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <div className="card-title">Status & Triage Engine Metrics</div>
        </div>
        <div className="stats-grid" style={{ marginBottom: 0 }}>
          {Object.entries(summary.by_status).map(([st, count]) => (
            <div key={st} className="stat-card">
              <div className="stat-label" style={{ textTransform: "capitalize" }}>
                {st.replace("_", " ")}
              </div>
              <div className="stat-value">{count}</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
