import axios from "axios";

const publicApi = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL,
  headers: {
    "Content-Type": "application/json",
  },
});

export const fetchPublicJobs = async () => {
  const response = await publicApi.get("/public/jobs");
  return response.data;
};

export const fetchPublicJobById = async (jobId) => {
  const response = await publicApi.get(`/public/jobs/${encodeURIComponent(jobId)}`);
  return response.data;
};

export const createPublicApplication = async (payload) => {
  const response = await publicApi.post("/public/applications", payload);
  return response.data;
};

export const requestUploadUrl = async (applicationId, payload) => {
  const response = await publicApi.post(
    `/public/applications/${applicationId}/upload-url`,
    payload
  );
  return response.data;
};

export const uploadFileToPresignedUrl = async (uploadUrl, file, contentType) => {
  await axios.put(uploadUrl, file, {
    headers: {
      "Content-Type": contentType,
    },
  });
};

export const confirmPublicUpload = async (applicationId, payload) => {
  const response = await publicApi.post(
    `/public/applications/${applicationId}/confirm-upload`,
    payload
  );
  return response.data;
};
