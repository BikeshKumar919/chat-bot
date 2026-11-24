import { useEffect, useState } from "react";
import api from "../services/api";

function Jobs() {
  const [jobs, setJobs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    fetchJobs();
  }, []);

  const fetchJobs = async () => {
    try {
      const response = await api.get("/jobs");
      setJobs(response.data.jobs);
    } catch (err) {
      console.error("Failed to fetch jobs:", err);
      setError("Unable to load jobs. Please try again.");
    } finally {
      setLoading(false);
    }
  };

  if (loading) {
    return <p>Loading jobs...</p>;
  }

  if (error) {
    return <p className="text-danger">{error}</p>;
  }

  return (
    <div className="container-fluid">
      <h2 className="mb-4">Jobs</h2>

      <p className="text-muted">
        Total Jobs: {jobs.length}
      </p>

      <div className="row">
        {jobs.map((job) => (
          <div className="col-md-6 col-lg-4 mb-4" key={job.job_id}>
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

                {job.required_skills.map((skill) => (
                  <span
                    className="badge bg-primary me-2 mb-2"
                    key={skill}
                  >
                    {skill}
                  </span>
                ))}

                <h6 className="mt-3">Preferred Skills</h6>

                {job.preferred_skills.map((skill) => (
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
              </div>
            </div>
          </div>
        ))}
      </div>

      {jobs.length === 0 && (
        <p>No jobs found.</p>
      )}
    </div>
  );
}

export default Jobs;