import api from "./api";

export const uploadResumes = async (jobId, files) => {
  const formData = new FormData();

  formData.append("job_id", jobId);

  files.forEach((file) => {
    formData.append("files", file);
  });

  const response = await api.post("/resumes/upload", formData, {
    headers: {
      "Content-Type": "multipart/form-data",
    },
  });

  return response.data;
};