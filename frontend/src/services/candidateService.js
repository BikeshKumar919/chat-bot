import api from "./api";

export const searchCandidates = async (jobId) => {
  const response = await api.post("/candidates/search", {
    job_id: jobId,
  });

  return response.data;
};