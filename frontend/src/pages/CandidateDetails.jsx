
import { useEffect, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { getCandidateById } from "../services/candidateService";

function CandidateDetails() {
  const { candidateId } = useParams();
  const navigate = useNavigate();

  const [candidate, setCandidate] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const fetchCandidate = async () => {
      try {
        const data = await getCandidateById(candidateId);
        setCandidate(data);
      } catch (err) {
        console.error(err);
        setError(
          err.response?.data?.detail || "Unable to load candidate."
        );
      } finally {
        setLoading(false);
      }
    };

    fetchCandidate();
  }, [candidateId]);

  if (loading) {
    return <p>Loading candidate profile...</p>;
  }

  if (error) {
    return (
      <div className="alert alert-danger">
        {error}
      </div>
    );
  }

  if (!candidate) return null;

  return (
    <div className="container-fluid">

      <button
        className="btn btn-outline-secondary mb-4"
        onClick={() => navigate(-1)}
      >
        <i className="bi bi-arrow-left me-2"></i>
        Back
      </button>

      {/* Candidate header */}
      <div className="card border-0 shadow-sm mb-4">
        <div className="card-body p-4">

          <div className="d-flex align-items-center gap-3">
            <div className="candidate-avatar">
              <i className="bi bi-person-fill"></i>
            </div>

            <div>
              <h3 className="fw-bold mb-1">
                {candidate.candidate_name ||
                  `Candidate #${candidate.candidate_id}`}
              </h3>

              <p className="text-muted mb-0">
                {candidate.resume_filename}
              </p>
            </div>
          </div>

          <hr />

          <div className="row g-3">
            <div className="col-md-4">
              <small className="text-muted">Email</small>
              <p className="fw-semibold mb-0">
                {candidate.email || "Not available"}
              </p>
            </div>

            <div className="col-md-4">
              <small className="text-muted">Phone</small>
              <p className="fw-semibold mb-0">
                {candidate.phone || "Not available"}
              </p>
            </div>

            <div className="col-md-4">
              <small className="text-muted">Job ID</small>
              <p className="fw-semibold mb-0">
                {candidate.job_id}
              </p>
            </div>
          </div>

        </div>
      </div>

      {/* Experience */}
      <div className="row g-3 mb-4">
        <div className="col-md-4">
          <div className="card border-0 shadow-sm h-100">
            <div className="card-body">
              <small className="text-muted">Experience</small>
              <h3 className="fw-bold text-primary mt-2">
                {candidate.experience_years ?? "N/A"}
                {candidate.experience_years != null ? " Years" : ""}
              </h3>
            </div>
          </div>
        </div>

        <div className="col-md-4">
          <div className="card border-0 shadow-sm h-100">
            <div className="card-body">
              <small className="text-muted">Total Skills</small>
              <h3 className="fw-bold mt-2">
                {candidate.skills?.length || 0}
              </h3>
            </div>
          </div>
        </div>

        <div className="col-md-4">
          <div className="card border-0 shadow-sm h-100">
            <div className="card-body">
              <small className="text-muted">Projects</small>
              <h3 className="fw-bold mt-2">
                {candidate.projects?.length || 0}
              </h3>
            </div>
          </div>
        </div>
      </div>

      {/* Skills */}
      <div className="card border-0 shadow-sm mb-4">
        <div className="card-body p-4">
          <h5 className="fw-bold mb-3">Skills</h5>

          {candidate.skills?.length > 0 ? (
            candidate.skills.map((skill) => (
              <span
                key={skill}
                className="badge bg-primary-subtle text-primary border me-2 mb-2 p-2"
              >
                {skill}
              </span>
            ))
          ) : (
            <p className="text-muted mb-0">No skills available.</p>
          )}
        </div>
      </div>

      {/* Education */}
      <div className="card border-0 shadow-sm mb-4">
        <div className="card-body p-4">
          <h5 className="fw-bold mb-3">Education</h5>

          {candidate.education?.length > 0 ? (
            candidate.education.map((education, index) => (
              <div key={index} className="border-bottom pb-3 mb-3">
                <h6>{education.degree || "Degree not available"}</h6>
                <p className="text-muted mb-1">
                  {education.institution || "Institution not available"}
                </p>
                <small className="text-muted">
                  Graduation: {education.graduation_year || "Not available"}
                </small>
              </div>
            ))
          ) : (
            <p className="text-muted mb-0">
              No education information available.
            </p>
          )}
        </div>
      </div>

      {/* Projects */}
      <div className="card border-0 shadow-sm mb-4">
        <div className="card-body p-4">
          <h5 className="fw-bold mb-3">Projects</h5>

          {candidate.projects?.length > 0 ? (
            candidate.projects.map((project, index) => (
              <div key={index} className="border-bottom pb-3 mb-3">
                <h6>{project.name || `Project ${index + 1}`}</h6>
                <p className="text-muted mb-0">
                  {project.description}
                </p>
              </div>
            ))
          ) : (
            <p className="text-muted mb-0">
              No project information available.
            </p>
          )}
        </div>
      </div>

      {/* Upload information */}
      <div className="card border-0 shadow-sm mb-4">
        <div className="card-body p-4">
          <h5 className="fw-bold mb-3">Resume Information</h5>

          <p className="mb-2">
            <strong>Filename:</strong> {candidate.resume_filename}
          </p>

          <p className="mb-0">
            <strong>Uploaded:</strong>{" "}
            {candidate.uploaded_at
              ? new Date(candidate.uploaded_at).toLocaleString()
              : "Not available"}
          </p>
        </div>
      </div>

    </div>
  );
}

export default CandidateDetails;
