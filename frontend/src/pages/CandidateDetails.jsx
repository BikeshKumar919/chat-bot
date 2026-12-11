
import { useEffect, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import {
  getApplicationById,
  getApplicationResumeUrl,
  updateApplicationDecision,
  evaluateApplication
} from "../services/candidateService";

function CandidateDetails() {
  const { applicationId } = useParams();
  const navigate = useNavigate();

  const [downloadError, setDownloadError] = useState("");

  const downloadResume = async () => {
    setDownloadError("");
    try {
      const { download_url } = await getApplicationResumeUrl(applicationId);
      window.location.assign(download_url);
    } catch {
      setDownloadError("The resume file is unavailable.");
    }
  };

  const [candidate, setCandidate] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [reviewStatus, setReviewStatus] = useState("PENDING");
  const [recruiterNotes, setRecruiterNotes] = useState("");
  const [savingDecision, setSavingDecision] = useState(false);
  const [decisionMessage, setDecisionMessage] = useState("");
  const [decisionError, setDecisionError] = useState("");
  const [evaluation, setEvaluation] = useState(null);
  const [evaluating, setEvaluating] = useState(false);
  const [evaluationError, setEvaluationError] = useState("");

  useEffect(() => {
    const fetchApplication = async () => {
      setLoading(true);
      setError("");

      try {
        const data = await getApplicationById(applicationId);

        setCandidate(data);
        setReviewStatus(data.review_status || "PENDING");
        setRecruiterNotes(data.recruiter_notes || "");
      } catch (err) {
        console.error(err);
        setError(
          err.response?.data?.detail || "Unable to load application."
        );
      } finally {
        setLoading(false);
      }
    };

    fetchApplication();
  }, [applicationId]);


  const handleSaveDecision = async () => {
    setSavingDecision(true);
    setDecisionMessage("");
    setDecisionError("");

    try {
      const result = await updateApplicationDecision(
        applicationId,
        {
          review_status: reviewStatus,
          recruiter_notes: recruiterNotes
        }
      );

      setCandidate((previous) => ({
        ...previous,
        review_status: result.review_status,
        recruiter_notes: result.recruiter_notes,
        reviewed_at: result.reviewed_at
      }));

      setDecisionMessage("Recruiter decision saved successfully.");
    } catch (err) {
      console.error(err);

      setDecisionError(
        err.response?.data?.detail ||
        "Unable to save recruiter decision."
      );
    } finally {
      setSavingDecision(false);
    }
  };

  const handleEvaluateCandidate = async () => {
    setEvaluating(true);
    setEvaluationError("");

    try {
      const result = await evaluateApplication(applicationId);

      setEvaluation(result.evaluation);

    } catch (err) {
      console.error(err);

      setEvaluationError(
        err.response?.data?.detail ||
        "Unable to generate candidate evaluation."
      );

    } finally {
      setEvaluating(false);
    }
  };

  if (loading) {
    return (
      <div className="candidate-profile-loading">
        <div className="spinner-border text-primary" />
        <p>Loading candidate profile...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="alert alert-danger">
        {error}
        <button
          className="btn btn-outline-danger btn-sm ms-3"
          onClick={() => navigate(-1)}
        >
          Go Back
        </button>
      </div>
    );
  }

  if (!candidate) return null;

  const skills = candidate.skills || [];
  const education = candidate.education || [];
  const projects = candidate.projects || [];

  return (
    <div className="container-fluid candidate-details-page">

      {/* Back navigation */}
      <button
        className="btn btn-outline-secondary candidate-back-button mb-4"
        onClick={() => navigate(-1)}
      >
        <i className="bi bi-arrow-left me-2"></i>
        Back to Candidates
      </button>
      {/* Recruiter Decision */}
      <div className="candidate-detail-card mb-4">
        <div className="candidate-detail-heading">
          <div className="detail-heading-icon blue">
            <i className="bi bi-clipboard-check"></i>
          </div>

          <div>
            <h5>Recruiter Decision</h5>
            <p>Review the candidate and record your decision.</p>
          </div>

          <span className={`badge ${reviewStatus === "SHORTLISTED"
            ? "bg-success"
            : reviewStatus === "REJECTED"
              ? "bg-danger"
              : reviewStatus === "ON_HOLD"
                ? "bg-warning text-dark"
                : "bg-secondary"
            }`}>
            {reviewStatus.replace("_", " ")}
          </span>
        </div>

        <hr />

        <div className="mb-3">
          <label className="form-label fw-semibold">
            Review Status
          </label>

          <select
            className="form-select"
            value={reviewStatus}
            onChange={(e) => setReviewStatus(e.target.value)}
          >
            <option value="PENDING">Pending</option>
            <option value="SHORTLISTED">Shortlisted</option>
            <option value="REJECTED">Rejected</option>
            <option value="ON_HOLD">On Hold</option>
          </select>
        </div>

        <div className="mb-3">
          <label className="form-label fw-semibold">
            Recruiter Notes
          </label>

          <textarea
            className="form-control"
            rows="4"
            maxLength="2000"
            placeholder="Add interview feedback, strengths, concerns, or other observations..."
            value={recruiterNotes}
            onChange={(e) => setRecruiterNotes(e.target.value)}
          />

          <small className="text-muted">
            {recruiterNotes.length}/2000 characters
          </small>
        </div>

        {decisionMessage && (
          <div className="alert alert-success">
            {decisionMessage}
          </div>
        )}

        {decisionError && (
          <div className="alert alert-danger">
            {decisionError}
          </div>
        )}

        <button
          className="btn btn-primary"
          onClick={handleSaveDecision}
          disabled={savingDecision}
        >
          {savingDecision ? (
            <>
              <span className="spinner-border spinner-border-sm me-2"></span>
              Saving...
            </>
          ) : (
            <>
              <i className="bi bi-save me-2"></i>
              Save Decision
            </>
          )}
        </button>

        {candidate.reviewed_at && (
          <p className="text-muted mt-3 mb-0">
            Last reviewed:{" "}
            {new Date(candidate.reviewed_at).toLocaleString()}
          </p>
        )}
      </div>
      {/* AI Candidate Evaluation */}
      <div className="candidate-detail-card mb-4">

        <div className="candidate-detail-heading">

          <div className="detail-heading-icon purple">
            <i className="bi bi-robot"></i>
          </div>

          <div>
            <h5>AI Candidate Evaluation</h5>
            <p>
              Generate an evidence-based evaluation against this job.
            </p>
          </div>

        </div>

        <hr />

        <div className="d-flex align-items-center justify-content-between flex-wrap gap-3">

          <div>
            <strong>Job ID: {candidate.job_id}</strong>
            <p className="text-muted mb-0">
              AI-powered resume analysis using Groq.
            </p>
          </div>

          <button
            className="btn btn-primary"
            onClick={handleEvaluateCandidate}
            disabled={evaluating}
          >
            {evaluating ? (
              <>
                <span className="spinner-border spinner-border-sm me-2"></span>
                Evaluating Resume...
              </>
            ) : (
              <>
                <i className="bi bi-stars me-2"></i>
                {evaluation ? "Regenerate Evaluation" : "Generate AI Evaluation"}
              </>
            )}
          </button>

        </div>

        {evaluationError && (
          <div className="alert alert-danger mt-3 mb-0">
            {evaluationError}
          </div>
        )}

      </div>
      {/* AI Evaluation Results */}
      {evaluation && (
        <div className="candidate-detail-card mb-4">

          <div className="candidate-detail-heading">
            <div className="detail-heading-icon purple">
              <i className="bi bi-stars"></i>
            </div>

            <div>
              <h5>Evaluation Results</h5>
              <p>AI-generated analysis based on resume evidence.</p>
            </div>

            <span className="badge bg-info text-dark">
              AI Generated
            </span>
          </div>

          <hr />

          {/* Assessment Summary */}
          <div className="mb-4">
            <h6 className="fw-bold">Assessment Summary</h6>
            <p className="text-muted mb-0">
              {evaluation.assessment_summary}
            </p>
          </div>

          {/* Relevant Experience */}
          <div className="mb-4">
            <h6 className="fw-bold">
              <i className="bi bi-briefcase me-2 text-primary"></i>
              Relevant Experience
            </h6>

            {evaluation.relevant_experience.length > 0 ? (
              evaluation.relevant_experience.map((item, index) => (
                <div className="border rounded p-3 mb-2" key={index}>

                  <div className="d-flex justify-content-between flex-wrap gap-2">
                    <strong>{item.point}</strong>

                    <span className="badge bg-success">
                      {item.evidence_status}
                    </span>
                  </div>

                  {item.evidence_quote && (
                    <blockquote className="border-start border-3 ps-3 mt-2 mb-1 text-muted">
                      "{item.evidence_quote}"
                    </blockquote>
                  )}

                  {item.chunk_index !== null && (
                    <small className="text-muted">
                      Resume chunk: {item.chunk_index}
                    </small>
                  )}

                </div>
              ))
            ) : (
              <p className="text-muted">No relevant experience established.</p>
            )}
          </div>

          {/* Strengths */}
          <div className="mb-4">
            <h6 className="fw-bold">
              <i className="bi bi-trophy me-2 text-success"></i>
              Strengths
            </h6>

            {evaluation.strengths.length > 0 ? (
              evaluation.strengths.map((item, index) => (
                <div className="border rounded p-3 mb-2" key={index}>
                  <strong>{item.point}</strong>

                  {item.evidence_quote && (
                    <blockquote className="border-start border-3 ps-3 mt-2 mb-1 text-muted">
                      "{item.evidence_quote}"
                    </blockquote>
                  )}
                </div>
              ))
            ) : (
              <p className="text-muted">
                No additional distinct strengths established by the available evidence.
              </p>
            )}
          </div>

          {/* Potential Gaps */}
          <div className="mb-4">
            <h6 className="fw-bold">
              <i className="bi bi-exclamation-circle me-2 text-warning"></i>
              Potential Gaps
            </h6>

            {evaluation.potential_gaps.length > 0 ? (
              evaluation.potential_gaps.map((item, index) => (
                <div className="border rounded p-3 mb-2" key={index}>

                  <div className="d-flex justify-content-between flex-wrap gap-2">
                    <strong>{item.point}</strong>

                    <span className={`badge ${item.evidence_status === "NOT_FOUND"
                        ? "bg-secondary"
                        : "bg-warning text-dark"
                      }`}>
                      {item.evidence_status}
                    </span>
                  </div>

                  {item.evidence_quote && (
                    <blockquote className="border-start border-3 ps-3 mt-2 mb-1 text-muted">
                      "{item.evidence_quote}"
                    </blockquote>
                  )}

                </div>
              ))
            ) : (
              <p className="text-muted">No potential gaps identified.</p>
            )}
          </div>

          {/* Interview Questions */}
          <div className="mb-4">
            <h6 className="fw-bold">
              <i className="bi bi-question-circle me-2 text-primary"></i>
              Suggested Interview Questions
            </h6>

            <ol className="ps-3">
              {evaluation.interview_questions.map((question, index) => (
                <li className="mb-2" key={index}>
                  {question}
                </li>
              ))}
            </ol>
          </div>

          {/* Evaluation Limitations */}
          <div className="alert alert-warning mb-0">
            <h6 className="fw-bold">
              <i className="bi bi-info-circle me-2"></i>
              Evaluation Limitations
            </h6>

            {evaluation.evaluation_limitations.length > 0 ? (
              <ul className="mb-0">
                {evaluation.evaluation_limitations.map((limitation, index) => (
                  <li key={index}>{limitation}</li>
                ))}
              </ul>
            ) : (
              <p className="mb-0">No limitations reported.</p>
            )}
          </div>

        </div>
      )}
      {/* Profile header */}
      <div className="candidate-profile-banner mb-4">
        <div className="candidate-profile-main">
          <div className="candidate-profile-avatar">
            <i className="bi bi-person-fill"></i>
          </div>

          <div className="candidate-profile-identity">
            <span className="candidate-profile-label">
              CANDIDATE PROFILE
            </span>

            <h2>
              {candidate.candidate_name ||
                `Candidate #${candidate.candidate_id}`}
            </h2>

            <p className="candidate-filename">
              <i className="bi bi-file-earmark-pdf me-2"></i>
              {candidate.resume_filename || "Resume filename unavailable"}
            </p>

            {candidate.s3_key && (
              <button type="button" className="btn btn-sm btn-outline-primary me-2" onClick={downloadResume}>
                Download resume
              </button>
            )}
            {downloadError && <p role="alert">{downloadError}</p>}
            <span className="candidate-id-badge">
              Application ID: {candidate.application_id} | Candidate ID: {candidate.candidate_id} | Status: {candidate.processing_status}
            </span>
          </div>
        </div>

        <div className="candidate-job-badge">
          <i className="bi bi-briefcase me-2"></i>
          {candidate.job_id}
        </div>
      </div>

      {/* Contact information */}
      <div className="candidate-contact-grid mb-4">
        <div className="candidate-contact-item">
          <div className="contact-icon blue">
            <i className="bi bi-envelope"></i>
          </div>

          <div>
            <small>Email Address</small>
            <p>{candidate.email || "Not available"}</p>
          </div>
        </div>

        <div className="candidate-contact-item">
          <div className="contact-icon green">
            <i className="bi bi-telephone"></i>
          </div>

          <div>
            <small>Phone Number</small>
            <p>{candidate.phone || "Not available"}</p>
          </div>
        </div>

        <div className="candidate-contact-item">
          <div className="contact-icon purple">
            <i className="bi bi-calendar-check"></i>
          </div>

          <div>
            <small>Resume Uploaded</small>
            <p>
              {candidate.uploaded_at
                ? new Date(candidate.uploaded_at).toLocaleDateString()
                : "Not available"}
            </p>
          </div>
        </div>
      </div>

      {/* Overview statistics */}
      <div className="row g-3 mb-4">
        <div className="col-md-4">
          <div className="candidate-overview-card">
            <div className="overview-icon blue">
              <i className="bi bi-briefcase"></i>
            </div>

            <div>
              <small>Total Experience</small>
              <h3>
                {candidate.experience_years ?? "N/A"}
                {candidate.experience_years != null ? " Years" : ""}
              </h3>
            </div>
          </div>
        </div>

        <div className="col-md-4">
          <div className="candidate-overview-card">
            <div className="overview-icon green">
              <i className="bi bi-stars"></i>
            </div>

            <div>
              <small>Total Skills</small>
              <h3>{skills.length}</h3>
            </div>
          </div>
        </div>

        <div className="col-md-4">
          <div className="candidate-overview-card">
            <div className="overview-icon purple">
              <i className="bi bi-kanban"></i>
            </div>

            <div>
              <small>Total Projects</small>
              <h3>{projects.length}</h3>
            </div>
          </div>
        </div>
      </div>

      {/* Skills */}
      <div className="candidate-detail-card mb-4">
        <div className="candidate-detail-heading">
          <div className="detail-heading-icon blue">
            <i className="bi bi-stars"></i>
          </div>

          <div>
            <h5>Technical Skills</h5>
            <p>Skills extracted from the candidate's resume.</p>
          </div>

          <span className="detail-count">{skills.length}</span>
        </div>

        <hr />

        {skills.length > 0 ? (
          <div className="candidate-detail-skills">
            {skills.map((skill) => (
              <span className="candidate-detail-skill" key={skill}>
                {skill}
              </span>
            ))}
          </div>
        ) : (
          <p className="text-muted mb-0">No skills available.</p>
        )}
      </div>

      {/* Education */}
      <div className="candidate-detail-card mb-4">
        <div className="candidate-detail-heading">
          <div className="detail-heading-icon green">
            <i className="bi bi-mortarboard"></i>
          </div>

          <div>
            <h5>Education</h5>
            <p>Academic qualifications and institutions.</p>
          </div>

          <span className="detail-count">{education.length}</span>
        </div>

        <hr />

        {education.length > 0 ? (
          <div className="candidate-timeline">
            {education.map((item, index) => (
              <div className="candidate-timeline-item" key={index}>
                <div className="timeline-dot"></div>

                <div>
                  <h6>{item.degree || "Degree not available"}</h6>

                  <p>{item.institution || "Institution not available"}</p>

                  <small>
                    Graduation: {item.graduation_year || "Not available"}
                  </small>
                </div>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-muted mb-0">
            No education information available.
          </p>
        )}
      </div>

      {/* Projects */}
      <div className="candidate-detail-card mb-4">
        <div className="candidate-detail-heading">
          <div className="detail-heading-icon purple">
            <i className="bi bi-kanban"></i>
          </div>

          <div>
            <h5>Projects</h5>
            <p>Projects and experience mentioned in the resume.</p>
          </div>

          <span className="detail-count">{projects.length}</span>
        </div>

        <hr />

        {projects.length > 0 ? (
          <div className="row g-3">
            {projects.map((project, index) => (
              <div className="col-md-6" key={index}>
                <div className="candidate-project-card">
                  <div className="d-flex align-items-center gap-2 mb-2">
                    <i className="bi bi-folder2-open text-primary fs-5"></i>

                    <h6 className="mb-0">
                      {project.name || `Project ${index + 1}`}
                    </h6>
                  </div>

                  <p>{project.description}</p>
                </div>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-muted mb-0">
            No project information available.
          </p>
        )}
      </div>

      {/* Resume information */}
      <div className="candidate-detail-card mb-4">
        <div className="candidate-detail-heading">
          <div className="detail-heading-icon orange">
            <i className="bi bi-file-earmark-text"></i>
          </div>

          <div>
            <h5>Resume Information</h5>
            <p>Uploaded document details.</p>
          </div>
        </div>

        <hr />

        <div className="row g-3">
          <div className="col-md-6">
            <small className="text-muted">Resume Filename</small>
            <p className="fw-semibold mb-0">
              {candidate.resume_filename || "Not available"}
            </p>
          </div>

          <div className="col-md-6">
            <small className="text-muted">Upload Date</small>
            <p className="fw-semibold mb-0">
              {candidate.uploaded_at
                ? new Date(candidate.uploaded_at).toLocaleString()
                : "Not available"}
            </p>
          </div>

          <div className="col-md-6">
            <small className="text-muted">Associated Job</small>
            <p className="fw-semibold mb-0">
              {candidate.job_title ? `${candidate.job_title} (${candidate.job_id})` : candidate.job_id}
            </p>
          </div>

          <div className="col-md-6">
            <small className="text-muted">Application / Candidate ID</small>
            <p className="fw-semibold mb-0">
              App #{candidate.application_id} / Candidate #{candidate.candidate_id}
            </p>
          </div>
        </div>
      </div>

    </div>
  );
}

export default CandidateDetails;
