
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api from "../services/api";

function Jobs() {
  const [jobApplications, setJobApplications] = useState({});

  const toggleApplications = async (jobId) => {
    if (jobApplications[jobId] && !jobApplications[jobId].error) {
      setJobApplications((previous) => ({ ...previous, [jobId]: null }));
      return;
    }
    setJobApplications((previous) => ({ ...previous, [jobId]: { loading: true } }));
    try {
      const { data } = await api.get(`/jobs/${encodeURIComponent(jobId)}/applications`);
      setJobApplications((previous) => ({
        ...previous,
        [jobId]: { applications: data.applications },
      }));
    } catch {
      setJobApplications((previous) => ({ ...previous, [jobId]: { error: true } }));
    }
  };

  const [jobs, setJobs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [showForm, setShowForm] = useState(false);
  const [saving, setSaving] = useState(false);
  const [success, setSuccess] = useState("");

  const [formData, setFormData] = useState({
    title: "",
    description: "",
    required_skills: "",
    preferred_skills: "",
    minimum_experience: ""
  });

  const fetchJobs = async () => {
    try {
      const response = await api.get("/jobs");
      setJobs(response.data.jobs);
      setError("");
    } catch (err) {
      console.error("Failed to fetch jobs:", err);
      setError("Unable to load jobs. Please try again.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const loadInitialJobs = async () => {
      try {
        const response = await api.get("/jobs");
        setJobs(response.data.jobs);
        setError("");
      } catch (err) {
        console.error("Failed to fetch jobs:", err);
        setError("Unable to load jobs. Please try again.");
      } finally {
        setLoading(false);
      }
    };

    loadInitialJobs();
  }, []);

  const handleChange = (e) => {
    const { name, value } = e.target;

    setFormData((previous) => ({
      ...previous,
      [name]: value
    }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();

    setSaving(true);
    setError("");
    setSuccess("");

    try {
      const payload = {
        title: formData.title.trim(),
        description: formData.description.trim(),
        required_skills: formData.required_skills
          .split(",")
          .map((skill) => skill.trim())
          .filter(Boolean),
        preferred_skills: formData.preferred_skills
          .split(",")
          .map((skill) => skill.trim())
          .filter(Boolean),
        minimum_experience:
          formData.minimum_experience === ""
            ? null
            : Number(formData.minimum_experience)
      };

      const response = await api.post("/jobs", payload);

      setSuccess(
        `Job "${response.data.job.title}" created successfully!`
      );

      setFormData({
        title: "",
        description: "",
        required_skills: "",
        preferred_skills: "",
        minimum_experience: ""
      });

      setShowForm(false);
      await fetchJobs();

    } catch (err) {
      console.error("Failed to create job:", err);
      setError(
        err.response?.data?.detail || "Unable to create job."
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="container-fluid">

      <div className="d-flex justify-content-between align-items-center mb-4">
        <div>
          <h2>Jobs</h2>
          <p className="text-muted mb-0">
            Total Jobs: {jobs.length}
          </p>
        </div>

        <button
          className="btn btn-primary"
          onClick={() => {
            setShowForm(!showForm);
            setSuccess("");
            setError("");
          }}
        >
          {showForm ? "Cancel" : "+ Add New Job"}
        </button>
      </div>

      {success && (
        <div className="alert alert-success">
          {success}
        </div>
      )}

      {error && (
        <div className="alert alert-danger">
          {error}
        </div>
      )}

      {showForm && (
        <div className="card shadow-sm mb-4">
          <div className="card-body">
            <h5 className="mb-3">Create New Job</h5>

            <form onSubmit={handleSubmit}>

              <div className="mb-3">
                <label className="form-label">Job Title</label>
                <input
                  type="text"
                  className="form-control"
                  name="title"
                  value={formData.title}
                  onChange={handleChange}
                  placeholder="e.g. Java Backend Developer"
                  minLength={2}
                  maxLength={255}
                  required
                />
              </div>

              <div className="mb-3">
                <label className="form-label">Job Description</label>
                <textarea
                  className="form-control"
                  name="description"
                  value={formData.description}
                  onChange={handleChange}
                  rows="4"
                  placeholder="Describe the job responsibilities and requirements..."
                  minLength={10}
                  required
                />
              </div>

              <div className="mb-3">
                <label className="form-label">Required Skills</label>
                <input
                  type="text"
                  className="form-control"
                  name="required_skills"
                  value={formData.required_skills}
                  onChange={handleChange}
                  placeholder="Python, FastAPI, REST APIs"
                />
                <small className="text-muted">
                  Separate skills using commas.
                </small>
              </div>

              <div className="mb-3">
                <label className="form-label">Preferred Skills</label>
                <input
                  type="text"
                  className="form-control"
                  name="preferred_skills"
                  value={formData.preferred_skills}
                  onChange={handleChange}
                  placeholder="Docker, PostgreSQL, Redis"
                />
                <small className="text-muted">
                  Separate skills using commas.
                </small>
              </div>

              <div className="mb-3">
                <label className="form-label">
                  Minimum Experience (Years)
                </label>
                <input
                  type="number"
                  className="form-control"
                  name="minimum_experience"
                  value={formData.minimum_experience}
                  onChange={handleChange}
                  min="0"
                  max="99.9"
                  step="0.1"
                  placeholder="e.g. 3"
                />
              </div>

              <button
                type="submit"
                className="btn btn-success"
                disabled={saving}
              >
                {saving ? "Creating..." : "Create Job"}
              </button>

            </form>
          </div>
        </div>
      )}

      {loading ? (
        <p>Loading jobs...</p>
      ) : (
        <>
          <div className="row">
            {jobs.map((job) => (
              <div
                className="col-md-6 col-lg-4 mb-4"
                key={job.job_id}
              >
                <div className="card h-100 shadow-sm">
                  <div className="card-body">

                    <h5 className="card-title">
                      {job.title}
                    </h5>

                    <p className="text-muted small">
                      {job.job_id}
                    </p>

                    <p>{job.description}</p>

                    <h6>Required Skills</h6>

                    {(job.required_skills || []).map((skill) => (
                      <span
                        className="badge bg-primary me-2 mb-2"
                        key={skill}
                      >
                        {skill}
                      </span>
                    ))}

                    <h6 className="mt-3">Preferred Skills</h6>

                    {(job.preferred_skills || []).map((skill) => (
                      <span
                        className="badge bg-secondary me-2 mb-2"
                        key={skill}
                      >
                        {skill}
                      </span>
                    ))}

                    <p className="mt-3 mb-0">
                      <strong>Experience:</strong>{" "}
                      {job.minimum_experience ?? "Not specified"} years
                    </p>

                    <button
                      type="button"
                      className="btn btn-outline-primary btn-sm mt-3"
                      disabled={jobApplications[job.job_id]?.loading}
                      aria-expanded={Boolean(jobApplications[job.job_id])}
                      onClick={() => toggleApplications(job.job_id)}
                    >
                      {jobApplications[job.job_id]?.applications ? "Hide applications" : "View applications"}
                    </button>
                    {jobApplications[job.job_id]?.loading && <p>Loading applications...</p>}
                    {jobApplications[job.job_id]?.error && <p role="alert">Unable to load applications.</p>}
                    {jobApplications[job.job_id]?.applications?.length === 0 && <p>No applications yet.</p>}
                    {jobApplications[job.job_id]?.applications?.map((application) => (
                      <div className="mt-2" key={application.application_id}>
                        <Link to={`/applications/${application.application_id}`}>
                          {application.candidate_name}
                        </Link>
                        <div className="text-muted small">
                          {application.processing_status} · {application.review_status}
                        </div>
                      </div>
                    ))}

                  </div>
                </div>
              </div>
            ))}
          </div>

          {jobs.length === 0 && (
            <p>No jobs found.</p>
          )}
        </>
      )}

    </div>
  );
}

export default Jobs;
