
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import api from "../services/api";
import { searchCandidates } from "../services/candidateService";

function Candidates() {
  const [jobs, setJobs] = useState([]);
  const [selectedJob, setSelectedJob] = useState("");
  const [candidates, setCandidates] = useState([]);
  const [totalCandidates, setTotalCandidates] = useState(0);

  const [loadingJobs, setLoadingJobs] = useState(true);
  const [searching, setSearching] = useState(false);
  const [hasSearched, setHasSearched] = useState(false);
  const [error, setError] = useState("");
  const [topK, setTopK] = useState("5");

  const navigate = useNavigate();

  useEffect(() => {
    const fetchJobs = async () => {
      try {
        const response = await api.get("/jobs");
        setJobs(response.data.jobs || []);
      } catch (err) {
        console.error(err);
        setError("Unable to load jobs.");
      } finally {
        setLoadingJobs(false);
      }
    };

    fetchJobs();
  }, []);

  const handleSearch = async () => {
    if (!selectedJob) {
      setError("Please select a job.");
      return;
    }

    setSearching(true);
    setError("");
    setCandidates([]);
    setTotalCandidates(0);
    setHasSearched(false);

    try {
      const result = await searchCandidates(selectedJob);

      setCandidates(result.candidates || []);
      setTotalCandidates(result.total_candidates_found || 0);
      setHasSearched(true);
    } catch (err) {
      console.error(err);
      setError("Unable to search candidates. Please try again.");
    } finally {
      setSearching(false);
    }
  };

  const handleJobChange = (value) => {
    setSelectedJob(value);
    setCandidates([]);
    setTotalCandidates(0);
    setHasSearched(false);
    setError("");
  };
  const displayedCandidates =
    topK === "all"
      ? candidates
      : candidates.slice(0, Number(topK));

  const ScoreBar = ({ label, score }) => {
    const numericScore =
      score == null ? null : Number(score);

    const validScore =
      numericScore !== null && Number.isFinite(numericScore);

    const percentage = validScore
      ? Math.min(100, Math.max(0, numericScore))
      : 0;

    return (
      <div className="candidate-score-item">
        <div className="d-flex justify-content-between mb-2">
          <span>{label}</span>
          <strong>
            {validScore ? `${numericScore.toFixed(2)}%` : "N/A"}
          </strong>
        </div>

        <div className="progress candidate-progress">
          <div
            className="progress-bar"
            role="progressbar"
            style={{ width: `${percentage}%` }}
            aria-valuenow={percentage}
            aria-valuemin="0"
            aria-valuemax="100"
          />
        </div>
      </div>
    );
  };

  const getScoreClass = (score) => {
    if (score == null || !Number.isFinite(Number(score))) {
      return "score-neutral";
    }

    if (Number(score) >= 75) return "score-high";
    if (Number(score) >= 50) return "score-medium";

    return "score-low";
  };
  const getReviewStatusBadge = (status) => {
    const styles = {
      PENDING: "bg-secondary",
      SHORTLISTED: "bg-success",
      REJECTED: "bg-danger",
      ON_HOLD: "bg-warning text-dark"
    };

    const normalizedStatus = status || "PENDING";

    return (
      <span className={`badge ${styles[normalizedStatus] || "bg-secondary"}`}>
        {normalizedStatus.replace("_", " ")}
      </span>
    );
  };
  return (
    <div className="container-fluid candidates-page">

      {/* Page header */}
      <div className="candidates-header mb-4">
        <div>
          <span className="candidates-eyebrow">
            RECRUITMENT MANAGEMENT
          </span>

          <h2 className="mt-2 mb-2">Candidate Screening</h2>

          <p className="text-muted mb-0">
            Discover and evaluate candidates based on job
            requirements, skills and experience.
          </p>
        </div>

        <div className="candidates-header-icon">
          <i className="bi bi-people"></i>
        </div>
      </div>

      {/* Job search */}
      <div className="card candidate-search-card mb-4">
        <div className="card-body">
          <div className="d-flex align-items-center gap-2 mb-3">
            <i className="bi bi-search text-primary fs-5"></i>
            <h5 className="mb-0">Find Candidates</h5>
          </div>

          <label className="form-label">
            Select Job Opening
          </label>


          <div className="candidate-search-controls">

            <select
              className="form-select"
              value={selectedJob}
              onChange={(e) => handleJobChange(e.target.value)}
              disabled={loadingJobs || searching}
            >
              <option value="">
                {loadingJobs ? "Loading jobs..." : "Choose a job"}
              </option>

              {jobs.map((job) => (
                <option key={job.job_id} value={job.job_id}>
                  {job.title} ({job.job_id})
                </option>
              ))}
            </select>

            <select
              className="form-select top-k-select"
              value={topK}
              onChange={(e) => setTopK(e.target.value)}
              disabled={searching}
            >
              <option value="5">Top 5</option>
              <option value="10">Top 10</option>
              <option value="20">Top 20</option>
              <option value="50">Top 50</option>
              <option value="all">All Candidates</option>
            </select>

            <button
              className="btn btn-primary candidate-search-button"
              onClick={handleSearch}
              disabled={!selectedJob || searching || loadingJobs}
            >
              {searching ? (
                <>
                  <span className="spinner-border spinner-border-sm me-2" />
                  Searching
                </>
              ) : (
                <>
                  <i className="bi bi-search me-2"></i>
                  Search Candidates
                </>
              )}
            </button>

          </div>


          <small className="text-muted d-block mt-2">
            Select a job to find candidates matching its requirements.
          </small>
        </div>
      </div>

      {/* Error */}
      {error && (
        <div className="alert alert-danger">
          <i className="bi bi-exclamation-circle me-2"></i>
          {error}
        </div>
      )}

      {/* Searching state */}
      {searching && (
        <div className="candidate-loading">
          <div className="spinner-border text-primary" />
          <h6 className="mt-3">Evaluating Candidates</h6>
          <p className="text-muted mb-0">
            Analyzing resume matches and qualification scores...
          </p>
        </div>
      )}

      {/* Search summary */}
      {!searching && hasSearched && candidates.length > 0 && (
        <div className="candidate-results-header mb-4">
          <div>
            <h5 className="mb-1">Search Results</h5>
            <p className="text-muted mb-0">
              Candidates ranked for the selected job.
            </p>
          </div>

          <div className="candidate-results-count">
            <strong>{totalCandidates}</strong>
            <span>Candidates found</span>
          </div>
        </div>
      )}

      {/* Candidate cards */}
      {!searching && displayedCandidates.map((candidate) => (
        <div
          className="candidate-result-card mb-4"
          key={candidate.application_id}
        >
          <div className="card-body">

            {/* Candidate information */}
            <div className="candidate-profile-header">
              <div className="candidate-identity">
                <div className="candidate-avatar">
                  <i className="bi bi-person"></i>
                </div>

                <div>
                  <h5>
                    {candidate.candidate_name ||
                      `Candidate #${candidate.candidate_id}`}
                  </h5>

                  <p>
                    <i className="bi bi-envelope me-1"></i>
                    {candidate.email || "Email unavailable"}
                  </p>

                  <p>
                    <i className="bi bi-telephone me-1"></i>
                    {candidate.phone || "Phone unavailable"}
                  </p>

                  <div className="d-flex flex-wrap gap-2 mt-2">
                    <span className="candidate-rank">
                      <i className="bi bi-trophy me-1"></i>
                      Rank #{candidate.rank}
                    </span>

                    <span className="candidate-experience">
                      <i className="bi bi-briefcase me-1"></i>
                      {candidate.experience_years ?? "N/A"} years
                      experience
                    </span>

                    {getReviewStatusBadge(candidate.review_status)}
                  </div>
                </div>
              </div>

              <div className="candidate-match">
                <div className={`candidate-match-score ${getScoreClass(candidate.final_score)}`}>
                  {candidate.final_score == null
                    ? "N/A"
                    : `${Number(candidate.final_score).toFixed(1)}%`}
                </div>

                <span>Final Match Score</span>

                <button
                  className="btn btn-outline-primary btn-sm mt-3"
                  onClick={() =>
                    navigate(`/applications/${candidate.application_id}`)
                  }
                >
                  <i className="bi bi-person-lines-fill me-2"></i>
                  View Application
                </button>
              </div>
            </div>

            <hr />

            {/* Score breakdown */}
            <div className="candidate-section">
              <h6>
                <i className="bi bi-bar-chart-line me-2"></i>
                Score Breakdown
              </h6>

              <div className="row g-3">
                <div className="col-md-6">
                  <ScoreBar
                    label="Qualification Score"
                    score={candidate.qualification_score}
                  />

                  <ScoreBar
                    label="Semantic Score"
                    score={candidate.semantic_score}
                  />

                  <ScoreBar
                    label="Required Skills Score"
                    score={candidate.required_skill_score}
                  />
                </div>

                <div className="col-md-6">
                  <ScoreBar
                    label="Preferred Skills Score"
                    score={candidate.preferred_skill_score}
                  />

                  <ScoreBar
                    label="Experience Score"
                    score={candidate.experience_score}
                  />
                </div>
              </div>
            </div>

            <hr />

            {/* Extracted skills */}
            <div className="candidate-section">
              <h6>
                <i className="bi bi-stars me-2"></i>
                Extracted Skills
              </h6>

              <div className="candidate-skills">
                {(candidate.skills || []).length > 0 ? (
                  candidate.skills.map((skill) => (
                    <span className="skill-tag" key={skill}>
                      {skill}
                    </span>
                  ))
                ) : (
                  <span className="text-muted small">
                    No skills extracted.
                  </span>
                )}
              </div>
            </div>

            {/* Matched and missing skills */}
            <div className="row g-3 mt-2">
              <div className="col-md-6">
                <div className="skill-comparison matched">
                  <h6>
                    <i className="bi bi-check-circle-fill me-2"></i>
                    Matched Required Skills
                  </h6>

                  <div className="candidate-skills">
                    {(candidate.matched_required_skills || []).length > 0 ? (
                      candidate.matched_required_skills.map((skill) => (
                        <span className="skill-tag" key={skill}>
                          {skill}
                        </span>
                      ))
                    ) : (
                      <small>No matching skills found.</small>
                    )}
                  </div>
                </div>
              </div>

              <div className="col-md-6">
                <div className="skill-comparison missing">
                  <h6>
                    <i className="bi bi-exclamation-circle-fill me-2"></i>
                    Missing Required Skills
                  </h6>

                  <div className="candidate-skills">
                    {(candidate.missing_required_skills || []).length > 0 ? (
                      candidate.missing_required_skills.map((skill) => (
                        <span className="skill-tag" key={skill}>
                          {skill}
                        </span>
                      ))
                    ) : (
                      <small>No missing required skills.</small>
                    )}
                  </div>
                </div>
              </div>
            </div>

            {/* Resume evidence */}
            <details className="candidate-evidence mt-4">
              <summary>
                <span>
                  <i className="bi bi-file-earmark-text me-2"></i>
                  Resume Evidence
                </span>

                <span className="evidence-count">
                  {candidate.matching_chunks?.length || 0} chunks
                </span>
              </summary>

              <div className="evidence-content">
                {(candidate.matching_chunks || []).map((chunk, index) => (
                  <div
                    className="evidence-chunk"
                    key={`${candidate.application_id}-${chunk.chunk_index}-${index}`}
                  >
                    <div className="d-flex justify-content-between flex-wrap gap-2 mb-2">
                      <strong>Chunk {chunk.chunk_index}</strong>

                      <span className="badge bg-info text-dark">
                        Similarity:{" "}
                        {(Number(chunk.similarity) * 100).toFixed(2)}%
                      </span>
                    </div>

                    <p>{chunk.chunk_text}</p>
                  </div>
                ))}

                {(!candidate.matching_chunks ||
                  candidate.matching_chunks.length === 0) && (
                    <p className="text-muted mb-0">
                      No resume evidence available.
                    </p>
                  )}
              </div>
            </details>

          </div>
        </div>
      ))}

      {/* No results */}
      {!searching && hasSearched && candidates.length === 0 && (
        <div className="candidate-empty-state">
          <i className="bi bi-search"></i>
          <h5>No Candidates Found</h5>
          <p>
            No matching candidates were found for this job.
            Try uploading resumes or selecting another job.
          </p>

          <button
            className="btn btn-primary"
            onClick={() => navigate("/upload-resumes")}
          >
            <i className="bi bi-cloud-upload me-2"></i>
            Upload Resumes
          </button>
        </div>
      )}

      {/* Initial state */}
      {!searching && hasSearched && candidates.length > 0 && (
        <div className="candidate-results-header mb-4">
          <div>
            <h5 className="mb-1">Search Results</h5>
            <p className="text-muted mb-0">
              Showing {displayedCandidates.length} of {totalCandidates} matching candidates.
            </p>
          </div>

          <div className="candidate-results-count">
            <strong>{displayedCandidates.length}</strong>
            <span>Displayed Candidates</span>
          </div>
        </div>
      )}

    </div>
  );
}

export default Candidates;
