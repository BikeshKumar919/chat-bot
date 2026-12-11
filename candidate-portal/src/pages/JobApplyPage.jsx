import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import {
  confirmPublicUpload,
  createPublicApplication,
  fetchPublicJobById,
  requestUploadUrl,
  uploadFileToPresignedUrl,
} from "../services/publicApi";

const MAX_FILE_SIZE = 5 * 1024 * 1024;
const ALLOWED_EXTENSIONS = ["pdf", "docx"];

function JobApplyPage() {
  const { jobId } = useParams();
  const navigate = useNavigate();

  const [job, setJob] = useState(null);
  const [loadingJob, setLoadingJob] = useState(true);
  const [loadError, setLoadError] = useState("");

  const [candidateName, setCandidateName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [selectedFile, setSelectedFile] = useState(null);

  const [submitting, setSubmitting] = useState(false);
  const [stepMessage, setStepMessage] = useState("");
  const [submitError, setSubmitError] = useState("");
  const [confirmation, setConfirmation] = useState(null);

  // Retain application session if upload/confirm fails so candidate can retry upload
  const [pendingUploadSession, setPendingUploadSession] = useState(null);

  useEffect(() => {
    const loadJob = async () => {
      setLoadingJob(true);
      setLoadError("");
      try {
        const data = await fetchPublicJobById(jobId);
        setJob(data);
      } catch (err) {
        console.error("Failed to fetch job details:", err);
        setLoadError(
          err.response?.data?.detail || "Unable to load this job opening."
        );
      } finally {
        setLoadingJob(false);
      }
    };

    loadJob();
  }, [jobId]);

  const handleFileChange = (event) => {
    const file = event.target.files?.[0] || null;
    setSubmitError("");

    if (!file) {
      setSelectedFile(null);
      return;
    }

    const extension = (file.name.split(".").pop() || "").toLowerCase();
    if (!ALLOWED_EXTENSIONS.includes(extension)) {
      setSubmitError("Only PDF and DOCX resume files are supported.");
      setSelectedFile(null);
      event.target.value = "";
      return;
    }

    if (file.size <= 0) {
      setSubmitError("The selected file is empty.");
      setSelectedFile(null);
      event.target.value = "";
      return;
    }

    if (file.size > MAX_FILE_SIZE) {
      setSubmitError("Resume file size must not exceed 5 MB.");
      setSelectedFile(null);
      event.target.value = "";
      return;
    }

    setSelectedFile(file);
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setSubmitError("");

    if (!selectedFile) {
      setSubmitError("Please attach your resume (PDF or DOCX).");
      return;
    }

    setSubmitting(true);

    try {
      const normalizedEmail = email.trim().toLowerCase();
      let session = pendingUploadSession;

      // Step 1: Create application if we don't already have a pending one for this email
      if (!session || session.jobId !== job.job_id || session.email !== normalizedEmail) {
        setStepMessage("Creating your application...");
        const appData = await createPublicApplication({
          job_id: job.job_id,
          candidate_name: candidateName.trim(),
          email: email.trim(),
          phone: phone.trim() || null,
        });
        session = {
          application_id: appData.application_id,
          upload_token: appData.upload_token,
          email: normalizedEmail,
          jobId: job.job_id,
        };
        setPendingUploadSession(session);
      }

      // Step 2: Request short-lived upload URL (S3 presigned or local fallback)
      setStepMessage("Preparing secure resume upload...");
      const uploadMeta = await requestUploadUrl(session.application_id, {
        upload_token: session.upload_token,
        filename: selectedFile.name,
        content_type: selectedFile.type || null,
      });

      // Step 3: Upload file directly using PUT
      setStepMessage("Uploading your resume...");
      await uploadFileToPresignedUrl(
        uploadMeta.upload_url,
        selectedFile,
        uploadMeta.content_type
      );

      // Step 4: Confirm upload and trigger processing
      setStepMessage("Processing your resume...");
      const confirmed = await confirmPublicUpload(session.application_id, {
        upload_token: session.upload_token,
        object_key: uploadMeta.object_key,
        upload_ticket: uploadMeta.upload_ticket,
        filename: selectedFile.name,
      });

      setConfirmation(confirmed);
      setPendingUploadSession(null);
    } catch (err) {
      console.error("Application submission failed:", err);
      setSubmitError(
        err.response?.data?.detail ||
          "Unable to complete your application. Please try again."
      );
    } finally {
      setSubmitting(false);
      setStepMessage("");
    }
  };

  if (loadingJob) {
    return (
      <div className="text-center py-5">
        <div className="spinner-border text-primary" role="status" />
        <p className="text-muted mt-3">Loading job details...</p>
      </div>
    );
  }

  if (loadError || !job) {
    return (
      <div className="alert alert-danger">
        {loadError || "Job not found."}
        <button
          className="btn btn-outline-danger btn-sm ms-3"
          onClick={() => navigate("/")}
        >
          Back to Jobs
        </button>
      </div>
    );
  }

  return (
    <div>
      <button
        className="btn btn-outline-secondary mb-4"
        onClick={() => navigate("/")}
      >
        <i className="bi bi-arrow-left me-2"></i>
        Back to All Jobs
      </button>

      <div className="row g-4">
        {/* Job Description */}
        <div className="col-lg-7">
          <div className="card border-0 shadow-sm p-4 h-100">
            <div className="d-flex justify-content-between align-items-start gap-2 mb-3">
              <div>
                <h2 className="h4 fw-bold mb-1">{job.title}</h2>
                <span className="text-muted small">Job ID: {job.job_id}</span>
              </div>
              <span className="badge bg-primary-subtle text-primary">
                {job.minimum_experience != null
                  ? `${job.minimum_experience}+ yrs exp`
                  : "Open experience"}
              </span>
            </div>

            <hr />

            <h6 className="fw-bold">Job Description</h6>
            <p className="text-secondary" style={{ whiteSpace: "pre-line" }}>
              {job.description}
            </p>

            {(job.required_skills || []).length > 0 && (
              <div className="mt-3">
                <h6 className="fw-bold">Required Skills</h6>
                <div>
                  {job.required_skills.map((skill) => (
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

            {(job.preferred_skills || []).length > 0 && (
              <div className="mt-3">
                <h6 className="fw-bold">Preferred Skills</h6>
                <div>
                  {job.preferred_skills.map((skill) => (
                    <span
                      className="skill-pill skill-pill-preferred"
                      key={skill}
                    >
                      {skill}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>

        {/* Application Form */}
        <div className="col-lg-5">
          <div className="card border-0 shadow-sm p-4">
            <h4 className="fw-bold mb-2">Apply for this Position</h4>
            <p className="text-muted small mb-4">
              Enter your contact details and upload your resume in PDF or DOCX
              format.
            </p>

            {confirmation ? (
              <div className="alert alert-success mb-0">
                <div className="d-flex align-items-center gap-2 mb-2">
                  <i className="bi bi-check-circle-fill fs-4"></i>
                  <h5 className="mb-0">Application Submitted!</h5>
                </div>
                <p className="mb-2">{confirmation.message}</p>
                <p className="small mb-3">
                  <strong>Application Reference:</strong> #
                  {confirmation.application_id}
                </p>
                <button
                  className="btn btn-outline-success btn-sm"
                  onClick={() => navigate("/")}
                >
                  Browse More Openings
                </button>
              </div>
            ) : (
              <form onSubmit={handleSubmit}>
                <div className="mb-3">
                  <label className="form-label fw-semibold">Full Name *</label>
                  <input
                    type="text"
                    className="form-control"
                    placeholder="e.g. Rahul Sharma"
                    value={candidateName}
                    onChange={(e) => setCandidateName(e.target.value)}
                    minLength={2}
                    maxLength={255}
                    required
                    disabled={submitting || Boolean(pendingUploadSession)}
                  />
                </div>

                <div className="mb-3">
                  <label className="form-label fw-semibold">
                    Email Address *
                  </label>
                  <input
                    type="email"
                    className="form-control"
                    placeholder="rahul@example.com"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    maxLength={255}
                    required
                    disabled={submitting || Boolean(pendingUploadSession)}
                  />
                </div>

                <div className="mb-3">
                  <label className="form-label fw-semibold">
                    Phone Number
                  </label>
                  <input
                    type="tel"
                    className="form-control"
                    placeholder="+91 98765 43210"
                    value={phone}
                    onChange={(e) => setPhone(e.target.value)}
                    maxLength={50}
                    disabled={submitting || Boolean(pendingUploadSession)}
                  />
                </div>

                <div className="mb-3">
                  <label className="form-label fw-semibold">
                    Resume (PDF or DOCX, max 5 MB) *
                  </label>
                  <input
                    type="file"
                    className="form-control"
                    accept=".pdf,.docx"
                    onChange={handleFileChange}
                    required
                    disabled={submitting}
                  />
                  {selectedFile && (
                    <small className="text-muted d-block mt-1">
                      Selected: {selectedFile.name} (
                      {(selectedFile.size / (1024 * 1024)).toFixed(2)} MB)
                    </small>
                  )}
                </div>

                {submitError && (
                  <div className="alert alert-danger">{submitError}</div>
                )}

                {stepMessage && (
                  <div className="alert alert-info d-flex align-items-center gap-2">
                    <span className="spinner-border spinner-border-sm"></span>
                    <span>{stepMessage}</span>
                  </div>
                )}

                <button
                  type="submit"
                  className="btn btn-primary w-100"
                  disabled={submitting}
                >
                  {submitting ? (
                    <>
                      <span className="spinner-border spinner-border-sm me-2"></span>
                      Submitting Application...
                    </>
                  ) : pendingUploadSession ? (
                    "Retry Resume Upload"
                  ) : (
                    "Submit Application"
                  )}
                </button>
              </form>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

export default JobApplyPage;
