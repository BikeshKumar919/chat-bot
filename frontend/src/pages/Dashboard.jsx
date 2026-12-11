
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import api from "../services/api";

function Dashboard() {
  const navigate = useNavigate();

  const [stats, setStats] = useState({
    total_jobs: 0,
    total_candidates: 0,
    total_applications: 0,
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
      color: "blue",
      description: "Available job openings",
    },
    {
      title: "Total Candidates",
      value: stats.total_candidates,
      icon: "bi-people",
      color: "green",
      description: "Candidates in your database",
    },
    {
      title: "Total Applications",
      value: stats.total_applications,
      icon: "bi-file-earmark-text",
      color: "blue",
      description: "Applications across all jobs",
    },
    {
      title: "Total Resumes",
      value: stats.total_resumes,
      icon: "bi-file-earmark-person",
      color: "orange",
      description: "Applications with an uploaded resume",
    },
    {
      title: "Recent Uploads",
      value: stats.recent_uploads,
      icon: "bi-cloud-upload",
      color: "purple",
      description: "Resume uploads in the last seven days",
    },
  ];

  const quickActions = [
    {
      title: "Create New Job",
      description: "Define a job and its required skills.",
      icon: "bi-plus-circle",
      color: "blue",
      button: "Create Job",
      action: () => navigate("/jobs"),
    },
    {
      title: "Upload Resumes",
      description: "Upload PDF or DOCX candidate resumes.",
      icon: "bi-cloud-arrow-up",
      color: "green",
      button: "Upload Resumes",
      action: () => navigate("/upload-resumes"),
    },
    {
      title: "Find Candidates",
      description: "Search and rank candidates for a job.",
      icon: "bi-person-search",
      color: "purple",
      button: "View Candidates",
      action: () => navigate("/candidates"),
    },
  ];

  if (loading) {
    return (
      <div className="dashboard-loading">
        <div className="spinner-border text-primary" role="status" />
        <p className="mt-3 text-muted">Loading dashboard...</p>
      </div>
    );
  }

  return (
    <div className="container-fluid dashboard-page">

      {/* Welcome header */}
      <div className="dashboard-welcome mb-4">
        <div>
          <span className="dashboard-eyebrow">
            RECRUITER WORKSPACE
          </span>

          <h2 className="mt-2 mb-2">
            Dashboard Overview
          </h2>

          <p className="text-muted mb-0">
            Manage your hiring process, process resumes and
            discover the right candidates with AI assistance.
          </p>
        </div>

        <div className="dashboard-header-icon">
          <i className="bi bi-robot"></i>
        </div>
      </div>

      {error && (
        <div className="alert alert-danger">
          {error}
        </div>
      )}

      {/* Statistics */}
      <div className="row g-4 mb-4">
        {statCards.map((card) => (
          <div
            className="col-sm-6 col-xl-3"
            key={card.title}
          >
            <div className="dashboard-stat-card h-100">
              <div className="d-flex justify-content-between align-items-start">
                <div>
                  <p className="dashboard-stat-label mb-2">
                    {card.title}
                  </p>

                  <h2 className="dashboard-stat-value mb-1">
                    {card.value}
                  </h2>

                  <p className="dashboard-stat-description mb-0">
                    {card.description}
                  </p>
                </div>

                <div className={`dashboard-stat-icon ${card.color}`}>
                  <i className={`bi ${card.icon}`}></i>
                </div>
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Quick actions */}
      <div className="dashboard-section-heading mb-3">
        <div>
          <h4>Quick Actions</h4>
          <p>Get started with your recruitment activities.</p>
        </div>
      </div>

      <div className="row g-4 mb-4">
        {quickActions.map((action) => (
          <div className="col-md-6 col-xl-4" key={action.title}>
            <div className="dashboard-action-card h-100">
              <div className={`dashboard-action-icon ${action.color}`}>
                <i className={`bi ${action.icon}`}></i>
              </div>

              <h5>{action.title}</h5>

              <p>{action.description}</p>

              <button
                className="btn btn-outline-primary mt-auto"
                onClick={action.action}
              >
                {action.button}
                <i className="bi bi-arrow-right ms-2"></i>
              </button>
            </div>
          </div>
        ))}
      </div>

      {/* Recruitment workflow */}
      <div className="dashboard-workflow">
        <div className="dashboard-section-heading mb-4">
          <div>
            <h4>How AI Resume Screening Works</h4>
            <p>Your recruitment process in three simple steps.</p>
          </div>
        </div>

        <div className="row g-4">
          <div className="col-md-4">
            <div className="workflow-step">
              <div className="workflow-number">01</div>
              <i className="bi bi-briefcase workflow-icon"></i>

              <h5>Create a Job</h5>

              <p>
                Define the job description, required skills,
                preferred skills and experience.
              </p>
            </div>
          </div>

          <div className="col-md-4">
            <div className="workflow-step">
              <div className="workflow-number">02</div>
              <i className="bi bi-file-earmark-arrow-up workflow-icon"></i>

              <h5>Upload Resumes</h5>

              <p>
                Upload candidate resumes. The system extracts
                information and generates semantic embeddings.
              </p>
            </div>
          </div>

          <div className="col-md-4">
            <div className="workflow-step">
              <div className="workflow-number">03</div>
              <i className="bi bi-bar-chart-line workflow-icon"></i>

              <h5>Rank Candidates</h5>

              <p>
                Search candidates using semantic matching,
                skills and experience-based qualification scores.
              </p>
            </div>
          </div>
        </div>
      </div>

    </div>
  );
}

export default Dashboard;
