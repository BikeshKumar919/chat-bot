import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { fetchPublicJobs } from "../services/publicApi";

function JobsListPage() {
  const navigate = useNavigate();
  const [jobs, setJobs] = useState([]);
  const [searchTerm, setSearchTerm] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const loadJobs = async () => {
      try {
        const data = await fetchPublicJobs();
        setJobs(data.jobs || []);
      } catch (err) {
        console.error("Failed to fetch public jobs:", err);
        setError("Unable to load open positions right now. Please try again later.");
      } finally {
        setLoading(false);
      }
    };

    loadJobs();
  }, []);

  const filteredJobs = jobs.filter((job) => {
    const q = searchTerm.trim().toLowerCase();
    if (!q) return true;
    const inTitle = (job.title || "").toLowerCase().includes(q);
    const inDesc = (job.description || "").toLowerCase().includes(q);
    const inSkills = (job.required_skills || []).some((s) =>
      s.toLowerCase().includes(q)
    );
    return inTitle || inDesc || inSkills;
  });

  return (
    <div>
      <div className="portal-hero mb-4">
        <div className="row align-items-center g-3">
          <div className="col-lg-8">
            <span className="badge bg-primary-subtle text-primary mb-2">
              WE ARE HIRING
            </span>
            <h1 className="h3 fw-bold mb-2">Explore Open Roles</h1>
            <p className="text-muted mb-0">
              Browse available job openings, review requirements, and submit your
              application directly — no account required.
            </p>
          </div>
          <div className="col-lg-4">
            <div className="input-group">
              <span className="input-group-text bg-white">
                <i className="bi bi-search"></i>
              </span>
              <input
                type="search"
                className="form-control"
                placeholder="Search by title or skill..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
              />
            </div>
          </div>
        </div>
      </div>

      {error && <div className="alert alert-danger">{error}</div>}

      {loading ? (
        <div className="text-center py-5">
          <div className="spinner-border text-primary" role="status" />
          <p className="text-muted mt-3">Loading open positions...</p>
        </div>
      ) : filteredJobs.length === 0 ? (
        <div className="card p-5 text-center border-0 shadow-sm">
          <i className="bi bi-briefcase display-5 text-muted mb-3"></i>
          <h5>No matching openings found</h5>
          <p className="text-muted mb-0">
            Try clearing your search filter or check back soon.
          </p>
        </div>
      ) : (
        <div className="row g-4">
          {filteredJobs.map((job) => (
            <div className="col-md-6 col-lg-4" key={job.job_id}>
              <div className="card job-card h-100 bg-white">
                <div className="card-body d-flex flex-column">
                  <div className="d-flex justify-content-between align-items-start gap-2 mb-2">
                    <h5 className="card-title fw-bold mb-0">{job.title}</h5>
                    <span className="badge bg-light text-secondary border">
                      {job.job_id}
                    </span>
                  </div>

                  <p className="text-muted small mb-3">
                    <i className="bi bi-clock-history me-1"></i>
                    Minimum Experience:{" "}
                    {job.minimum_experience != null
                      ? `${job.minimum_experience} years`
                      : "Not specified"}
                  </p>

                  <p className="card-text text-secondary flex-grow-1">
                    {(job.description || "").length > 160
                      ? `${job.description.slice(0, 160)}...`
                      : job.description}
                  </p>

                  {(job.required_skills || []).length > 0 && (
                    <div className="mb-3">
                      <small className="text-muted d-block mb-1 fw-semibold">
                        Required Skills
                      </small>
                      <div>
                        {job.required_skills.slice(0, 5).map((skill) => (
                          <span
                            className="skill-pill skill-pill-required"
                            key={skill}
                          >
                            {skill}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}

                  <button
                    className="btn btn-primary w-100 mt-auto"
                    onClick={() => navigate(`/jobs/${encodeURIComponent(job.job_id)}`)}
                  >
                    View Details & Apply
                    <i className="bi bi-arrow-right ms-2"></i>
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export default JobsListPage;
