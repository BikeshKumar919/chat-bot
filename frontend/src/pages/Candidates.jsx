
import { useEffect, useState } from "react";
import api from "../services/api";
import { searchCandidates } from "../services/candidateService";
import { useNavigate } from "react-router-dom";

function Candidates() {
  const [jobs, setJobs] = useState([]);
  const [selectedJob, setSelectedJob] = useState("");
  const [candidates, setCandidates] = useState([]);
  const [totalCandidates, setTotalCandidates] = useState(0);

  const [loadingJobs, setLoadingJobs] = useState(true);
  const [searching, setSearching] = useState(false);
  const [error, setError] = useState("");
  const navigate = useNavigate();

  // Load available jobs when the page opens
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

  // Search candidates for the selected job
  const handleSearch = async () => {
    if (!selectedJob) {
      setError("Please select a job.");
      return;
    }

    setSearching(true);
    setError("");
    setCandidates([]);
    setTotalCandidates(0);

    try {
      const result = await searchCandidates(selectedJob);

      setCandidates(result.candidates || []);
      setTotalCandidates(result.total_candidates_found || 0);
    } catch (err) {
      console.error(err);
      setError("Unable to search candidates. Please try again.");
    } finally {
      setSearching(false);
    }
  };

  const ScoreBar = ({ label, score }) => (
    <div className="mb-3">
      <div className="d-flex justify-content-between mb-1">
        <small>{label}</small>
        <small className="fw-semibold">
          {score == null ? "N/A" : `${Number(score).toFixed(2)}%`}
        </small>
      </div>

      <div className="progress" style={{ height: "8px" }}>
        <div
          className="progress-bar"
          role="progressbar"
          style={{
            width: `${Math.min(100, Math.max(0, Number(score) || 0))}%`,
          }}
        />
      </div>
    </div>
  );

  return (
    <div className="container-fluid">
      <h2 className="mb-2">Candidates</h2>

      <p className="text-muted">
        Search and rank candidates based on job requirements.
      </p>

      {/* Job selection */}
      <div className="card shadow-sm mb-4">
        <div className="card-body">
          <label className="form-label fw-semibold">
            Select Job
          </label>

          <div className="d-flex gap-2">
            <select
              className="form-select"
              value={selectedJob}
              onChange={(e) => setSelectedJob(e.target.value)}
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

            <button
              className="btn btn-primary"
              onClick={handleSearch}
              disabled={!selectedJob || searching || loadingJobs}
            >
              {searching ? "Searching..." : "Search"}
            </button>
          </div>
        </div>
      </div>

      {/* Error message */}
      {error && (
        <div className="alert alert-danger">
          {error}
        </div>
      )}

      {/* Search results */}
      {totalCandidates > 0 && (
        <div className="mb-3">
          <h5>
            Search Results
            <span className="badge bg-primary ms-2">
              {totalCandidates}
            </span>
          </h5>
        </div>
      )}

      {candidates.map((candidate) => (
        <div
          className="card shadow-sm mb-4"
          key={candidate.candidate_id}
        >
          <div className="card-body">

            {/* Candidate header */}
            <div className="d-flex justify-content-between align-items-start flex-wrap gap-3">
              <div>
                <h5 className="mb-1">
                  {candidate.candidate_name ||
                    `Candidate #${candidate.candidate_id}`}
                </h5>

                <div className="text-muted small">
                  {candidate.email || "Email unavailable"}
                  {" | "}
                  {candidate.phone || "Phone unavailable"}
                </div>

                <div className="mt-2">
                  <span className="badge bg-dark me-2">
                    Rank #{candidate.rank}
                  </span>

                  <span className="badge bg-secondary">
                    {candidate.experience_years ?? "N/A"} years experience
                  </span>
                </div>
              </div>

              <div className="text-end">
                <h3 className="text-primary mb-0">
                  {candidate.final_score == null
                    ? "N/A"
                    : `${Number(candidate.final_score).toFixed(2)}%`}
                </h3>

                <small className="text-muted d-block mb-3">
                  Final Match Score
                </small>

                <button
                  className="btn btn-outline-primary btn-sm"
                  onClick={() =>
                    navigate(`/candidates/${candidate.candidate_id}`)
                  }
                >
                  <i className="bi bi-person-lines-fill me-2"></i>
                  View Profile
                </button>
              </div>
            </div>

            <hr />

            {/* Score breakdown */}
            <h6 className="mb-3">Score Breakdown</h6>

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

            <ScoreBar
              label="Preferred Skills Score"
              score={candidate.preferred_skill_score}
            />

            <ScoreBar
              label="Experience Score"
              score={candidate.experience_score}
            />

            <hr />

            {/* Skills */}
            <h6>Extracted Skills</h6>

            <div className="mb-3">
              {(candidate.skills || []).map((skill) => (
                <span
                  key={skill}
                  className="badge bg-light text-dark border me-2 mb-2"
                >
                  {skill}
                </span>
              ))}
            </div>

            {/* Matched required skills */}
            <h6>Matched Required Skills</h6>

            <div className="mb-3">
              {(candidate.matched_required_skills || []).length > 0 ? (
                candidate.matched_required_skills.map((skill) => (
                  <span
                    key={skill}
                    className="badge bg-success me-2 mb-2"
                  >
                    {skill}
                  </span>
                ))
              ) : (
                <small className="text-muted">None found</small>
              )}
            </div>

            {/* Missing required skills */}
            <h6>Missing Required Skills</h6>

            <div className="mb-3">
              {(candidate.missing_required_skills || []).length > 0 ? (
                candidate.missing_required_skills.map((skill) => (
                  <span
                    key={skill}
                    className="badge bg-danger me-2 mb-2"
                  >
                    {skill}
                  </span>
                ))
              ) : (
                <small className="text-success">
                  No missing required skills
                </small>
              )}
            </div>

            {/* Resume evidence */}
            <details className="mt-3">
              <summary className="fw-semibold">
                View Resume Evidence (
                {candidate.matching_chunks?.length || 0} chunks)
              </summary>

              <div className="mt-3">
                {(candidate.matching_chunks || []).map((chunk, index) => (
                  <div
                    className="border rounded p-3 mb-3"
                    key={`${candidate.candidate_id}-${chunk.chunk_index}-${index}`}
                  >
                    <div className="d-flex justify-content-between mb-2">
                      <strong>Chunk {chunk.chunk_index}</strong>
                      <span className="badge bg-info text-dark">
                        Similarity:{" "}
                        {(Number(chunk.similarity) * 100).toFixed(2)}%
                      </span>
                    </div>

                    <p className="small mb-0" style={{ whiteSpace: "pre-wrap" }}>
                      {chunk.chunk_text}
                    </p>
                  </div>
                ))}
              </div>
            </details>

          </div>
        </div>
      ))}

      {/* Empty state */}
      {!searching && totalCandidates === 0 && selectedJob && !error && (
        <div className="alert alert-info">
          No candidates found for this job.
        </div>
      )}
    </div>
  );
}

export default Candidates;
