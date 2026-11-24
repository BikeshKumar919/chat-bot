
import { useEffect, useState } from "react";
import api from "../services/api";

function Dashboard() {
  const [stats, setStats] = useState({
    total_jobs: 0,
    total_candidates: 0,
    total_resumes: 0,
    recent_uploads: 0,
  });

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const fetchStats = async () => {
      try {
        const response = await api.get("/dashboard/stats");
        setStats(response.data);
      } catch (err) {
        console.error("Dashboard API error:", err);
        setError("Unable to load dashboard statistics.");
      } finally {
        setLoading(false);
      }
    };

    fetchStats();
  }, []);

  const statCards = [
    {
      title: "Total Jobs",
      value: stats.total_jobs,
      icon: "bi-briefcase",
      color: "primary",
    },
    {
      title: "Total Candidates",
      value: stats.total_candidates,
      icon: "bi-people",
      color: "success",
    },
    {
      title: "Total Resumes",
      value: stats.total_resumes,
      icon: "bi-file-earmark-person",
      color: "warning",
    },
    {
      title: "Recent Uploads",
      value: stats.recent_uploads,
      icon: "bi-cloud-upload",
      color: "info",
    },
  ];

  if (loading) {
    return <p>Loading dashboard...</p>;
  }

  return (
    <div className="container-fluid">
      <div className="mb-4">
        <h3 className="fw-bold">Dashboard Overview</h3>
        <p className="text-muted">
          Manage job openings and screen candidates using AI.
        </p>
      </div>

      {error && (
        <div className="alert alert-danger">{error}</div>
      )}

      {/* Statistics cards */}
      <div className="row g-4 mb-4">
        {statCards.map((card) => (
          <div className="col-sm-6 col-xl-3" key={card.title}>
            <div className="card dashboard-stat-card h-100">
              <div className="card-body d-flex justify-content-between align-items-center">
                <div>
                  <p className="dashboard-stat-label mb-2">
                    {card.title}
                  </p>

                  <h2 className="dashboard-stat-value mb-0">
                    {card.value}
                  </h2>
                </div>

                <div className={`dashboard-stat-icon icon-${card.color}`}>
                  <i className={`bi ${card.icon}`}></i>
                </div>
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Welcome section */}
      <div className="card border-0 shadow-sm">
        <div className="card-body p-4">
          <h5 className="fw-bold mb-3">
            Welcome to AI Resume Screening
          </h5>

          <p className="text-muted mb-3">
            Your recruitment workspace brings job management,
            resume processing and AI-assisted candidate ranking
            together in one place.
          </p>

          <div className="row g-3">
            <div className="col-md-4">
              <div className="border rounded-3 p-3 h-100">
                <i className="bi bi-briefcase fs-4 text-primary"></i>
                <h6 className="mt-2">Manage Jobs</h6>
                <p className="text-muted small mb-0">
                  Create and manage job openings and requirements.
                </p>
              </div>
            </div>

            <div className="col-md-4">
              <div className="border rounded-3 p-3 h-100">
                <i className="bi bi-cloud-upload fs-4 text-success"></i>
                <h6 className="mt-2">Upload Resumes</h6>
                <p className="text-muted small mb-0">
                  Upload candidate resumes for a selected job.
                </p>
              </div>
            </div>

            <div className="col-md-4">
              <div className="border rounded-3 p-3 h-100">
                <i className="bi bi-bar-chart fs-4 text-warning"></i>
                <h6 className="mt-2">Rank Candidates</h6>
                <p className="text-muted small mb-0">
                  Compare candidates using skills and semantic matching.
                </p>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

export default Dashboard;
