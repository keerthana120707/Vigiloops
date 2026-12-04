import React from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Activity,
  BarChart3,
  CheckSquare,
  ListChecks,
  LogOut,
  PlusCircle,
  ShieldAlert,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";

export default function Layout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate("/login");
  };

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-icon">V</div>
          <div>
            <div className="brand-title">Vigiloops</div>
            <div className="brand-sub">AI Incident Operations</div>
          </div>
        </div>

        <nav className="nav-list">
          <NavLink to="/" end className={({ isActive }) => `nav-item ${isActive ? "active" : ""}`}>
            <Activity size={18} />
            Dashboard
          </NavLink>
          <NavLink to="/submit" className={({ isActive }) => `nav-item ${isActive ? "active" : ""}`}>
            <PlusCircle size={18} />
            Report Incident
          </NavLink>
          <NavLink to="/incidents" className={({ isActive }) => `nav-item ${isActive ? "active" : ""}`}>
            <ListChecks size={18} />
            All Incidents
          </NavLink>
          <NavLink to="/approvals" className={({ isActive }) => `nav-item ${isActive ? "active" : ""}`}>
            <CheckSquare size={18} />
            Approvals & Runbooks
          </NavLink>
          <NavLink to="/analytics" className={({ isActive }) => `nav-item ${isActive ? "active" : ""}`}>
            <BarChart3 size={18} />
            Reports & Analytics
          </NavLink>
        </nav>

        <div className="sidebar-footer">
          <div className="user-chip">
            <div>
              <div style={{ fontSize: "0.86rem", fontWeight: 600 }}>{user?.full_name}</div>
              <div style={{ fontSize: "0.75rem", color: "#94a3b8", textTransform: "capitalize" }}>
                {user?.role} · {user?.department}
              </div>
            </div>
            <ShieldAlert size={16} color="#38bdf8" />
          </div>
          <button className="btn btn-ghost" onClick={handleLogout} style={{ width: "100%" }}>
            <LogOut size={16} />
            Sign Out
          </button>
        </div>
      </aside>

      <div className="main-area">
        <header className="topbar">
          <div style={{ fontSize: "0.92rem", color: "#94a3b8" }}>
            AI-Powered Incident Triage, Safe Remediation & Verification
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <NavLink to="/submit" className="btn btn-primary" style={{ padding: "7px 14px", fontSize: "0.83rem" }}>
              <PlusCircle size={15} />
              New Incident
            </NavLink>
          </div>
        </header>

        <main className="page-content">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
