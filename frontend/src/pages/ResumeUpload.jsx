
import { useEffect, useState } from "react";
import api from "../services/api";
import { uploadResumes } from "../services/resumeService";

function ResumeUpload() {
    const [jobs, setJobs] = useState([]);
    const [selectedJob, setSelectedJob] = useState("");
    const [selectedFiles, setSelectedFiles] = useState([]);
    const [uploading, setUploading] = useState(false);
    const [loadingJobs, setLoadingJobs] = useState(true);
    const [error, setError] = useState("");
    const [result, setResult] = useState(null);

    // Load jobs from backend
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

    // Handle file selection
    const handleFileChange = (event) => {
        const files = Array.from(event.target.files || []);
        setError("");
        setResult(null);

        if (files.length > 100) {
            setError("You can upload a maximum of 100 resumes at once.");
            setSelectedFiles([]);
            event.target.value = "";
            return;
        }

        const invalidFiles = files.filter((file) => {
            const extension = file.name.split(".").pop().toLowerCase();

            return (
                !["pdf", "docx"].includes(extension) ||
                file.size > 5 * 1024 * 1024
            );
        });

        if (invalidFiles.length > 0) {
            setError(
                "Only PDF and DOCX files up to 5 MB each are allowed. Please select valid files."
            );
            setSelectedFiles([]);
            event.target.value = "";
            return;
        }

        setSelectedFiles(files);
    };

    // Upload resumes
    const handleUpload = async () => {
        if (!selectedJob) {
            setError("Please select a job.");
            return;
        }

        if (selectedFiles.length === 0) {
            setError("Please select at least one resume.");
            return;
        }

        setUploading(true);
        setError("");
        setResult(null);

        try {
            const response = await uploadResumes(
                selectedJob,
                selectedFiles
            );

            setResult(response);
            setSelectedFiles([]);
        } catch (err) {
            console.error("Upload error:", err);

            setError(
                err.response?.data?.detail ||
                "Resume upload failed. Please try again."
            );
        } finally {
            setUploading(false);
        }
    };

    return (
        <div className="container-fluid">
            <div className="mb-4">
                <h3 className="fw-bold">Upload Resumes</h3>
                <p className="text-muted">
                    Upload candidate resumes against a selected job opening.
                </p>
            </div>

            {error && (
                <div className="alert alert-danger">
                    {error}
                </div>
            )}

            {/* Job selection */}
            <div className="card border-0 shadow-sm mb-4">
                <div className="card-body p-4">
                    <label className="form-label fw-semibold">
                        Select Job
                    </label>

                    <select
                        className="form-select"
                        value={selectedJob}
                        onChange={(event) => {
                            setSelectedJob(event.target.value);
                            setResult(null);
                        }}
                        disabled={loadingJobs || uploading}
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
                </div>
            </div>

            {/* File selection */}
            <div className="card border-0 shadow-sm mb-4">
                <div className="card-body p-4">
                    <h5 className="fw-semibold mb-3">
                        Select Resume Files
                    </h5>

                    <div className="border rounded-3 p-4 text-center">
                        <i className="bi bi-cloud-arrow-up display-4 text-primary"></i>

                        <p className="mt-3 mb-2">
                            Select PDF or DOCX resumes
                        </p>

                        <input
                            type="file"
                            className="form-control"
                            accept=".pdf,.docx"
                            multiple
                            onChange={handleFileChange}
                            disabled={uploading}
                        />

                        <small className="text-muted d-block mt-2">
                            Maximum 100 files per request. Maximum 5 MB per file.
                        </small>
                    </div>

                    {/* Selected files */}
                    {selectedFiles.length > 0 && (
                        <div className="mt-4">
                            <div className="d-flex justify-content-between mb-2">
                                <h6>Selected Files</h6>
                                <span className="badge bg-primary">
                                    {selectedFiles.length} files
                                </span>
                            </div>

                            {selectedFiles.map((file, index) => (
                                <div
                                    key={`${file.name}-${index}`}
                                    className="d-flex justify-content-between align-items-center border rounded p-2 mb-2"
                                >
                                    <div>
                                        <i className="bi bi-file-earmark-pdf text-danger me-2"></i>
                                        {file.name}
                                    </div>

                                    <small className="text-muted">
                                        {(file.size / (1024 * 1024)).toFixed(2)} MB
                                    </small>
                                </div>
                            ))}
                        </div>
                    )}

                    {/* Upload button */}
                    <div className="mt-4">
                        <button
                            className="btn btn-primary px-4"
                            onClick={handleUpload}
                            disabled={
                                uploading ||
                                loadingJobs ||
                                !selectedJob ||
                                selectedFiles.length === 0
                            }
                        >
                            {uploading ? (
                                <>
                                    <span className="spinner-border spinner-border-sm me-2"></span>
                                    Processing Resumes...
                                </>
                            ) : (
                                <>
                                    <i className="bi bi-cloud-upload me-2"></i>
                                    Upload Resumes
                                </>
                            )}
                        </button>
                    </div>
                </div>
            </div>


            {/* Upload Summary */}
            {result && (
                <div className="card border-0 shadow-sm mt-4">
                    <div className="card-body p-4">

                        <h5 className="fw-bold mb-4">
                            Upload Summary
                        </h5>

                        {/* Summary statistics */}
                        <div className="row g-3 mb-4">

                            <div className="col-md-4">
                                <div className="upload-result-box">
                                    <p>Total Processed</p>
                                    <h3>{result.total_processed}</h3>
                                </div>
                            </div>

                            <div className="col-md-4">
                                <div className="upload-result-box success">
                                    <p>Successful</p>
                                    <h3>{result.successful}</h3>
                                </div>
                            </div>

                            <div className="col-md-4">
                                <div className="upload-result-box failed">
                                    <p>Failed</p>
                                    <h3>{result.failed}</h3>
                                </div>
                            </div>

                        </div>

                        {/* Individual file results */}
                        <h6 className="fw-semibold mb-3">
                            Individual File Results
                        </h6>

                        <div className="table-responsive">
                            <table className="table table-hover align-middle">
                                <thead className="table-light">
                                    <tr>
                                        <th>Resume</th>
                                        <th>Application ID</th>
                                        <th>Candidate ID</th>
                                        <th>Chunks Saved</th>
                                        <th>Status</th>
                                    </tr>
                                </thead>

                                <tbody>
                                    {(result.candidates || []).map((candidate, index) => (
                                        <tr key={`${candidate.application_id || candidate.filename}-${index}`}>
                                            <td>
                                                <i className="bi bi-file-earmark-text me-2"></i>
                                                {candidate.filename}
                                                {candidate.status !== "success" && candidate.message && (
                                                    <div className="text-danger small mt-1">
                                                        {candidate.message}
                                                    </div>
                                                )}
                                            </td>

                                            <td>{candidate.application_id ?? "N/A"}</td>

                                            <td>{candidate.candidate_id ?? "N/A"}</td>

                                            <td>{candidate.chunks_saved ?? "N/A"}</td>

                                            <td>
                                                {candidate.status === "success" ? (
                                                    <span className="badge bg-success">
                                                        <i className="bi bi-check-circle me-1"></i>
                                                        Success
                                                    </span>
                                                ) : (
                                                    <span className="badge bg-danger">
                                                        <i className="bi bi-x-circle me-1"></i>
                                                        Failed
                                                    </span>
                                                )}
                                            </td>
                                        </tr>
                                    ))}
                                </tbody>
                            </table>
                        </div>

                    </div>
                </div>
            )}

        </div>
    );
}

export default ResumeUpload;
